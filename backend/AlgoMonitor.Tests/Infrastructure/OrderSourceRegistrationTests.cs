using AlgoMonitor.Application.Ports;
using AlgoMonitor.Infrastructure;
using AlgoMonitor.Infrastructure.Adapters;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Xunit;

namespace AlgoMonitor.Tests.Infrastructure;

public class OrderSourceRegistrationTests
{
    [Theory]
    [InlineData("Production", "Sqlite")]
    [InlineData("Development", "Unknown")]
    [InlineData("Development", null)]
    public void RejectsInvalidSources(string environment, string? provider)
    {
        var builder = Host.CreateApplicationBuilder(new HostApplicationBuilderSettings
        {
            EnvironmentName = environment
        });
        builder.Configuration["OrderSource:Provider"] = provider;
        builder.Configuration["OrderSource:Path"] = "test.db";
        Assert.Throws<InvalidOperationException>(() => builder.AddOrderSource());
    }

    [Fact]
    public void OpensDevelopmentDatabaseReadOnly()
    {
        var file = Path.GetTempFileName();
        try
        {
            var builder = Host.CreateApplicationBuilder(new HostApplicationBuilderSettings
            {
                EnvironmentName = Environments.Development,
                ContentRootPath = Path.GetDirectoryName(file)
            });
            builder.Configuration["OrderSource:Provider"] = "Sqlite";
            builder.Configuration["OrderSource:Path"] = Path.GetFileName(file);
            builder.AddOrderSource();
            using var host = builder.Build();
            Assert.IsType<SqliteOrderAdapter>(host.Services.GetRequiredService<IOrderSource>());
            var db = host.Services.GetRequiredService<SqliteConnection>();
            using var command = db.CreateCommand();
            command.CommandText = "CREATE TABLE probe (id INTEGER)";
            Assert.Equal(8, Assert.Throws<SqliteException>(() => command.ExecuteNonQuery()).SqliteErrorCode);
        }
        finally
        {
            File.Delete(file);
        }
    }
}
