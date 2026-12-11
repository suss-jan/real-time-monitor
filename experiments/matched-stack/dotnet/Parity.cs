using System.Diagnostics;
using System.Text.Json;

static class Parity {
    // Replay pre-mapped input four times; emit only the fourth run's snapshots, deltas and Apply timings.
    public static void Run(string path) {
        using var doc=JsonDocument.Parse(File.ReadAllText(path));
        var batches=doc.RootElement.GetProperty("batches").EnumerateArray().Select(b=>{
            var parents=b.GetProperty("parent").EnumerateArray().Select(r=>new Parent(r[0].GetString()!,r[1].GetInt64())).ToList();
            // Map fixture rows into the same Fact records used by the live engine.
            List<Fact> Read(string key)=>b.GetProperty(key).EnumerateArray().Select(r=>new Fact(r[0].GetString()!,r[1].GetString()!,r[2].GetInt32(),r[3].GetInt64())).ToList();
            return new Batch(b.GetProperty("tick").GetInt32(),parents,Read("schedule"),Read("child"),new long[3]);
        }).ToArray();
        var json=new JsonSerializerOptions(JsonSerializerDefaults.Web);
        // Fresh state for each run. Warm up identical inputs, then time only Apply.
        for(int r=0;r<4;r++){
            var engine=new Engine();var samples=new List<double>();
            foreach(var b in batches){
                long start=Stopwatch.GetTimestamp();
                var delta=engine.Apply(b);
                double ms=Stopwatch.GetElapsedTime(start).TotalMilliseconds;
                if(r==3){
                    samples.Add(ms);
                    Console.WriteLine(JsonSerializer.Serialize(new{tick=b.Tick,delta,snapshot=engine.Snapshot},json));
                }
            }
            if(r==3)Console.WriteLine(JsonSerializer.Serialize(new{samples},json));
        }
    }
}
