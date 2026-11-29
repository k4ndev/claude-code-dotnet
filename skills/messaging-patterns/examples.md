# Messaging examples

## Transactional outbox record

Persist business state and an outbox message in the same database transaction. A hosted relay publishes pending rows; if it crashes after publish and before marking sent, the message can be sent again, so consumers must deduplicate.

```csharp
db.Orders.Add(order);
db.OutboxMessages.Add(new OutboxMessage
{
    Id = messageId,
    Type = "OrderPlaced.v1",
    Payload = JsonSerializer.Serialize(new OrderPlaced(order.Id))
});
// A single SaveChangesAsync writes both rows in one transaction; no manual transaction is needed.
await db.SaveChangesAsync(cancellationToken);
```

A single `SaveChangesAsync` call is already atomic. When a genuinely multi-step transaction is required and the provider's execution strategy retries (`EnableRetryOnFailure`), run the whole unit — `BeginTransactionAsync`, all `SaveChangesAsync` calls, and `CommitAsync` — inside `db.Database.CreateExecutionStrategy().ExecuteAsync(...)`; a user-initiated transaction outside the strategy is rejected by EF Core and cannot be replayed safely.

The relay's leasing/locking strategy must be provider-correct and bounded; do not hold a transaction open while publishing to the broker.

## Idempotent consumer transaction

Store the message ID with a uniqueness constraint in the same transaction as the business change. On duplicate key, treat the message as already processed only after confirming the prior commit; do not swallow unrelated database errors.