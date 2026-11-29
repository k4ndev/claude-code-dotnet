# Review examples

## Valid finding: concrete, applicable, and actionable

Assume the changed method is a public method in a detected `Library` profile and the supplied rulebook confirms the cited rule applies. A caller can pass `null`; review the actual rule text before deciding whether this is a violation.

````markdown
### 1. [🔵 Low] Validate the public argument before dereferencing it
**Location:** `src/Library/InvoiceFormatter.cs:18` (`InvoiceFormatter.Format`)
**Guideline:** TECH-06 — validate public inputs when nullable annotations are enabled
**Problem:** `customer.Name` is dereferenced without validating the public `customer` argument.
**Why it matters:** A caller passing `null` receives an unhelpful failure at the dereference.
**Fix:**
```csharp
ArgumentNullException.ThrowIfNull(customer);
return customer.Name;
```
````

The example's severity should be Low because TECH-06 is a SHOULD rule with Low default; if current rulebook wording or profile differs, do not copy this sample mechanically.

Before emitting this finding, confirm the exact rule ID, wording, profile, and current applicability from `guidline.en.md`. If the rulebook does not support it, use the general-concern label or drop the finding.

## Invalid finding: unsupported profile and duplicate analyzer noise

````markdown
### 1. [🔴 Critical] Rename this local variable
**Location:** `src/Api/Generated/ApiClient.g.cs:22`
**Guideline:** NAM-99 — variable names should be prettier
````

Do not emit this. The ID is invented; naming preference is not a demonstrated defect; generated code is excluded from style review; and an analyzer-detected naming diagnostic must not be duplicated.