# Clean Architecture examples

## Invert a real infrastructure dependency

Problem: application policy currently imports an EF Core implementation detail directly.

```csharp
// Application project: concrete infrastructure dependency makes the use case hard to run without the database.
public sealed class CloseOrder(AppDbContext db)
{
    public Task ExecuteAsync(int id, CancellationToken cancellationToken) =>
        db.Orders.Where(x => x.Id == id).ExecuteUpdateAsync(
            setters => setters.SetProperty(x => x.IsClosed, true), cancellationToken);
}
```

If the domain/application policy genuinely needs storage abstraction, define a narrow port where that policy is owned and implement it in Infrastructure:

```csharp
// Application project
public interface IOrderStore
{
    Task CloseAsync(int orderId, CancellationToken cancellationToken);
}

public sealed class CloseOrder(IOrderStore orders)
{
    public Task ExecuteAsync(int id, CancellationToken cancellationToken) =>
        orders.CloseAsync(id, cancellationToken);
}
```

Infrastructure can implement `IOrderStore` with EF Core and the executable composition root wires it. Keep the port use-case-shaped; do not create a generic repository that merely mirrors `DbSet`.

## Over-layering anti-example

Adding `IProductNameProvider`, `ProductNameProviderFactory`, and a separate project for one constant used in one place adds indirection without removing a real dependency or change risk. Keep the value local until a second implementation or clear ownership boundary appears.