using Monitoring.Application.DTOs;

namespace Monitoring.Application.Interfaces.Inbound;

public interface IMonitoringQueries
{
    Snapshot? GetSnapshot();
}
