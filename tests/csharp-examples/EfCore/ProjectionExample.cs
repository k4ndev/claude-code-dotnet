using Microsoft.EntityFrameworkCore;

namespace CcdnExamples.EfCore;

public sealed class Order
{
    public int Id { get; set; }
    public int CustomerId { get; set; }
    public decimal Total { get; set; }
}

public sealed class SalesDbContext(DbContextOptions<SalesDbContext> options) : DbContext(options)
{
    public DbSet<Order> Orders => Set<Order>();
}

// <doc:keyset-summary-record>
public sealed record OrderSummary(int Id, decimal Total);
// </doc:keyset-summary-record>

public static class ProjectionExample
{
    public static async Task<List<OrderSummary>> GetPageAsync(SalesDbContext db, int customerId, int afterId, int pageSize, CancellationToken cancellationToken)
    {
        // <doc:keyset-projection>
        var orders = await db.Orders
            .AsNoTracking()
            .Where(x => x.CustomerId == customerId && x.Id > afterId)
            .OrderBy(x => x.Id)
            .Select(x => new OrderSummary(x.Id, x.Total))
            .Take(pageSize)
            .ToListAsync(cancellationToken);
        // </doc:keyset-projection>
        return orders;
    }
}
