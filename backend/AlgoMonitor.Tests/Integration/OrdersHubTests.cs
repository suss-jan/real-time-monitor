using AlgoMonitor.Application;
using AlgoMonitor.Application.Ports;
using AlgoMonitor.Domain;
using System.Text.Json;
using System.Net.WebSockets;
using System.Text;
using AlgoMonitor.Api;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace AlgoMonitor.Tests.Integration;

public class OrdersHubTests
{
    [Fact]
    public async Task OrdersHub_AcceptsJsonHandshake()
    {
        var builder = WebApplication.CreateBuilder();
        builder.Services.AddSignalR();
        builder.Services.AddSingleton<OrderStore>();
        builder.Services.AddSingleton<TimeProvider>(new Microsoft.Extensions.Time.Testing.FakeTimeProvider());
        builder.Services.AddSingleton<OrderPublisher>();
        await using var app = builder.Build();
        app.MapHub<OrdersHub>(OrdersHub.Route);
        app.Urls.Add("http://127.0.0.1:0");
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        var token = timeout.Token;
        await app.StartAsync(token);

        using var socket = new ClientWebSocket();
        var uri = new UriBuilder(app.Urls.Single()) { Scheme = "ws", Path = "/hubs/orders" };
        await socket.ConnectAsync(uri.Uri, token);
        var request = Encoding.UTF8.GetBytes("{\"protocol\":\"json\",\"version\":1}\u001e");
        await socket.SendAsync(request.AsMemory(), WebSocketMessageType.Text, true, token);

        var reply = new byte[3];
        for (int offset = 0; offset < reply.Length;)
        {
            var frame = await socket.ReceiveAsync(reply.AsMemory(offset), token);
            Assert.Equal(WebSocketMessageType.Text, frame.MessageType);
            offset += frame.Count;
        }
        Assert.Equal("{}\u001e", Encoding.UTF8.GetString(reply));
        var store = app.Services.GetRequiredService<OrderStore>();
        var coordinator = new PollingCoordinator(new Source(), store);
        var publisher = app.Services.GetRequiredService<OrderPublisher>();
        await publisher.PublishAsync(await coordinator.PollOnceAsync(token), token);
        var delta = await ReceiveAsync(socket, token);
        Assert.Equal("OrdersChanged", delta.GetProperty("target").GetString());
        var payload = delta.GetProperty("arguments")[0];
        Assert.Equal(store.InstanceId, payload.GetProperty("instanceId").GetGuid());
        Assert.Equal(1, payload.GetProperty("version").GetInt64());
        Assert.Equal("Working", payload.GetProperty("orders")[0].GetProperty("state").GetString());
        // Verify that an idle poll confirms the latest version
        var idle = await coordinator.PollOnceAsync(token);
        Assert.Null(idle);
        await publisher.PublishAsync(idle, token);
        var heartbeat = await ReceiveAsync(socket, token);
        Assert.Equal("OrdersHeartbeat", heartbeat.GetProperty("target").GetString());
        var stamp = heartbeat.GetProperty("arguments")[0];
        Assert.Equal(store.InstanceId, stamp.GetProperty("instanceId").GetGuid());
        Assert.Equal(1, stamp.GetProperty("version").GetInt64());

        // Suppress another heartbeat within the interval
        await publisher.PublishAsync(null, token);
        await publisher.PublishAsync(await coordinator.ReconcileAsync(token), token);
        var reset = await ReceiveAsync(socket, token);
        Assert.Equal("OrdersReset", reset.GetProperty("target").GetString());
        Assert.Equal(2, reset.GetProperty("arguments")[0].GetProperty("version").GetInt64());
        await socket.CloseAsync(WebSocketCloseStatus.NormalClosure, null, token);
    }

    private sealed class Source : IOrderSource
    {
        public Task<SourceBatch<TargetState>> GetTargetStatesAsync(SourceCursor? cursor, CancellationToken cancellationToken)
        {
            var row = new TargetState(new(1, 1001), new(2026, 3, 18), new(9, 30), "Working");
            return Task.FromResult(new SourceBatch<TargetState>([row], new("1")));
        }
    }

    private static async Task<JsonElement> ReceiveAsync(ClientWebSocket socket, CancellationToken token)
    {
        var buffer = new byte[4096];
        var count = 0;
        while (count < buffer.Length)
        {
            var result = await socket.ReceiveAsync(buffer.AsMemory(count), token);
            Assert.Equal(WebSocketMessageType.Text, result.MessageType);
            count += result.Count;
            if (result.EndOfMessage) break;
        }
        Assert.Equal(0x1e, buffer[count - 1]);
        return JsonSerializer.Deserialize<JsonElement>(buffer.AsSpan(0, count - 1));
    }
}
