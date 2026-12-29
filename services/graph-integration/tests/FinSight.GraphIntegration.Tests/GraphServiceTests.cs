using Xunit;
using FluentAssertions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using FinSight.GraphIntegration.Services;

namespace FinSight.GraphIntegration.Tests;

public class GraphServiceTests
{
    private static GraphService Create(string value) => new(
        new ConfigurationBuilder().AddInMemoryCollection(
            new[] { "TenantId", "ClientId", "ClientSecret", "TeamsTeamId", "TeamsChannelId" }
                .Select(k => KeyValuePair.Create($"MicrosoftGraph:{k}", (string?)value))).Build(),
        NullLogger<GraphService>.Instance);

    [Fact]
    public void EmptySettings_ConstructsAsUnconfigured() =>
        Create("").IsConfigured.Should().BeFalse();

    [Fact]
    public void SuppliedSettings_IsConfigured() =>
        Create("test-value").IsConfigured.Should().BeTrue();
}
