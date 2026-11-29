# EF Core examples

## Bounded projection for a read endpoint

Incorrect: materializes every matching entity and tracks it even though the response needs two fields.

```csharp
var orders = await db.Orders.Where(x => x.CustomerId == customerId).ToListAsync(cancellationToken);
```

Correct: stable ordering, server-side projection, limit, and no tracking for this read-only result.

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

`IsRowVersion()` is provider-specific in effect; verify the database provider and migration output rather than assuming every relational database generates a SQL Server rowversion.