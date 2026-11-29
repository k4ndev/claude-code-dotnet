# Performance examples

## Verify a query-count hypothesis

If a trace shows one query per row, project/aggregate in the database or batch related loading rather than optimizing an unrelated allocation. Record query count and p95 under the same seed data before and after; use `efcore-patterns` to inspect SQL and provider behavior.

```csharp
var summaries = await db.Orders
    .AsNoTracking()
    .Where(x => x.CreatedAt >= start && x.CreatedAt < end)
    .GroupBy(x => x.Status)
    .Select(group => new StatusCount(group.Key, group.Count()))
    .ToListAsync(cancellationToken);

public sealed record StatusCount(OrderStatus Status, int Count);
```

This changes semantics if grouping/filter boundaries do not match product rules; test those first and inspect the generated SQL.

## Benchmark caveat

Benchmarking a pure mapping method does not prove a database-backed endpoint's p95 improved. Use an end-to-end workload that includes the actual database, concurrency, serialization, and network path when those dominate.