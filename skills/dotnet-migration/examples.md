# .NET migration examples

## Staged target change

```xml
<PropertyGroup>
  <TargetFramework>net10.0</TargetFramework>
  <Nullable>enable</Nullable>
</PropertyGroup>
```

This is only the project-file part. Align SDK pin, CI SDK, runtime/container base image, package/provider support, analyzer baselines, and integration tests before declaring migration complete.

## Validation matrix

| Stage | Evidence |
|---|---|
| Restore/build | Exact SDK and analyzer output |
| Tests | Unit and integration suites per target |
| Publish | RID/configuration used in deployment |
| Runtime | Startup, health, TLS, globalization, native dependencies |
| Rollout | Compatibility window, rollback path, monitoring |

Do not treat a successful local `dotnet build` as proof that the production image runs.

## Replace a legacy blocking HTTP call

Incorrect legacy shape: synchronous network I/O blocks the caller and offers no cancellation path.

```csharp
public string ReadStatus(Uri endpoint)
{
    using var client = new System.Net.WebClient();
    return client.DownloadString(endpoint);
}
```

Modern hosted application shape: register a typed client with `IHttpClientFactory`, set an intentional timeout, and propagate cancellation.

```csharp
public sealed class StatusClient(HttpClient client)
{
    public Task<string> ReadStatusAsync(Uri endpoint, CancellationToken cancellationToken) =>
        client.GetStringAsync(endpoint, cancellationToken);
}
```

This changes call shape and lifetime ownership; update callers/tests and confirm all target frameworks support the overload.