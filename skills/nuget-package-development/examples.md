# NuGet package development examples

## Intentional package metadata

```xml
<PropertyGroup>
  <PackageId>Contoso.Ordering</PackageId>
  <Version>1.0.0</Version>
  <Description>Typed primitives for order processing.</Description>
  <PackageReadmeFile>README.md</PackageReadmeFile>
  <PackageLicenseExpression>MIT</PackageLicenseExpression>
  <RepositoryUrl>https://github.com/contoso/ordering</RepositoryUrl>
  <PublishRepositoryUrl>true</PublishRepositoryUrl>
  <IncludeSymbols>true</IncludeSymbols>
  <SymbolPackageFormat>snupkg</SymbolPackageFormat>
</PropertyGroup>

<ItemGroup>
  <None Include="README.md" Pack="true" PackagePath="\" />
</ItemGroup>
```

License and repository values must reflect the actual project and legal approval; never copy these illustrative values without checking.

## Verify API and package contents

Build a `.nupkg`, inspect its manifest/files, install it from a local feed into a clean consumer project for each supported TFM, and compare the public API with the last released package using SDK-supported API compatibility tooling. A successful library build alone does not validate package usability.

## Keep a stable public contract

```csharp
namespace Contoso.Ordering;

public readonly record struct OrderId(Guid Value);

public interface IOrderLookup
{
    Task<OrderSummary?> FindAsync(OrderId id, CancellationToken cancellationToken = default);
}

public sealed record OrderSummary(OrderId Id, decimal Total);
```

Treat changing `OrderId` representation, method nullability, or cancellation defaults as a public compatibility decision. Compare with the last published API and use SemVer according to the package's declared compatibility policy.