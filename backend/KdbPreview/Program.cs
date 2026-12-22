using AlgoMonitor.Api;
using AlgoMonitor.Application;
using AlgoMonitor.Application.Ports;
using AlgoMonitor.Configuration;
using AlgoMonitor.Services;
using KdbPreview;

// This development host deliberately has no SQLite fallback or simulator writer.
var portText = Environment.GetEnvironmentVariable("KDB_LOCAL_PORT");
if (!int.TryParse(portText, out var port) || port is < 1 or > 65535)
    throw new InvalidOperationException("Set KDB_LOCAL_PORT to an approved local IPC listener.");

var source = new KdbOrderSource(new LocalQuery(port));
if (args.Contains("--probe"))
{
    var batch = await source.GetTargetStatesAsync(null, CancellationToken.None);
    Console.WriteLine($"KDB preview read {batch.Items.Count} events. No data was written.");
    return;
}

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls("http://127.0.0.1:5000");
builder.Services.AddSingleton<IOrderSource>(source);
builder.Services.AddSingleton<TimeProvider>(TimeProvider.System);
builder.Services.AddSingleton<OrderStore>();
builder.Services.AddSingleton<PollingCoordinator>();
builder.Services.AddSingleton<OrderPublisher>();
builder.Services.AddSignalR();
builder.Services.Configure<IngestionOptions>(options => options.Polling.IntervalMs = 2000);
builder.Services.AddHostedService<OrderPollingService>();

var app = builder.Build();
app.MapHub<OrdersHub>(OrdersHub.Route);
app.MapGet("/api/orders/snapshot", (OrderStore store, HttpResponse response) =>
{
    response.Headers.CacheControl = "no-store";
    return OrderSnapshot.From(store);
});
app.MapGet("/api/orders", (OrderStore store) =>
    store.GetTargetStatesSnapshot().Select(OrderRow.From));
app.Run();
