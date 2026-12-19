# dotnet-aspnet

Minimal ASP.NET Core 10 (LTS) web application used to verify the .NET S2I
builder and runtime images.

## Endpoints

| Method | Path      | Response                                     |
|--------|-----------|----------------------------------------------|
| `GET`  | `/health` | `200` `{"status":"UP"}` (`application/json`) |
| `GET`  | `/`       | `200` `Hello from dotnet-aspnet`             |

`/health` uses ASP.NET Core's built-in health checks middleware (`AddHealthChecks` / `MapHealthChecks`).

## Configuration

| Variable                | Default | Description         |
|-------------------------|---------|---------------------|
| `ASPNETCORE_HTTP_PORTS` | `8080`  | HTTP listening port |

## Build & Run

Requires .NET 10 SDK.

```bash
# Run unit tests
dotnet test

# Publish Release output
dotnet publish src/DotnetAspnet/DotnetAspnet.csproj -c Release -o out

# Run and check health
ASPNETCORE_HTTP_PORTS=8080 dotnet out/DotnetAspnet.dll &
curl http://localhost:8080/health
```

## S2I Test

`Dockerfile` performs a two-stage build (`localhost/dotnet-builder:dev` ->
`localhost/dotnet-runtime:dev`) with unit tests enabled by default (`RUN_TESTS=true`).
`test-config.mk` configures the health-check path (`/health`).
