using AlgoMonitor.Domain;
namespace AlgoMonitor.Application;

public sealed class OrderStore
{
    private Dictionary<TargetKey, TargetState> states = new();
    private readonly object gate = new();
    public int TargetStateCount { get { lock (gate) return states.Count; } }
    public TargetState? GetTargetState(TargetKey key)
    {
        lock (gate) return states.GetValueOrDefault(key);
    }
    public TargetState[] GetTargetStatesSnapshot()
    {
        lock (gate) return states.Values.ToArray();
    }
    public void Apply(IReadOnlyList<TargetState> items)
    {
        lock (gate) ApplyTo(states, items);
    }

    // Only the sequential polling service writes to this store.
    public void Replace(IReadOnlyList<TargetState> items)
    {
        var replacement = new Dictionary<TargetKey, TargetState>();
        ApplyTo(replacement, items);
        lock (gate) states = replacement;
    }

    private static void ApplyTo(Dictionary<TargetKey, TargetState> target,
        IReadOnlyList<TargetState> items)
    {
        foreach (var item in items)
        {
            if (target.TryGetValue(item.Key, out var old) &&
                (item.TradingDate, item.SourceTime).CompareTo((old.TradingDate, old.SourceTime)) < 0)
                continue;

            target[item.Key] = item;
        }
    }
}
