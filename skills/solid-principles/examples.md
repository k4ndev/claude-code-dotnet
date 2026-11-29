# SOLID examples

## Strategy for genuine variation

Incorrect: each new payment method expands a checkout branch that mixes selection and provider behavior.

```csharp
if (method == "card") { /* authorize card */ }
else if (method == "wallet") { /* authorize wallet */ }
```

Correct when providers have independent behavior and tests:

```csharp
public interface IPaymentAuthorizer
{
    bool CanAuthorize(string method);
    Task AuthorizeAsync(Payment payment, CancellationToken cancellationToken);
}

public sealed class PaymentService(IEnumerable<IPaymentAuthorizer> authorizers)
{
    public Task AuthorizeAsync(Payment payment, CancellationToken cancellationToken)
    {
        var authorizer = authorizers.SingleOrDefault(x => x.CanAuthorize(payment.Method))
            ?? throw new NotSupportedException($"Payment method '{payment.Method}' is not supported.");
        return authorizer.AuthorizeAsync(payment, cancellationToken);
    }
}
```

The interface is justified by real provider variation, not simply because tests can mock it. Validate duplicate/unknown method registrations at startup if configuration selects the implementation.

## Unjustified ISP split

Do not split a cohesive interface used by one consumer merely because it has several methods. Split when consumers have distinct responsibilities or unrelated changes force them to depend on each other.