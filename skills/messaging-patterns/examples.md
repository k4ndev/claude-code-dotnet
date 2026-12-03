# Messaging examples

## Transactional outbox record

Persist business state and an outbox message in the same database transaction. A hosted relay publishes pending rows; if it crashes after publish and before marking sent, the message can be sent again, so consumers must deduplicate.

The event payload is built before `SaveChangesAsync`, so `order.Id` must already be final; the application assigns the key (here a `Guid`).

<!-- doc-snippet: tests/csharp-examples/Messaging/OutboxExample.cs#outbox-record -->
```csharp
// The application assigns the key, so order.Id is final before SaveChangesAsync.
var order = new Order { Id = Guid.NewGuid(), CustomerId = customerId, Total = total };
db.Orders.Add(order);
db.OutboxMessages.Add(new OutboxMessage
{
    Id = Guid.NewGuid(),
    Type = "OrderPlaced.v1",
    Payload = JsonSerializer.Serialize(new OrderPlaced(order.Id))
});
// A single SaveChangesAsync writes both rows in one transaction; no manual transaction is needed.
await db.SaveChangesAsync(cancellationToken);
```

Map application-assigned keys as not database-generated:

<!-- doc-snippet: tests/csharp-examples/Messaging/OutboxExample.cs#outbox-mapping -->
```csharp
modelBuilder.Entity<Order>().Property(x => x.Id).ValueGeneratedNever();
modelBuilder.Entity<OutboxMessage>().Property(x => x.Id).ValueGeneratedNever();
```

With a database-generated (identity) key, `order.Id` is still the CLR default (`0`) when the payload is created, so the event would reference the wrong order. Either assign the key in the application as above, or create the outbox row only after the key is known inside one explicit transaction run by the execution strategy (below). `tests/csharp-examples` compiles this example and verifies on a relational provider (SQLite) that the event carries the stored ID, that both rows share one transaction, and that an outbox failure rolls back the order.

A single `SaveChangesAsync` call is already atomic. When a genuinely multi-step transaction is required and the provider's execution strategy retries (`EnableRetryOnFailure`), run the whole unit — `BeginTransactionAsync`, all `SaveChangesAsync` calls, and `CommitAsync` — inside `db.Database.CreateExecutionStrategy().ExecuteAsync(...)`; a user-initiated transaction outside the strategy is rejected by EF Core and cannot be replayed safely.

The relay's leasing/locking strategy must be provider-correct and bounded; do not hold a transaction open while publishing to the broker.

## Idempotent consumer transaction

Store the message ID with a uniqueness constraint in the same transaction as the business change. On duplicate key, treat the message as already processed only after confirming the prior commit; do not swallow unrelated database errors.