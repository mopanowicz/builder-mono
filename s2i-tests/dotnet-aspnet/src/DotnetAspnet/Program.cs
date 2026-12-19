using System.Text.Json;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.Extensions.Diagnostics.HealthChecks;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddHealthChecks();

var app = builder.Build();

app.MapHealthChecks("/health", new HealthCheckOptions
{
    ResponseWriter = async (context, report) =>
    {
        context.Response.ContentType = "application/json";
        context.Response.Headers.CacheControl = "no-store";
        var status = report.Status == HealthStatus.Healthy ? "UP" : "DOWN";
        await context.Response.WriteAsync(JsonSerializer.Serialize(new { status }));
    }
});

app.MapGet("/", () => Results.Text("Hello from dotnet-aspnet\n", "text/plain; charset=utf-8"));

app.Run();

public partial class Program;
