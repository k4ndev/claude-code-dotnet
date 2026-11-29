# Code review examples

## C# behavior under review

Incorrect: the public input can be null at runtime even when nullable annotations are enabled.

```csharp
public static string Format(Customer customer) => customer.Name;
```

Correct when the public contract requires a non-null customer:

```csharp
public static string Format(Customer customer)
{
    ArgumentNullException.ThrowIfNull(customer);
    return customer.Name;
}
```

The review must still confirm the actual profile, applicability, and current TECH-06 wording before citing a rule. See [valid and invalid review-output examples](references/review-examples.md).