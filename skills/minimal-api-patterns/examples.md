# Minimal API examples

## Explicit route contract and authorization

Incorrect: persistence entity is exposed directly, access policy is implicit, and no response metadata is declared.

```csharp
app.MapGet("/orders/{id}", async (int id, AppDbContext db) =>
    await db.Orders.FindAsync(id));
```

Correct (.NET 8+): use a DTO, group policy, typed results, and cancellation.

```csharp
using Microsoft.AspNetCore.Http.HttpResults;
using Microsoft.EntityFrameworkCore;

var orders = app.MapGroup("/orders").RequireAuthorization();
orders.MapGet("/{id:int}", async Task<Results<Ok<OrderResponse>, NotFound>> (
    int id, AppDbContext db, CancellationToken cancellationToken) =>
{
    var order = await db.Orders
        .AsNoTracking()
        .Where(x => x.Id == id)
        .Select(x => new OrderResponse(x.Id, x.Total))
        .SingleOrDefaultAsync(cancellationToken);

    return order is null ? TypedResults.NotFound() : TypedResults.Ok(order);
})
.WithName("GetOrder")
.Produces<OrderResponse>(StatusCodes.Status200OK)
.Produces(StatusCodes.Status404NotFound);

public sealed record OrderResponse(int Id, decimal Total);
```

The snippet assumes `AppDbContext.Orders` has `Id` and `Total`, authentication/authorization services are configured, and the .NET 8 Minimal API typed-result APIs are available. Add resource ownership authorization where the policy requires it; authentication alone is not sufficient.

## Boundary test cases

Test an authenticated existing order (`200` + documented DTO), unknown order (`404`), unauthenticated request (`401`), and a caller who is authenticated but not allowed to view that resource (`403` or the application's deliberate concealment policy).