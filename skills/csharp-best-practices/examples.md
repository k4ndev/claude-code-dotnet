# C# examples

## Parse machine data with explicit culture

Incorrect: output depends on the machine's current locale (`1,25` may be interpreted differently).

```csharp
var amount = decimal.Parse(csvAmount);
```

Correct for a CSV contract that defines invariant numeric syntax:

```csharp
using System.Globalization;

if (!decimal.TryParse(csvAmount, NumberStyles.Number, CultureInfo.InvariantCulture, out var amount))
{
    throw new FormatException("The amount field is invalid.");
}
```

The contract—not a global preference—chooses the culture. For user-entered values, parse using the user's selected culture instead.

## Dispose resources only when owned

Incorrect: disposing an injected client can break other consumers that share it.

```csharp
public sealed class ReportSender(HttpClient client)
{
    public async Task SendAsync(Uri endpoint, CancellationToken cancellationToken)
    {
        using (client)
        {
            using var response = await client.GetAsync(endpoint, cancellationToken);
            response.EnsureSuccessStatusCode();
        }
    }
}
```

Correct: the factory/DI container owns the injected client; dispose the per-request response.

```csharp
public sealed class ReportSender(HttpClient client)
{
    public async Task SendAsync(Uri endpoint, CancellationToken cancellationToken)
    {
        using var response = await client.GetAsync(endpoint, cancellationToken);
        response.EnsureSuccessStatusCode();
    }
}
```

With `IHttpClientFactory`, the handler pool manages handler lifetime; do not capture request-scoped state in a typed client registered as a singleton.