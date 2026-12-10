using Monitoring.Domain.Alerts;

namespace Monitoring.Domain.Monitoring;

public enum MonitoringStatus { Late, AtRisk, OnTrack, NotEvaluated }

/// <summary>Business-level summary of applicable rules; a missing required input is not success.</summary>
public static class MonitoringAssessment
{
    public static MonitoringStatus Determine(RuleOutcome schedule, RuleOutcome price, int openAlertCount)
    {
        if (schedule == RuleOutcome.Breached) return MonitoringStatus.Late;
        if (price == RuleOutcome.Breached) return MonitoringStatus.AtRisk;
        if (openAlertCount > 0 || schedule == RuleOutcome.Unavailable || price == RuleOutcome.Unavailable)
            return MonitoringStatus.NotEvaluated;
        return schedule == RuleOutcome.Healthy || price == RuleOutcome.Healthy
            ? MonitoringStatus.OnTrack : MonitoringStatus.NotEvaluated;
    }
}
