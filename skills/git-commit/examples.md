# Git commit examples

## Scoped message

```text
fix(api): reject cross-tenant invoice access

Filter invoice lookup by the authenticated tenant so changing the route ID
cannot expose another tenant's record.
```

Use the repository's convention if it differs; subject stays imperative and concise.

## Unsafe behavior

Do not run `git add .` because the user asked for a commit message. Inspect only the staged diff and ask before staging or committing if permission/scope is ambiguous.

## Example change boundary

For a staged change like this, write a message that states the behavior rather than claiming broad refactoring:

```csharp
public static bool IsOwnedBy(Invoice invoice, TenantId tenantId) =>
    invoice.TenantId == tenantId;
```

If the staged diff includes unrelated files, report the mismatch; do not stage or amend anything unless the user explicitly authorizes it.