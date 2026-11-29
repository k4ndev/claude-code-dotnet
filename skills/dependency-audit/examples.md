# Dependency audit examples

## Central pinned versions

```xml
<!-- Directory.Packages.props -->
<Project>
  <PropertyGroup>
    <ManagePackageVersionsCentrally>true</ManagePackageVersionsCentrally>
  </PropertyGroup>
  <ItemGroup>
    <PackageVersion Include="Microsoft.EntityFrameworkCore.SqlServer" Version="10.0.0" />
  </ItemGroup>
</Project>
```

The version above is illustrative, not a recommendation: select a version supported by the repository's target frameworks and package policy. Audit resolved transitives too; central management alone does not establish safety.

## Honest report row

| Package | Resolved path | Evidence | Action | Status |
|---|---|---|---|---|
| `Example.Dependency` | `App -> Library -> Example.Dependency 1.2.3` | Scanner result dated YYYY-MM-DD; advisory source not independently verified | Check patched version and compatibility | Command run; license not checked |

Never convert “outdated” into “vulnerable” without advisory evidence.

## Source compatibility context

When evaluating an EF Core package update, inspect how the application consumes the provider API as well as the resolved version graph:

```csharp
public sealed class OrderReader(AppDbContext db)
{
    public Task<OrderSummary?> FindAsync(int id, CancellationToken cancellationToken) =>
        db.Orders
            .AsNoTracking()
            .Where(order => order.Id == id)
            .Select(order => new OrderSummary(order.Id, order.Total))
            .SingleOrDefaultAsync(cancellationToken);
}

public sealed record OrderSummary(int Id, decimal Total);
```

The snippet is compatibility context, not proof that a package version is safe. Restore and build the actual resolved graph after an approved upgrade.