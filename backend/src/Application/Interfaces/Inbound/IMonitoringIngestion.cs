using Monitoring.Application.DTOs;
using Monitoring.Domain.Entities;

namespace Monitoring.Application.Interfaces.Inbound;

public interface IMonitoringIngestion
{
    DeltaBatch Apply(SourceBatch batch);
}
