# Logging and observability examples

## Structured log and bounded metric

```csharp
logger.LogWarning("Payment provider returned {StatusCode} for order {OrderId}", statusCode, orderId);
requestCounter.Add(1, new KeyValuePair<string, object?>("outcome", "failure"));
```

Use `OrderId` only if policy permits it and logs are access-controlled; do not use it as a metric dimension because it creates unbounded cardinality. Never attach credentials or raw payment data.

## Incorrect interpolation

```csharp
logger.LogInformation($"Payment failed for {orderId}: {exception.Message}");
```

Prefer stable templates and structured exception handling at the layer that can classify the failure. Confirm each sink's redaction behavior; structured properties are not automatically safe.