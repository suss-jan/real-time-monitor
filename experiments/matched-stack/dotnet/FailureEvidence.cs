using System.Diagnostics;

sealed record FailureEvidence(double epoch_ms,double monotonic_ms,string operation,long revision,string transport,
    string exception_type,bool teardown,bool expected) {
    // Classify expected teardown disconnects without suppressing unknown or ingestion failures.
    public static FailureEvidence Create(string operation,long revision,string transport,Exception exception,bool teardown,bool disconnected=false)
        => new((DateTimeOffset.UtcNow.Ticks-DateTimeOffset.UnixEpoch.Ticks)/10000.0,
            Stopwatch.GetTimestamp()*1000.0/Stopwatch.Frequency,operation,revision,transport,exception.GetType().Name,
            teardown,teardown&&operation=="publication"&&disconnected);
    // Assert that failure classification is identical for both transport modes.
    public static void Test(){
        foreach(var transport in new[]{"ws","signalr"}){
            var ex=new System.Net.WebSockets.WebSocketException();
            if(Create("publication",1,transport,ex,false,true).expected ||
               !Create("publication",1,transport,ex,true,true).expected ||
               Create("publication",1,transport,new TimeoutException(),true).expected ||
               Create("ingestion",1,transport,ex,true,true).expected)
                throw new InvalidOperationException("Failure classification regression");
        }
        Console.WriteLine("Failure classification checks passed");
    }
}
