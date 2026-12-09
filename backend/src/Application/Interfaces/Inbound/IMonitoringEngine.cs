using Monitoring.Application.DTOs;
using Monitoring.Domain.Entities;

namespace Monitoring.Application.Interfaces.Inbound;

public interface IMonitoringEngine
{
    DeltaBatch Apply(SourceBatch batch);
    Snapshot? GetSnapshot();
}
