# Design pattern examples

## Strategy for a variable shipping policy

```csharp
public interface IShippingRate
{
    string Zone { get; }
    decimal Calculate(decimal weightKg);
}

public sealed class ShippingQuote(IEnumerable<IShippingRate> rates)
{
    public decimal For(string zone, decimal weightKg)
    {
        var rate = rates.SingleOrDefault(x => x.Zone == zone)
            ?? throw new ArgumentOutOfRangeException(nameof(zone), "Unknown shipping zone.");
        return rate.Calculate(weightKg);
    }
}
```

Register known implementations with DI and validate duplicate zones. This becomes worthwhile when rates vary by policy; for two immutable cases with no independent behavior, a switch expression may be clearer and safer.

## Do not invent a factory

If an application always constructs one `CsvExporter` with no variable dependencies, `new CsvExporter()` at the composition point is clearer than `IExporterFactory` plus a factory implementation. Add a factory only when creation decisions/lifetimes are genuinely variable or complex.