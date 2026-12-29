using System;
using System.Collections.Generic;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FinSight.GraphIntegration.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "AgentAnalysisResults",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Query = table.Column<string>(type: "text", nullable: false),
                    Answer = table.Column<string>(type: "text", nullable: false),
                    AgentUsed = table.Column<string>(type: "text", nullable: false),
                    Ticker = table.Column<string>(type: "text", nullable: true),
                    ContextChunksUsed = table.Column<int>(type: "integer", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ToolsInvoked = table.Column<List<string>>(type: "jsonb", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AgentAnalysisResults", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "EarningsEvents",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Ticker = table.Column<string>(type: "text", nullable: false),
                    CompanyName = table.Column<string>(type: "text", nullable: false),
                    EventDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EventType = table.Column<string>(type: "text", nullable: false),
                    TeamsEventId = table.Column<string>(type: "text", nullable: true),
                    CalendarEventId = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EarningsEvents", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "RiskAlerts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Ticker = table.Column<string>(type: "text", nullable: false),
                    CompanyName = table.Column<string>(type: "text", nullable: false),
                    AlertType = table.Column<string>(type: "text", nullable: false),
                    Summary = table.Column<string>(type: "text", nullable: false),
                    RiskScore = table.Column<double>(type: "double precision", nullable: false),
                    RiskFactors = table.Column<List<string>>(type: "jsonb", nullable: false),
                    DetectedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TeamsNotified = table.Column<bool>(type: "boolean", nullable: false),
                    EmailSent = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_RiskAlerts", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_AgentAnalysisResults_CompletedAt",
                table: "AgentAnalysisResults",
                column: "CompletedAt");

            migrationBuilder.CreateIndex(
                name: "IX_AgentAnalysisResults_Ticker",
                table: "AgentAnalysisResults",
                column: "Ticker");

            migrationBuilder.CreateIndex(
                name: "IX_EarningsEvents_EventDate",
                table: "EarningsEvents",
                column: "EventDate");

            migrationBuilder.CreateIndex(
                name: "IX_EarningsEvents_Ticker",
                table: "EarningsEvents",
                column: "Ticker");

            migrationBuilder.CreateIndex(
                name: "IX_RiskAlerts_AlertType",
                table: "RiskAlerts",
                column: "AlertType");

            migrationBuilder.CreateIndex(
                name: "IX_RiskAlerts_DetectedAt",
                table: "RiskAlerts",
                column: "DetectedAt");

            migrationBuilder.CreateIndex(
                name: "IX_RiskAlerts_Ticker",
                table: "RiskAlerts",
                column: "Ticker");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "AgentAnalysisResults");

            migrationBuilder.DropTable(
                name: "EarningsEvents");

            migrationBuilder.DropTable(
                name: "RiskAlerts");
        }
    }
}
