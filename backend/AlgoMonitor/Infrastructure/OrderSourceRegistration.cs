using AlgoMonitor.Application.Ports;
using AlgoMonitor.Infrastructure.Adapters;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

namespace AlgoMonitor.Infrastructure;

public static class OrderSourceRegistration
{
    public static void AddOrderSource(this IHostApplicationBuilder builder)
    {
        var provider = builder.Configuration["OrderSource:Provider"];
        if (provider != "Sqlite" || !builder.Environment.IsDevelopment())
            throw new InvalidOperationException(
                $"Unsupported order source '{provider}' in {builder.Environment.EnvironmentName}.");

        var file = builder.Configuration["OrderSource:Path"];
        ArgumentException.ThrowIfNullOrWhiteSpace(file);
        var path = Path.GetFullPath(file, builder.Environment.ContentRootPath);
        builder.Services.AddSingleton<SqliteConnection>(_ =>
        {
            var connection = new SqliteConnection(new SqliteConnectionStringBuilder
            {
                DataSource = path,
                Mode = SqliteOpenMode.ReadOnly,
                Pooling = false
            }.ToString());
            try
            {
                connection.Open();
                return connection;
            }
            catch
            {
                connection.Dispose();
                throw;
            }
        });

        builder.Services.AddSingleton<IOrderSource, SqliteOrderAdapter>();
    }
}
