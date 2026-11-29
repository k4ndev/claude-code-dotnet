# Security examples

## Enforce tenant ownership at the server boundary

Incorrect: any authenticated user can load any invoice by changing its identifier.

```csharp
var invoice = await db.Invoices.FindAsync(new object[] { invoiceId }, cancellationToken);
```

The key values are passed as an array so the `CancellationToken` overload is selected; `FindAsync(invoiceId, cancellationToken)` would bind to `params object[]` and treat the token as a second key value. The defect shown is the missing ownership check, not the lookup syntax.

Correct: include the authorized tenant in the query, or use an equivalent resource authorization handler before returning sensitive data.

```csharp
var invoice = await db.Invoices
    .AsNoTracking()
    .SingleOrDefaultAsync(x => x.Id == invoiceId && x.TenantId == currentTenant.Id, cancellationToken);

if (invoice is null)
{
    return Results.NotFound();
}
```

Whether unauthorized resources return `404` or `403` is a deliberate disclosure policy. Test both a same-tenant and cross-tenant identity.

## Parameterize data access

Do not interpolate user-controlled values into SQL. Use LINQ or provider parameters; also review authorization separately because parameterization prevents injection, not unauthorized access.