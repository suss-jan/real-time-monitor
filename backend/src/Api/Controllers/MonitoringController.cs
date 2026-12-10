using Microsoft.AspNetCore.Mvc;
using Monitoring.Api.Telemetry;
using Monitoring.Application.DTOs;
using Monitoring.Application.Interfaces.Inbound;

namespace Monitoring.Api.Controllers;

[ApiController]
[Route("api/monitoring")]
public sealed class MonitoringController(IMonitoringQueries engine, MonitorTelemetry telemetry) : ControllerBase
{
    [HttpGet("snapshot")]
    [ProducesResponseType<Snapshot>(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public ActionResult<Snapshot> Snapshot()
    {
        var snapshot = engine.GetSnapshot();
        if (!telemetry.IsReady || snapshot is null)
            return StatusCode(StatusCodes.Status503ServiceUnavailable);
        return Ok(snapshot);
    }

    [HttpGet("orders/{targetId}")]
    [ProducesResponseType<TargetDetail>(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public ActionResult<TargetDetail> Detail(string targetId)
    {
        var snapshot = engine.GetSnapshot();
        if (!telemetry.IsReady || snapshot is null) return StatusCode(StatusCodes.Status503ServiceUnavailable);
        var detail = snapshot.Details.FirstOrDefault(d => d.TargetId == targetId);
        return detail is null ? NotFound() : Ok(detail);
    }
}
