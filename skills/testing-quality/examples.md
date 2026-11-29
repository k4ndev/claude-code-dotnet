# Testing examples

## Deterministic xUnit test

```csharp
public sealed class PriceCalculatorTests
{
    [Theory]
    [InlineData(100m, 0.1m, 90m)]
    [InlineData(50m, 0m, 50m)]
    public void ApplyDiscount_returns_expected_total(decimal subtotal, decimal rate, decimal expected)
    {
        var actual = PriceCalculator.ApplyDiscount(subtotal, rate);

        Assert.Equal(expected, actual);
    }
}
```

Use the repository's test framework and include invalid-boundary cases if those are part of the contract.

## Flaky alternative

```csharp
await Task.Delay(500); // elapsed time does not prove the asynchronous operation completed
Assert.True(worker.Completed);
```

Await a completion task, use a `TaskCompletionSource` gate, or assert through a deterministic test seam instead of sleeping.