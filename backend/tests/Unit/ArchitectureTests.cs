using Monitoring.Application.Services;
using Monitoring.Domain.Monitoring;
using Xunit;

namespace Monitoring.UnitTests;

public sealed class ArchitectureTests
{
    [Fact]
    public void DomainHasNoApplicationInfrastructureOrApiDependencies()
    {
        var references = typeof(MonitoredTarget).Assembly.GetReferencedAssemblies();
        Assert.DoesNotContain(references, a => a.Name?.StartsWith("Monitoring.", StringComparison.Ordinal) == true);
        Assert.DoesNotContain(references, a => a.Name?.StartsWith("Microsoft.AspNetCore", StringComparison.Ordinal) == true);
        Assert.DoesNotContain(references, a => a.Name?.StartsWith("Microsoft.Data.Sqlite", StringComparison.Ordinal) == true);
    }

    [Fact]
    public void ApplicationDoesNotDependOnOuterAdapters()
    {
        var references = typeof(AlgoMonitoringService).Assembly.GetReferencedAssemblies();
        Assert.DoesNotContain(references, a => a.Name is "Monitoring.Infrastructure" or "Monitoring.Api");
        Assert.DoesNotContain(references, a => a.Name?.StartsWith("Microsoft.AspNetCore", StringComparison.Ordinal) == true);
        Assert.DoesNotContain(references, a => a.Name?.StartsWith("Microsoft.Data.Sqlite", StringComparison.Ordinal) == true);
    }
}
