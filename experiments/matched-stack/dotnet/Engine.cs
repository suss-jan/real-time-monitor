using Microsoft.Data.Sqlite;

record Parent(string Id,long Qty);
record Fact(string Id,string ParentId,int At,long Qty);
// Retained cache value: identity is already represented by the dictionary key and owner index.
readonly record struct Observation(int At,long Qty);
record Row(string Id,long Qty,long Expected,long Generated,int ChildCount,double? Shortfall,bool Open);
record Alert(string Id,string State,int Tick);
record Snapshot(long Revision,int Tick,Row[] Rows);
record Delta(long Revision,int Tick,Row[] Rows,Alert[] Alerts,string[] Children,double ReadAt=0,double ReadyAt=0);
record Batch(int Tick,List<Parent> Parents,List<Fact> Schedules,List<Fact> Children,long[] Offsets);

sealed class Source : IDisposable {
    readonly SqliteConnection db;
    public long[] Offsets=new long[3];
    // Open an independent, read-only SQLite connection for this trial.
    public Source(string path) {
        db=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=path,Mode=SqliteOpenMode.ReadOnly,Pooling=false}.ToString());
        db.Open();
    }
    // Read clock and all three tables in one transaction; offsets advance only after Apply succeeds.
    public Batch Read(bool full) {
        using var tx=db.BeginTransaction(deferred:true);
        using var clock=db.CreateCommand();clock.Transaction=tx;clock.CommandText="SELECT tick FROM clock";
        int tick=Convert.ToInt32(clock.ExecuteScalar());
        var offsets=new long[3];
        var parents=new List<Parent>();var schedules=new List<Fact>();var children=new List<Fact>();
        var names=new[]{"parent","schedule","child"};
        for(int i=0;i<3;i++){
            long after=full?0:Offsets[i];offsets[i]=after;
            using var cmd=db.CreateCommand();cmd.Transaction=tx;
            cmd.CommandText=$"SELECT rowid,* FROM {names[i]} WHERE rowid>$after ORDER BY rowid";
            cmd.Parameters.AddWithValue("$after",after);
            using var r=cmd.ExecuteReader();
            while(r.Read()){
                offsets[i]=r.GetInt64(0);
                if(i==0)parents.Add(new(r.GetString(1),r.GetInt64(2)));
                else (i==1?schedules:children).Add(new(r.GetString(1),r.GetString(2),r.GetInt32(3),r.GetInt64(4)));
            }
        }
        tx.Commit();return new(tick,parents,schedules,children,offsets);
    }
    // Release the trial's SQLite connection.
    public void Dispose()=>db.Dispose();
}
sealed class Target {
    public long Qty,Expected,Generated;
    public Dictionary<string,Observation> Children=new(),Schedules=new();
    public Row? Row;
    public bool Open;
}
sealed class Engine {
    readonly Dictionary<string,Target> targets=new();
    readonly Dictionary<string,string> owners=new(),scheduleOwners=new();
    readonly PriorityQueue<(Fact Fact,bool Schedule),int> pending=new();
    int tick=-1;
    long revision=0;
    public Snapshot Snapshot {get;private set;}=new(0,0,[]);
    // Create a target lazily so observations arriving before parents can be retained.
    Target Get(string id){
        if(!targets.TryGetValue(id,out var t))targets[id]=t=new();
        return t;
    }
    // Reject non-positive quantities and identity changes before modifying state.
    static void Validate(List<Fact> facts,Dictionary<string,string> owners){
        var claims=new Dictionary<string,string>();
        foreach(var f in facts){
            if(f.Qty<=0 || (owners.TryGetValue(f.Id,out var o)&&o!=f.ParentId) ||
                (claims.TryGetValue(f.Id,out var c)&&c!=f.ParentId))throw new InvalidDataException("Invalid observation");
            claims[f.Id]=f.ParentId;
        }
    }
    // Apply a validated batch, replace corrections, drain due observations and emit changed rows/alert transitions.
    public Delta Apply(Batch b){
        if(b.Tick<tick)throw new InvalidDataException("Clock regression");
        if(b.Parents.Any(p=>p.Qty<=0))throw new InvalidDataException("Invalid parent");
        Validate(b.Schedules,scheduleOwners);Validate(b.Children,owners);
        var dirty=new HashSet<string>();var seen=new List<string>();
        foreach(var p in b.Parents){
            var t=Get(p.Id);if(t.Qty!=p.Qty){t.Qty=p.Qty;dirty.Add(p.Id);}
        }
        // Update the compact observation cache and queue future due quantities.
        void Observe(List<Fact> facts,Dictionary<string,string> index,bool schedule){
            foreach(var f in facts){
                var t=Get(f.ParentId);var entries=schedule?t.Schedules:t.Children;
                var value=new Observation(f.At,f.Qty);
                bool exists=entries.TryGetValue(f.Id,out var old);
                if(exists&&old==value)continue;
                index[f.Id]=f.ParentId;
                if(exists&&old.At<=tick){if(schedule)t.Expected-=old.Qty;else t.Generated-=old.Qty;}
                entries[f.Id]=value;
                if(f.At<=tick){if(schedule)t.Expected+=f.Qty;else t.Generated+=f.Qty;}
                else pending.Enqueue((f,schedule),f.At);
                if(!schedule&&!exists)seen.Add(f.Id);
                dirty.Add(f.ParentId);
            }
        }
        Observe(b.Schedules,scheduleOwners,true);Observe(b.Children,owners,false);
        var applied=new HashSet<(string,string,bool)>();
        while(pending.TryPeek(out var item,out var at)&&at<=b.Tick){
            pending.Dequeue();var f=item.Fact;var t=targets[f.ParentId];
            var entries=item.Schedule?t.Schedules:t.Children;
            if(!entries.TryGetValue(f.Id,out var current)||current!=new Observation(f.At,f.Qty)||!applied.Add((f.ParentId,f.Id,item.Schedule)))continue;
            if(item.Schedule)t.Expected+=f.Qty;else t.Generated+=f.Qty;
            dirty.Add(f.ParentId);
        }
        tick=b.Tick;
        var rows=new List<Row>();var alerts=new List<Alert>();
        foreach(var id in dirty.Order(StringComparer.Ordinal)){
            var t=targets[id];if(t.Qty==0)continue;
            double? shortfall=t.Expected==0?null:100.0*(t.Expected-t.Generated)/t.Qty;
            bool open=shortfall>=10;
            var row=new Row(id,t.Qty,t.Expected,t.Generated,t.Children.Count,shortfall,open);
            if(open!=t.Open){alerts.Add(new(id,open?"Open":"Cleared",tick));t.Open=open;}
            if(row!=t.Row){t.Row=row;rows.Add(row);}
        }
        revision++;
        Snapshot=new(revision,tick,targets.Values.Where(t=>t.Row!=null).Select(t=>t.Row!).ToArray());
        return new(revision,tick,rows.ToArray(),alerts.ToArray(),seen.Order(StringComparer.Ordinal).ToArray());
    }
}
