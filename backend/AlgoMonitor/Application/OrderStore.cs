using AlgoMonitor.Domain;
namespace AlgoMonitor.Application;

public sealed record TargetStateChange(TargetState? Previous, TargetState Current);

public sealed class OrderStore
{
    private Dictionary<TargetKey, TargetState> states = new();
    private readonly object gate = new();
    private long version;
    public Guid InstanceId { get; } = Guid.NewGuid();
    public long Version { get { lock (gate) return version; } }
    public int TargetStateCount { get { lock (gate) return states.Count; } }
    public TargetState? GetTargetState(TargetKey key)
    {
        lock (gate) return states.GetValueOrDefault(key);
    }
    public (Guid InstanceId, long Version, TargetState[] Orders) GetSnapshot()
    {
        lock (gate) return (InstanceId, version, states.Values.ToArray());
    }
    public TargetState[] GetTargetStatesSnapshot()
    {
        lock (gate) return states.Values.ToArray();
    }
    public IReadOnlyList<TargetStateChange> Apply(TargetState item)
        => Apply([item]);

    public IReadOnlyList<TargetStateChange> Apply(IReadOnlyList<TargetState> items)
    {
        if (items.Count == 0) return [];
        lock (gate)
        {
            var before = new Dictionary<TargetKey, TargetState?>();
            foreach (var item in items)
                ApplyTo(states, item, before);
            var changes = new List<TargetStateChange>(before.Count);
            foreach (var (key, previous) in before)
            {
                var current = states[key];
                if (previous != current)
                    changes.Add(new(previous, current));
            }
            if (changes.Count > 0) version++;
            return changes;
        }
    }

    // Only the sequential polling service writes to this store.
    public void Replace(IReadOnlyList<TargetState> items)
    {
        var replacement = new Dictionary<TargetKey, TargetState>();
        foreach (var item in items)
            ApplyTo(replacement, item);
        lock (gate)
        {
            states = replacement;
            version++;
        }
    }

    private static void ApplyTo(Dictionary<TargetKey, TargetState> target,
        TargetState item,
        Dictionary<TargetKey, TargetState?>? before = null)
    {
        if (target.TryGetValue(item.Key, out var old) &&
            (item.TradingDate, item.SourceTime).CompareTo((old.TradingDate, old.SourceTime)) < 0)
            return;

        if (old == item) return;
        before?.TryAdd(item.Key, old);
        target[item.Key] = item;
    }
}
