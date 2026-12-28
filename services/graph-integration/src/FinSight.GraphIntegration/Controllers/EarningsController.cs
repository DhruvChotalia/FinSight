using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.SignalR;
using FinSight.GraphIntegration.Hubs;
using FinSight.GraphIntegration.Services;

namespace FinSight.GraphIntegration.Controllers;

[ApiController]
[Route("api/[controller]")]
public class EarningsController(
    GraphService graphService,
    IHubContext<FinSightHub> hubContext,
    IConfiguration config,
    ILogger<EarningsController> log) : ControllerBase
{
    /// <summary>
    /// Pull upcoming earnings events from a user's Microsoft 365 calendar
    /// and push them to the React dashboard via SignalR.
    /// </summary>
    [HttpGet("upcoming")]
    public async Task<IActionResult> GetUpcomingEarnings(
        [FromQuery] string? userPrincipalName = null,
        [FromQuery] int daysAhead = 30)
    {
        var upn = userPrincipalName ?? config["MicrosoftGraph:DefaultUserPrincipalName"];
        if (string.IsNullOrEmpty(upn))
            return BadRequest("userPrincipalName is required");

        var events = await graphService.GetUpcomingEarningsEventsAsync(upn, daysAhead);

        // Notify all connected dashboard clients
        foreach (var ev in events)
        {
            await hubContext.Clients.All.SendAsync("EarningsEventDetected", ev);
        }

        log.LogInformation("Fetched {Count} earnings events for {UPN}", events.Count, upn);
        return Ok(events);
    }
}
