using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using FinSight.GraphIntegration.Data;

namespace FinSight.GraphIntegration.Controllers;

[ApiController]
[Route("api/[controller]")]
public class HealthController(FinSightDbContext db) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> Health()
    {
        try
        {
            await db.Database.CanConnectAsync();
            var alertCount = await db.RiskAlerts.CountAsync();
            return Ok(new
            {
                status = "ok",
                service = "graph-integration",
                database = "connected",
                alertCount,
            });
        }
        catch (Exception ex)
        {
            return StatusCode(503, new { status = "degraded", error = ex.Message });
        }
    }
}
