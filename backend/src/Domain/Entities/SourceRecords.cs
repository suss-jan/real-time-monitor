namespace Monitoring.Domain.Entities;

// Source facts are separate from derived quantities and UI representations.
public sealed record ParentOrder(string TargetId, string Symbol, string Market, string Strategy,
    string Side, long Quantity, DateTimeOffset CreatedAt);
public sealed record SchedulePoint(string ScheduleId, string TargetId, DateTimeOffset ExpectedAt, long ExpectedQuantity);
public sealed record WorkOrder(string WorkOrderId, string TargetId, string ScheduleId, long Quantity,
    decimal Price, string Status, DateTimeOffset GeneratedAt);
public sealed record OrderMetadata(string TargetId, string Currency, decimal ReferencePrice, DateTimeOffset ReferenceAt,
    string Client, string Account, string FlowType, string OrderType, decimal? LimitPrice,
    DateTimeOffset StartAt, DateTimeOffset EndAt, double? MinParticipationPct, double? MaxParticipationPct,
    double? TargetParticipationPct, string ParentStatus);
public sealed record MarketQuote(string PriceId, string Symbol, string Market, string Currency,
    DateTimeOffset ObservedAt, decimal Price);
public sealed record SourceBatch(string SessionId, DateTimeOffset AsOf,
    IReadOnlyList<ParentOrder> Targets, IReadOnlyList<SchedulePoint> Schedules,
    IReadOnlyList<WorkOrder> WorkOrders, IReadOnlyList<OrderMetadata> Metadata,
    IReadOnlyList<MarketQuote> Quotes);
