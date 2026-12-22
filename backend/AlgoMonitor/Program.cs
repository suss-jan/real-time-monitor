using AlgoMonitor.Configuration;
using AlgoMonitor.Api;
using AlgoMonitor.Application;
using AlgoMonitor.Services;
using AlgoMonitor.Infrastructure;
var builder = WebApplication.CreateBuilder(args);
builder.AddOrderSource();
builder.Services.AddSignalR();
builder.Services.AddSingleton<OrderPublisher>();
builder.Services.AddSingleton<OrderStore>();
builder.Services.AddSingleton<PollingCoordinator>();
builder.Services.Configure<IngestionOptions>(builder.Configuration.GetRequiredSection("Ingestion"));
builder.Services.AddSingleton<TimeProvider>(TimeProvider.System);
builder.Services.AddHostedService<OrderPollingService>();
var app = builder.Build();
if (app.Environment.IsDevelopment())
{
    app.MapHub<OrdersHub>(OrdersHub.Route);
    app.MapGet("/api/orders/snapshot", (OrderStore store, HttpResponse response) =>
    {
        response.Headers.CacheControl = "no-store";
        return OrderSnapshot.From(store);
    });
    app.MapGet("/api/orders", (OrderStore store) =>
        store.GetTargetStatesSnapshot().Select(OrderRow.From));
}
app.Run();
