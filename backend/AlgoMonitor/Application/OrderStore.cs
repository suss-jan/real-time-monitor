using AlgoMonitor.Domain;
namespace AlgoMonitor.Application;

public sealed record TargetStateChange(TargetState? Previous, TargetState Current);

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
    public IReadOnlyList<TargetStateChange> Apply(IReadOnlyList<TargetState> items)
    {
        if (items.Count == 0) return [];
        lock (gate)
        {
            var before = new Dictionary<TargetKey, TargetState?>();
            ApplyTo(states, items, before);
            var changes = new List<TargetStateChange>(before.Count);
            foreach (var (key, previous) in before)
            {
                var current = states[key];
                if (previous != current)
                    changes.Add(new(previous, current));
            }
            return changes;
        }
    }

    // Only the sequential polling service writes to this store.
    public void Replace(IReadOnlyList<TargetState> items)
    {
        var replacement = new Dictionary<TargetKey, TargetState>();
        ApplyTo(replacement, items);
        lock (gate) states = replacement;
    }

    private static void ApplyTo(Dictionary<TargetKey, TargetState> target,
        IReadOnlyList<TargetState> items,
        Dictionary<TargetKey, TargetState?>? before = null)
    {
        foreach (var item in items)
        {
            if (target.TryGetValue(item.Key, out var old) &&
                (item.TradingDate, item.SourceTime).CompareTo((old.TradingDate, old.SourceTime)) < 0)
                continue;

            if (old == item) continue;
            before?.TryAdd(item.Key, old);
            target[item.Key] = item;
        }
    }
}
