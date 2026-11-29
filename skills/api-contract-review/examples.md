# API contract examples

## Enum wire compatibility

Changing JSON from `"Pending"` to `0` (or vice versa) can break consumers even though the C# enum is unchanged. Check `JsonStringEnumConverter`, serializer options, OpenAPI, and captured consumer expectations before assigning compatibility.

```csharp
public enum OrderState
{
    Pending = 0,
    Paid = 1,
    Cancelled = 2
}
```

Pin the wire representation in contract tests instead of relying on an implicit default:

```csharp
var options = new JsonSerializerOptions(JsonSerializerDefaults.Web);
var json = JsonSerializer.Serialize(new OrderResponse(OrderState.Paid), options);
Assert.Equal("{\"state\":1}", json);

public sealed record OrderResponse(OrderState State);
```

If string enum output is intended, register the converter explicitly and treat the transition as a consumer-visible change.

## Safer additive evolution

Adding an optional response field is often compatible but not universally so; test strict generated clients, document null/default behavior, and avoid changing existing field meaning.