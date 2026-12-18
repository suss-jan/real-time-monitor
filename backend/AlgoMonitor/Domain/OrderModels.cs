namespace AlgoMonitor.Domain;
public readonly record struct TargetKey(int ServerId,int TargetId);
public sealed record TargetState(TargetKey Key,DateOnly TradingDate,TimeOnly SourceTime,string State);
