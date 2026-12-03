using System.Text.Json;
using Microsoft.EntityFrameworkCore;

namespace CcdnExamples.Messaging;

public sealed class Order
{
    public Guid Id { get; set; }
    public Guid CustomerId { get; set; }
    public decimal Total { get; set; }
}

public sealed class OutboxMessage
{
    public Guid Id { get; set; }
    public required string Type { get; set; }
    public required string Payload { get; set; }
}

public sealed record OrderPlaced(Guid OrderId);

public sealed class OrderingDbContext(DbContextOptions<OrderingDbContext> options) : DbContext(options)
{
    public DbSet<Order> Orders => Set<Order>();
    public DbSet<OutboxMessage> OutboxMessages => Set<OutboxMessage>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        // <doc:outbox-mapping>
        modelBuilder.Entity<Order>().Property(x => x.Id).ValueGeneratedNever();
        modelBuilder.Entity<OutboxMessage>().Property(x => x.Id).ValueGeneratedNever();
        // </doc:outbox-mapping>
    }
}

public static class OutboxExample
{
    public static async Task<Order> PlaceOrderAsync(OrderingDbContext db, Guid customerId, decimal total, CancellationToken cancellationToken)
    {
        // <doc:outbox-record>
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
        // </doc:outbox-record>
        return order;
    }
}
