namespace Monitoring.Application.DTOs;

public sealed record TargetSummary(string TargetId, string Symbol, string Market, string Currency,
    string Strategy, string Side, long Quantity, DateTimeOffset CreatedAt, DateTimeOffset? StartAt,
    DateTimeOffset? EndAt, string? Client, string? Account, string? FlowType, string? OrderType,
    decimal? LimitPrice, double? MinParticipationPct, double? MaxParticipationPct, double? TargetParticipationPct,
    string? ParentStatus, long? ExpectedQuantity, long GeneratedQuantity, double? ShortfallPp,
    int ChildCount, decimal? ReferencePrice, decimal? MarketPrice, double? PriceMovePct,
    double? AdverseMovePct, decimal? TotalNotionalUsd, string MonitoringStatus, int OpenAlertCount);

public sealed record WorkOrderDto(string WorkOrderId, string ScheduleId, DateTimeOffset GeneratedAt,
    long Quantity, decimal Price, string Status);
public sealed record ScheduleDto(string ScheduleId, DateTimeOffset ExpectedAt, long ExpectedQuantity);
public sealed record TargetDetail(string TargetId, IReadOnlyList<WorkOrderDto> WorkOrders, IReadOnlyList<ScheduleDto> Schedule);
public sealed record AlertDto(string AlertId, string TargetId, string RuleId, string Severity,
    string State, double ObservedValue, double Threshold, string Unit,
    DateTimeOffset OpenedAt, DateTimeOffset ChangedAt, string? ClearReason = null);
public sealed record GroupSummary(string Name, int Total, int Late, int AtRisk, int Alerts);
public sealed record DashboardSummary(int? Active, int Total, decimal? OpenNotionalUsd,
    decimal? TotalNotionalUsd, int Late, int? AtRisk, int OpenAlerts, int Evaluated,
    double? OnTrackPct, IReadOnlyList<GroupSummary> Markets, IReadOnlyList<GroupSummary> Strategies, int? GenerationPending = null);
public sealed record Snapshot(string SessionId, long Revision, DateTimeOffset SourceAsOf, string Coverage,
    IReadOnlyList<TargetSummary> Orders, IReadOnlyList<TargetDetail> Details,
    IReadOnlyList<AlertDto> Alerts, DashboardSummary Dashboard);
public sealed record DeltaBatch(string SessionId, long Revision, DateTimeOffset SourceAsOf,
    IReadOnlyList<TargetSummary> Upserts, IReadOnlyList<string> Removals,
    IReadOnlyList<TargetDetail> Details, IReadOnlyList<AlertDto> Alerts, DashboardSummary Dashboard);
