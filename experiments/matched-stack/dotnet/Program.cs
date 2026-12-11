using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net.WebSockets;
using System.Text.Json;
using System.Threading.Channels;
using Microsoft.AspNetCore.SignalR;

if(args.Length==2 && args[0]=="--parity"){
    Parity.Run(args[1]);
    return;
}
if(args.Length==1 && args[0]=="--failure-test"){FailureEvidence.Test();return;}
var mode=Environment.GetEnvironmentVariable("TRANSPORT")??"ws";
var builder=WebApplication.CreateBuilder(args);
builder.Logging.ClearProviders();
builder.Services.AddCors(o=>o.AddDefaultPolicy(p=>p.AllowAnyOrigin().AllowAnyHeader().AllowAnyMethod()));
if(mode=="signalr")builder.Services.AddSignalR();
var app=builder.Build();
app.UseCors();app.UseWebSockets();
var source=new Source(Environment.GetEnvironmentVariable("SOURCE_DB")!);
var engine=new Engine();
var queue=Channel.CreateBounded<Delta>(new BoundedChannelOptions(64){SingleReader=true,SingleWriter=true});
var sockets=new ConcurrentDictionary<Guid,WebSocket>();
var metrics=new List<object>();
var failureEvents=new ConcurrentQueue<FailureEvidence>();
int tearingDown=0;
// Record the operation and revision; intentional disconnects are classified separately.
void RecordFailure(string operation,long revision,Exception e,bool disconnected=false)=>
    failureEvents.Enqueue(FailureEvidence.Create(operation,revision,mode,e,Volatile.Read(ref tearingDown)!=0,disconnected));
Snapshot snapshot=engine.Snapshot;
var json=new JsonSerializerOptions(JsonSerializerDefaults.Web);
// Use epoch milliseconds for cross-process correlation; Stopwatch measures local elapsed time.
double Epoch()=>(DateTimeOffset.UtcNow.Ticks-DateTimeOffset.UnixEpoch.Ticks)/10000.0;
// Readiness and full snapshot are HTTP endpoints shared by both transports.
app.MapGet("/health",()=>new{ready=Volatile.Read(ref snapshot).Revision>0});
app.MapGet("/snapshot",()=>Volatile.Read(ref snapshot));
// Local benchmark control only, not an application endpoint. The runner supplies a per-trial token.
var stopToken=Environment.GetEnvironmentVariable("BENCHMARK_STOP_TOKEN");
// Mark intentional teardown before clients close; validate the per-trial token.
app.MapPost("/_benchmark/teardown",(HttpContext context)=>{
    if(string.IsNullOrEmpty(stopToken)||context.Request.Headers["X-Benchmark-Token"].ToString()!=stopToken)
        return Results.StatusCode(403);
    Interlocked.Exchange(ref tearingDown,1);return Results.Ok();
});
// Stop gracefully so final metrics can be written.
app.MapPost("/_benchmark/stop",(HttpContext context)=>{
    if(string.IsNullOrEmpty(stopToken)||context.Request.Headers["X-Benchmark-Token"].ToString()!=stopToken)
        return Results.StatusCode(403);
    context.Response.OnCompleted(()=>{app.Lifetime.StopApplication();return Task.CompletedTask;});
    return Results.Ok();
});
if(mode=="signalr")app.MapHub<MonitorHub>("/hub");
// Register native WebSocket clients only in the native transport mode.
if(mode=="ws")app.Map("/ws",async context=>{
    if(!context.WebSockets.IsWebSocketRequest){context.Response.StatusCode=400;return;}
    using var ws=await context.WebSockets.AcceptWebSocketAsync();
    var id=Guid.NewGuid();sockets[id]=ws;
    try{var buf=new byte[256];while(ws.State==WebSocketState.Open){
        var msg=await ws.ReceiveAsync(buf,context.RequestAborted);
        if(msg.MessageType==WebSocketMessageType.Close)break;
    }}catch(OperationCanceledException){}catch(WebSocketException){}
    finally{sockets.TryRemove(id,out _);}
});
var hub=mode=="signalr"?app.Services.GetRequiredService<IHubContext<MonitorHub>>():null;
var stop=app.Lifetime.ApplicationStopping;
// Read SQLite, apply the engine, time the stages and enqueue ordered revisions.
var ingest=Task.Run(async()=>{
    long lastFull=0;
    try{
        while(!stop.IsCancellationRequested){
            bool full=lastFull==0||Stopwatch.GetElapsedTime(lastFull).TotalSeconds>=30;
            double startedAt=Epoch();long start=Stopwatch.GetTimestamp();var batch=source.Read(full);
            double readAt=Epoch(),query=Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            start=Stopwatch.GetTimestamp();var delta=engine.Apply(batch);
            double apply=Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            delta=delta with{ReadAt=readAt,ReadyAt=Epoch()};
            source.Offsets=batch.Offsets;
            Volatile.Write(ref snapshot,engine.Snapshot);
            if(full)lastFull=Stopwatch.GetTimestamp();
            await queue.Writer.WriteAsync(delta,stop);
            metrics.Add(new{tick=delta.Tick,revision=delta.Revision,startedAt,readAt,readyAt=delta.ReadyAt,query,apply,full,parents=batch.Parents.Count,schedules=batch.Schedules.Count,children=batch.Children.Count,changedRows=delta.Rows.Length,alerts=delta.Alerts.Length,depth=queue.Reader.Count});
            await Task.Delay(int.Parse(Environment.GetEnvironmentVariable("POLL_MS")??"100"),stop);
        }
    }catch(OperationCanceledException)when(stop.IsCancellationRequested){}
    catch(Exception e){RecordFailure("ingestion",Volatile.Read(ref snapshot).Revision,e);Console.Error.WriteLine(e);app.Lifetime.StopApplication();}
    finally{queue.Writer.TryComplete();}
});
// Drain the bounded FIFO and broadcast using the selected transport.
var publish=Task.Run(async()=>{
    try{
        await foreach(var delta in queue.Reader.ReadAllAsync(stop)){
            using var timeout=CancellationTokenSource.CreateLinkedTokenSource(stop);
            timeout.CancelAfter(500);
            try{
                if(mode=="signalr")await hub!.Clients.All.SendAsync("Delta",delta,timeout.Token);
                else{
                    byte[] bytes=JsonSerializer.SerializeToUtf8Bytes(delta,json);
                    await Task.WhenAll(sockets.ToArray().Select(async entry=>{
                        try{await entry.Value.SendAsync(bytes.AsMemory(),WebSocketMessageType.Text,true,timeout.Token);}
                        catch(OperationCanceledException)when(stop.IsCancellationRequested){}
                        catch(Exception e){
                            bool closed=!sockets.ContainsKey(entry.Key)||entry.Value.State!=WebSocketState.Open;
                            RecordFailure("publication",delta.Revision,e,closed&&(e is WebSocketException||e is ObjectDisposedException));
                            sockets.TryRemove(entry.Key,out _);entry.Value.Abort();
                        }
                    }));
                }
            }catch(OperationCanceledException)when(stop.IsCancellationRequested){}
            catch(Exception e){RecordFailure("publication",delta.Revision,e);}
        }
    }catch(OperationCanceledException)when(stop.IsCancellationRequested){}
});
try{await app.RunAsync();}
finally{
    await Task.WhenAll(ingest,publish);
    File.WriteAllText(Environment.GetEnvironmentVariable("METRICS_PATH")!,JsonSerializer.Serialize(new{samples=metrics,failures=failureEvents.Count(e=>!e.expected),failure_events=failureEvents.ToArray()},json));
    source.Dispose();
}
// SignalR endpoint only; all monitoring calculations live in Engine.
public sealed class MonitorHub:Hub {}
