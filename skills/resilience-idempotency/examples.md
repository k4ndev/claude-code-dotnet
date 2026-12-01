# Resilience and idempotency examples

## Unsafe: retrying a payment without a key

```csharp
var policy = Policy
    .Handle<HttpRequestException>()
    .OrResult<HttpResponseMessage>(response => (int)response.StatusCode >= 500)
    .RetryAsync(3);

using var response = await policy.ExecuteAsync(
    () => httpClient.PostAsJsonAsync("/payments", payment, cancellationToken));
```

If the provider accepted the first charge but its response was lost, this can charge the customer again. The policy does not create idempotency; it only repeats the request.

## Safer: one persisted key across bounded attempts

The operation store below returns the same durable key for the same logical payment after retries or process restarts. The provider must explicitly support this key and deduplicate the effect; otherwise reconcile the ambiguous result instead of using this retry.

```csharp
const int MaxRetryAttempts = 3;
var idempotencyKey = await paymentOperations.GetOrCreateKeyAsync(payment.Id, cancellationToken);

var pipeline = new ResiliencePipelineBuilder<PaymentAttempt>()
    .AddRetry(new RetryStrategyOptions<PaymentAttempt>
    {
        MaxRetryAttempts = MaxRetryAttempts,
        Delay = TimeSpan.FromMilliseconds(200),
        BackoffType = DelayBackoffType.Exponential,
        UseJitter = true,
        ShouldHandle = new PredicateBuilder<PaymentAttempt>()
            .Handle<HttpRequestException>(exception => transientFailureClassifier.IsTransient(exception))
            .HandleResult(result => result.StatusCode is
                HttpStatusCode.RequestTimeout or
                HttpStatusCode.TooManyRequests or
                HttpStatusCode.BadGateway or
                HttpStatusCode.ServiceUnavailable or
                HttpStatusCode.GatewayTimeout),
        DelayGenerator = static args =>
            new ValueTask<TimeSpan?>(args.Outcome.Result?.RetryAfter),
    })
    .Build();

var attempt = await pipeline.ExecuteAsync(
    async token =>
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, "/payments")
        {
            Content = JsonContent.Create(payment),
        };
        request.Headers.Add("Idempotency-Key", idempotencyKey);

        using var response = await httpClient.SendAsync(request, token);
        var body = await response.Content.ReadAsStringAsync(token);
        return new PaymentAttempt(response.StatusCode, body, GetRetryAfter(response));
    },
    cancellationToken);

static TimeSpan? GetRetryAfter(HttpResponseMessage response)
{
    var header = response.Headers.RetryAfter;
    var delay = header?.Delta ?? (header?.Date is { } date ? date - DateTimeOffset.UtcNow : null);
    return delay is { } value && value > TimeSpan.Zero ? value : null;
}

sealed record PaymentAttempt(HttpStatusCode StatusCode, string Body, TimeSpan? RetryAfter);
```

Use the Polly v8 package/API version present in the application. `transientFailureClassifier` is application-specific: classify actual transient transport failures and exclude permanent TLS/configuration failures. Add an overall timeout outside the retry loop and an attempt timeout inside it; the code above focuses on retry classification and key reuse. Put the retry in one layer only, recreate the request/body for every attempt, and keep the same key and payload. The `DelayGenerator` uses a server-provided `Retry-After` when present; otherwise the configured exponential delay and jitter apply. Dispose each response before another attempt.

## Receiver-side deduplication contract

Before causing the side effect, atomically reserve a record uniquely scoped by the authenticated tenant/client, operation, and key, and store a stable hash of the request. On a repeated request:

- Same key and same payload, completed: return the recorded result without repeating the effect.
- Same key and same payload, still running: return a documented status resource or `409` with `Retry-After`; do not start a second effect.
- Same key and different payload: reject with `409` or `422`.

Commit the reservation and local database mutation together when possible. A provider charge is outside that database transaction: pass the stable key to a provider that supports deduplication, persist operation state, and reconcile after ambiguous failures. Define key retention to cover the maximum retry/recovery window; a local key without receiver support does not prevent duplicate charges.