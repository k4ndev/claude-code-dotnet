using CcdnExamples.EfCore;
using CcdnExamples.EfCore.Concurrency;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata;
using Xunit;

namespace CcdnExamples.Tests;

public sealed class EfCoreExampleTests : IDisposable
{
    private readonly SqliteDatabase<SalesDbContext> _database = new(options => new SalesDbContext(options));

    public void Dispose() => _database.Dispose();

    [Fact]
    public async Task Keyset_projection_returns_ordered_bounded_pages_for_one_customer()
    {
        await using (var seed = _database.CreateContext())
        {
            seed.Orders.AddRange(
                new Order { Id = 5, CustomerId = 1, Total = 50m },
                new Order { Id = 1, CustomerId = 1, Total = 10m },
                new Order { Id = 3, CustomerId = 1, Total = 30m },
                new Order { Id = 2, CustomerId = 2, Total = 20m },
                new Order { Id = 4, CustomerId = 1, Total = 40m });
            await seed.SaveChangesAsync();
        }

        await using var db = _database.CreateContext();
        var first = await ProjectionExample.GetPageAsync(db, customerId: 1, afterId: 0, pageSize: 2, CancellationToken.None);
        var second = await ProjectionExample.GetPageAsync(db, customerId: 1, afterId: first[^1].Id, pageSize: 2, CancellationToken.None);
        var last = await ProjectionExample.GetPageAsync(db, customerId: 1, afterId: second[^1].Id, pageSize: 2, CancellationToken.None);

        Assert.Equal([new OrderSummary(1, 10m), new OrderSummary(3, 30m)], first);
        Assert.Equal([new OrderSummary(4, 40m), new OrderSummary(5, 50m)], second);
        Assert.Empty(last);
        Assert.Empty(db.ChangeTracker.Entries());
    }

    [Fact]
    public void Row_version_mapping_compiles_and_configures_a_concurrency_token()
    {
        // Model metadata only. SQLite does not generate SQL Server rowversion values, so database-side
        // concurrency behaviour must be verified against the real provider (see the example's note).
        var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite("Data Source=:memory:").Options;
        using var db = new AppDbContext(options);
        var property = db.Model.FindEntityType(typeof(InventoryItem))!.FindProperty(nameof(InventoryItem.RowVersion))!;
        Assert.True(property.IsConcurrencyToken);
        Assert.Equal(ValueGenerated.OnAddOrUpdate, property.ValueGenerated);
    }
}
