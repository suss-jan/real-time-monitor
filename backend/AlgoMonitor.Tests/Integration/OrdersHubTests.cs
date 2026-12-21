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
        await socket.CloseAsync(WebSocketCloseStatus.NormalClosure, null, token);
    }
}
