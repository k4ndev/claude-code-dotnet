# ASP.NET Core examples

## Validate options at startup (.NET 8+)

Incorrect: invalid configuration is discovered only when a request happens to use it.

```csharp
builder.Services.Configure<PaymentsOptions>(builder.Configuration.GetSection("Payments"));
```

Correct: bind and validate required settings before serving traffic.

```csharp
using System.ComponentModel.DataAnnotations;

builder.Services.AddOptions<PaymentsOptions>()
    .Bind(builder.Configuration.GetSection("Payments"))
    .ValidateDataAnnotations()
    .Validate(options => Uri.TryCreate(options.BaseAddress, UriKind.Absolute, out _),
        "Payments:BaseAddress must be an absolute URI.")
    .ValidateOnStart();

public sealed class PaymentsOptions
{
    [Required]
    public string BaseAddress { get; init; } = "";
}
```

Never include secret values in validation errors or logs. Keep secrets in an appropriate secret provider rather than checked-in settings.

## Typed outbound client

Incorrect: constructing a new client per call bypasses the intended factory-managed handler lifetime.

```csharp
var client = new HttpClient();
var response = await client.GetAsync("https://payments.example/health");
```

Correct registration and use:

```csharp
builder.Services.AddHttpClient<PaymentsClient>(client =>
{
    client.BaseAddress = new Uri("https://payments.example/");
    client.Timeout = TimeSpan.FromSeconds(5);
});

public sealed class PaymentsClient(HttpClient client)
{
    public async Task<HttpResponseMessage> GetStatusAsync(CancellationToken cancellationToken) =>
        await client.GetAsync("health", cancellationToken);
}
```

The caller still owns/disposes the returned `HttpResponseMessage`; use a response DTO in production if leaking raw HTTP details is not part of the application boundary.