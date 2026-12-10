namespace Monitoring.Api.Configuration;

public sealed class PublicationOptions
{
    public int BufferCapacity { get; set; } = 64;
    public int TimeoutMs { get; set; } = 500;
}
