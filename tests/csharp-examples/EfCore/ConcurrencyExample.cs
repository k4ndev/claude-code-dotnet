using Microsoft.EntityFrameworkCore;

namespace CcdnExamples.EfCore.Concurrency;

// <doc:rowversion-mapping>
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
// </doc:rowversion-mapping>
