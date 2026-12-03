# EF Core examples

## Bounded projection for a read endpoint

Incorrect: materializes every matching entity and tracks it even though the response needs two fields.

```csharp
var orders = await db.Orders.Where(x => x.CustomerId == customerId).ToListAsync(cancellationToken);
```

Correct: stable ordering, server-side projection, limit, and no tracking for this read-only result.

<!-- doc-snippet: tests/csharp-examples/EfCore/ProjectionExample.cs#keyset-projection tests/csharp-examples/EfCore/ProjectionExample.cs#keyset-summary-record -->
```csharp
var orders = await db.Orders
    .AsNoTracking()
    .Where(x => x.CustomerId == customerId && x.Id > afterId)
    .OrderBy(x => x.Id)
    .Select(x => new OrderSummary(x.Id, x.Total))
    .Take(pageSize)
    .ToListAsync(cancellationToken);

public sealed record OrderSummary(int Id, decimal Total);
```

Validate `pageSize` at the boundary and impose a maximum. Inspect generated SQL and query plan for the real provider before claiming a performance improvement; ensure the ordering key and cursor semantics match the product contract.

## Optimistic concurrency

For a SQL Server row-version token, map the property as a concurrency token and handle `DbUpdateConcurrencyException` as a conflict/reload decision. Do not retry blindly if the user's update must be reconciled.

<!-- doc-snippet: tests/csharp-examples/EfCore/ConcurrencyExample.cs#rowversion-mapping -->
```csharp
public sealed class InventoryItem
{
    public int Id { get; set; }
    public int Quantity { get; set; }
    public byte[] RowVersion { get; set; } = [];
}

public sealed class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.Entity<InventoryItem>()
            .Property(x => x.RowVersion)
            .IsRowVersion();
    }
}
```

`IsRowVersion()` is provider-specific in effect; verify the database provider and migration output rather than assuming every relational database generates a SQL Server rowversion. `tests/csharp-examples` compiles both examples, runs the keyset projection against SQLite, and checks only the row-version model metadata; SQL Server concurrency behaviour is not exercised there.