# .NET Code Review Guideline — Rulebook

> **Version 2.2** · Language: English (translation of the Azerbaijani original `guidline.md`) · Source: `Developer GuideLine.NET.docx` (v1.0) and DotnetTemplate.
> This document describes only the **code rules** and their **scope of application (profile)**. The review process, severity logic, output format and verdict are defined in `SKILLS.md` and are not repeated here.
> Earlier texts are kept in `archive/guidline.v1.md` and `archive/guidline.v2.1.md`.

---

## 0. How to read this document

**Rule format**

```text
- **ID** · LEVEL · Default severity [⁺ | †] · `Analyzer` — rule text.
  Profile: base profile(s) / flag(s) the rule applies to — only when it differs from the family matrix (level/severity overrides are also written here).
  Exception: documented exception (if any).   Example: short correct / incorrect example (if any).
```

| Element | Meaning |
|---|---|
| **ID** `FAMILY-NN` | The only way to reference a rule (`ASY-02`). Numbers are stable; the number of a deleted rule is never reused. |
| **MUST** | Mandatory. Violation → finding with the default severity. |
| **SHOULD** | Recommendation. Violation → Low. The stated default severity is a **ceiling**: if `Medium` is written, it may be raised to Medium when the real impact is shown in the diff; if `Low` is written, it stays Low. |
| **MAY** | Permitted. Never a finding. |
| **Default severity** | `Critical` · `High` · `Medium` · `Low`. It is the starting point; it may shift by one step depending on context (for SHOULD, the ceiling above applies). |
| **Analyzer** | Code of StyleCop (`SA…`), .NET analyzers (`CA…`, `IDE…`, `SYSLIB…`, `CS…`), ASP.NET Core (`ASP…`, `API…`), NuGet (`NU…`) and package analyzers (`RS…`, `CP…`, `IL…`, `EF…`, `VSTHRD…`, `AsyncFixer…`); those requiring an additional package are listed in §A.5. A violation covered by an analyzer is raised in review only when it was not caught / was suppressed without justification. |
| **Profile** | The rule's scope of application (below). A rule produces a finding only if it matches the project's profile; otherwise it is simply skipped — no "not applicable" note is written. A rule without a `Profile:` line follows its family's matrix row. |
| **⁺** | Rule added in v2.x and not yet approved by the team. Applied like a regular rule; in the finding, "(v2 addition)" is noted next to the ID so that acceptance can be tracked. After team approval the marker is removed and this is recorded in §A.6. |
| **†** | Deprecated rule: never a finding; its text references the replacement rule, it is kept for one minor version and then the text is removed (the number stays vacant). |
| **Informational** | Appendix A. Never a finding. |

**Families**

| Family | Area | Family | Area |
|---|---|---|---|
| `TECH` | Platform, tooling and dependencies | `DB` | Database, EF Core and Dapper/ADO.NET |
| `NAM` | Naming | `API` | HTTP API design and versioning |
| `STY` | Style and layout | `TEST` | Tests |
| `DOC` | Comments and documentation | `TPL` | DotnetTemplate conformance |
| `ARCH` | Architecture and SOLID | `OPS` | Hosting, configuration and operational readiness |
| `ASY` | Asynchronous programming | `LIB` | Library and NuGet package |
| `ERR` | Error handling | `MSG` | Messaging and background processing |
| `LOG` | Logging | `UI` | User interface (Blazor, WPF, WinForms, MAUI) |
| `SEC` | Security and sensitive data | `LEG` | Legacy .NET Framework 4.x |
| `PERF` | Performance | `RPC` | gRPC |

**Profiles**

Before each review, the project's **base profile** (exactly one) and **flags** (zero or more) are determined (`SKILLS.md` §5, step 0). If the user has explicitly stated the profile, it takes precedence.

| Base profile | Detection signal (`.csproj`, `Program.cs`, packages) |
|---|---|
| `WebApi` | `Sdk="Microsoft.NET.Sdk.Web"` + controllers (`AddControllers()`, `[ApiController]`) |
| `MinimalApi` | `Sdk="Microsoft.NET.Sdk.Web"`, no controllers, `MapGet`/`MapPost`/`MapGroup` |
| `Worker` | `Sdk="Microsoft.NET.Sdk.Worker"` or Generic Host + `AddHostedService`, no web host |
| `Library` | No `OutputType`/`Library`, not a Web/Worker SDK; `IsPackable=true` → NuGet package |
| `Console` | `OutputType=Exe`, `Microsoft.NET.Sdk`, no web/worker host |
| `UI` | `UseWPF` / `UseWindowsForms` / `UseMaui`, Blazor (`Microsoft.AspNetCore.Components.*`, `.razor` components) |
| `Legacy` | `TargetFrameworkVersion v4.x` / `net4xx`, `packages.config`, non-SDK csproj, `System.Web` |

| Flag | Detection signal | Rules it activates |
|---|---|---|
| `DotnetTemplate` | `RequestResult<T>`, `IUnitOfWork`, `GlobalExceptionMiddleware`, `BaseEntity`, §A.1 folder structure | `TPL` family |
| `EFCore` | `Microsoft.EntityFrameworkCore.*` | DB-02, DB-04, DB-13; the EF part of LOG-06 and TEST-11 |
| `Oracle` | `Oracle.EntityFrameworkCore`, `Oracle.ManagedDataAccess(.Core)` | DB-09 |
| `Messaging` | `MassTransit`, `RabbitMQ.Client`, `Confluent.Kafka`, `Azure.Messaging.ServiceBus`, `NServiceBus`, `Rebus`, `Wolverine` | `MSG` family |
| `gRPC` | `Grpc.AspNetCore`, `Grpc.Net.Client`, `.proto` files | `RPC` family |
| `Container` | `Dockerfile`, `PublishContainer`/`ContainerImageName` | OPS-06, the container part of OPS-04 |

**Applicability matrix (family level)**

| Family | WebApi | MinimalApi | Worker | Library | Console | UI | Legacy |
|---|---|---|---|---|---|---|---|
| TECH NAM STY DOC ARCH ASY ERR LOG SEC PERF TEST | ● | ● | ● | ● | ● | ● | ◐ ¹ |
| DB | ● ² | ● ² | ● ² | ● ² | ● ² | ● ² | ◐ ¹ ² |
| API | ● | ● ³ | — | — | — | — | ◐ ⁴ |
| TPL | ● ⁵ | ● ⁵ | — | — | — | — | — |
| OPS | ● | ● | ◐ ⁶ | — | ◐ ⁷ | ◐ ⁸ | — |
| LIB | — | — | — | ● | — | — | — |
| MSG | ● ⁹ | ● ⁹ | ● ⁹ | — | ● ⁹ | — | ● ⁹ |
| UI | — | — | — | — | — | ● | — |
| LEG | — | — | — | — | — | — | ● |
| RPC | ● ¹⁰ | ● ¹⁰ | — | — | — | — | — |

`●` full · `◐` only the noted part · `—` not applicable.
¹ Legacy: changed code only; TECH-01, TECH-07, TECH-09 are not required; profile overrides in ASY-03, ASY-06 and §19. ² Only projects that access a DB; EF-specific rules via the `EFCore` flag, DB-14 for non-EF access. ³ MinimalApi: the TypedResults form of API-02/API-05/API-06; API-11…API-13 only in this profile. ⁴ Legacy MVC 5 / Web API 2: API-01, API-03, API-06…API-09 at the principle level. ⁵ Only with the `DotnetTemplate` flag. ⁶ Worker: OPS-02, OPS-03, OPS-05 (+ OPS-01 if it exposes an HTTP health endpoint; OPS-06 with `Container`). ⁷ Console: OPS-02, OPS-03 if Generic Host is used; OPS-06 with `Container`. ⁸ UI: Blazor Server/Interactive Server is also an HTTP host — OPS, ERR-03, SEC-08, SEC-10…SEC-13 apply in full; no OPS for desktop/WASM. ⁹ Only with the `Messaging` flag. ¹⁰ Only with the `gRPC` flag.

HTTP host rules: SEC-08, SEC-10…SEC-13, SEC-16, SEC-18, ERR-03, TEST-11 apply only in HTTP host profiles (`WebApi`, `MinimalApi`, Blazor Server) — each of them has a `Profile:` line. API-08, unlike the rest of the API family, applies in all profiles.

**Scope of application**

- For new projects and major releases, all rules matching the profile are mandatory. In existing codebases they apply only to changed code; no retroactive requirement is placed on untouched code.
- Exception: in a minor release, if style changes would seriously affect the schedule, the existing style may be kept (for the `STY`, `NAM`, `DOC` families).
- Generated code, EF Core migration files and third-party code are out of review scope, except for `SEC` and data-loss rules.
- Formatting (whitespace, line endings, `using` order) is handled by `.editorconfig` and `dotnet format`; it is not a review finding.
- In projects not based on DotnetTemplate, rules that reference template types (`RequestResult<T>`, `IUnitOfWork`, `GlobalExceptionMiddleware`, AutoMapper) are satisfied by an **equivalent mechanism** (stated in each rule); no `TPL` finding is created.

---

## 1. TECH — Platform, tooling and dependencies

- **TECH-01** · SHOULD · Low — The language is C#; the target platform is the same as DotnetTemplate (currently .NET 10 / C# 13), and the minimum is the supported LTS (.NET 8). The SDK version is pinned with `global.json`, `TargetFramework`/`LangVersion` with `Directory.Build.props` (preview/EOL prohibition — TECH-09).
- **TECH-02** · MUST · Medium — Roslyn-based `StyleCop.Analyzers` and `Microsoft.CodeAnalysis.NetAnalyzers` must be enabled in the project; the obsolete `StyleCop Classic` is not used. Security analyzers (`CA2100`, `CA3xxx`, `CA5xxx`) are disabled by default in the SDK — they are explicitly enabled in `.editorconfig` with `dotnet_analyzer_diagnostic.category-Security.severity = warning` or with `<AnalysisModeSecurity>All</AnalysisModeSecurity>`; otherwise the analyzer codes in the `SEC` rules do not work.
- **TECH-03** · SHOULD · Low — In a multi-project solution, analyzers and common build parameters (`TargetFramework`, `Nullable`, `AnalysisLevel`, `TreatWarningsAsErrors`) are centralized in `Directory.Build.props`; `stylecop.json` is included as `AdditionalFiles`, and rules are managed via `.editorconfig` (or `.ruleset`).
- **TECH-04** · MUST · Medium — Suppressing an analyzer rule (`#pragma warning disable`, `[SuppressMessage]`, `none` in `.editorconfig`) is allowed only with a written justification (`Justification`).
  Example: `[SuppressMessage("StyleCop.CSharp.MaintainabilityRules", "SA1403", Justification = "Generated partial pair")]`
- **TECH-05** · MUST · Medium — The build is verified with analyzer warnings in CI/CD (`dotnet build`); `TreatWarningsAsErrors` is applied for the agreed rules.
- **TECH-06** · SHOULD · Low · `CS8600`–`CS8625` — Nullable reference types must be enabled (`<Nullable>enable</Nullable>`); nullable warnings are not suppressed with `#pragma`, the `!` (null-forgiving) operator is used only when justified (with a comment); input parameters of public methods are checked with `ArgumentNullException.ThrowIfNull`.
- **TECH-07** · MUST · Medium ⁺ · `NU1901`–`NU1904` — Package dependencies are managed: in a multi-project solution, versions are centralized with `Directory.Packages.props` (Central Package Management); floating versions (`1.*`) are not used; a NuGetAudit warning about a package with a known vulnerability breaks the build or the package is updated immediately; `deprecated` packages are replaced with a supported alternative (`dotnet list package --vulnerable --outdated` in CI).
  Exception: If it is documented that the vulnerability does not affect the project and this is recorded with `NuGetAuditSuppress`.
- **TECH-08** · MUST · High ⁺ — License compliance: the list of permitted licenses (MIT, Apache-2.0, BSD, MS-PL, etc.) is agreed with the team; a copyleft/reciprocal (GPL, AGPL, RPL) or commercially licensed package — **including a new version of an existing package that changes its license** — is added only when a license is purchased or with legal approval; a license scan (`nuget-license`, `dotnet-project-licenses`) is run in CI. Known transitions (2025–2026): AutoMapper ≥ 15 and MediatR ≥ 13 (Lucky Penny Software — RPL-1.5 or commercial; free Community tier with a revenue threshold), FluentAssertions ≥ 8 (Xceed — free for non-commercial use only), MassTransit ≥ 9 (commercial). Last free versions: AutoMapper 14.0.0, MediatR 12.5.0, FluentAssertions 7.x, MassTransit 8.x — the version upper bound is pinned or an alternative is chosen (Mapperly / manual mapping; Shouldly / xUnit asserts; Rebus / Wolverine). Polly remains BSD-3 (maintenance-fee model from 2026-11 — to be monitored).
  Example: `<PackageVersion Include="AutoMapper" Version="[14.0.0,15.0)" />` ✅ · unlicensed `AutoMapper 16` ❌
- **TECH-09** · MUST · Medium ⁺ — Production code is not built with a `preview`/RC SDK, TFM or `<LangVersion>preview</LangVersion>`; end-of-life (EOL) TFMs (`net6.0`, `net7.0`) are not targeted; `rollForward` (`latestPatch`/`latestFeature`) is set explicitly in `global.json` so that all build machines stay on the same SDK line.

---

## 2. NAM — Naming

- **NAM-01** · MUST · Low · `SA1300` — Namespace, class, struct, record, enum (and enum member), delegate, event, method, property, as well as `public`/`internal`/`const` field names are written in PascalCase.
  Example: `UserStatus.Active`, `MaxUsers` ✅ · `userStatus.active` ❌
- **NAM-02** · MUST · Low · `SA1306` `SA1312` `SA1313` — Parameters, local variables and `private`/`protected` fields are written in camelCase.
- **NAM-03** · MUST · Low · `SA1308` `SA1309` `SA1310` `CA1707` — Underscores (`_`) and prefixes such as `m_`/`s_` are not used in identifiers; when a field collides with a member/parameter, it is accessed with `this.`.
  Note: This is a deliberate departure from the .NET runtime's `_camelCase` convention and is fixed in the project's `stylecop.json`. If the project has explicitly chosen `_camelCase` in `.editorconfig` (`dotnet_naming_rule`) and `SA1309` is disabled, the project convention takes precedence — `_field` is not a finding (see `SKILLS.md` §2, item 3); this choice must be documented as a team decision.
  Example: `this.patientCount` ✅ · `_patientCount`, `m_patientCount` ❌
- **NAM-04** · MUST · Low · `SA1302` — Interface names start with the `I` prefix; class and struct names are not given prefixes such as `C`, `S`.
  Example: `ICustomerService` ✅ · `CUser` ❌
- **NAM-05** · MUST · Medium — A name must clearly express the element's purpose and context: full words, no non-standard abbreviations. Acronyms are written in PascalCase (`HttpClient`, `XmlParser`).
  Exception: Widely accepted industry acronyms (`Http`, `Xml`, `Json`, `Id`, `Db`); project-specific abbreviations must be documented and agreed with the team.
  Example: `CalculateTotalPrice(int quantity)` ✅ · `CalcTotPrice(int q)` ❌
- **NAM-06** · MUST · Low — Type names are nouns/noun phrases, method names are verbs/verb phrases. Boolean properties are in positive affirmative form (`CanSeek`, `IsActive`; `CantSeek` ❌). Event names are verbs: `-ing` before the event, `-ed` after it (`WindowClosing` / `WindowClosed`).
- **NAM-07** · MUST · Low · `CA1710` `CA1720` — Collection types are named with a suffix indicating their content (`…Collection`, `…List`); language type names (`int`, `string`, `obj`) are not used in identifiers.
- **NAM-08** · MUST · Low — A namespace has the structure `<Company>.<Product>.<Functionality>[.<Component>]`, consisting of dot-separated PascalCase components. A type inside a namespace is not given the same name as the namespace.
  Example: `VeteransAffairs.DataAccess` ✅ · `VeteransAffairs.Services.Services` ❌
- **NAM-09** · MUST · Low — The assembly/DLL name matches the root namespace; underscores and hyphens are not used.
  Example: `VeteransAffairs.DataAccess.Database.dll` ✅ · `MyApp_DAL.dll` ❌
- **NAM-10** · MUST · Low — A NuGet package name has the structure `Company.Project.Module`, is PascalCase and must concretely describe the function; the version number is not included in the name.
  Example: `Cbar.Logging.Serilog` ✅ · `Cbar.Utils`, `Cbar.Logging.V2` ❌
- **NAM-11** · SHOULD · Low — A NuGet package name should not be longer than 3–4 segments, and generic plural forms (`Helpers`, `Utils`) should be avoided.
  Exception: Names that denote a concrete function, such as `StringExtensions`.

---

## 3. STY — Style and layout

- **STY-01** · MUST · Low · `SA1402` `SA1649` — One type per file; the file name is the same as the type name.
  Exception: Nested types and small helper types kept in the same file for a specific design reason.
- **STY-02** · MUST · Low · `SA1403` — Only one namespace per file; the namespace matches the project's folder structure.
- **STY-03** · MUST · Low · `SA1502` — Type and member bodies (`{ … }`) are not written on a single line.
  Exception: Auto-properties (`{ get; set; }`) and expression-bodied members (`=>`).
- **STY-04** · MUST · Low · `SA1500` `SA1503` — `if`, `else`, `for`, `foreach`, `while`, `using` bodies are enclosed in braces even when they are a single line.
- **STY-05** · MUST · Low · `SA1407` `SA1408` — In arithmetic and logical expressions, operator precedence is made explicit with parentheses.
  Example: `a + (b * c)` ✅ · `a + b * c` ❌
- **STY-06** · MUST · Low · `SA1101` — The `this.` prefix is used when accessing instance members.
  Exception: The project-convention exception from NAM-03 (`_camelCase` + `SA1101` disabled) applies here as well.
- **STY-07** · MUST · Low · `SA1518` — Every file ends with a single newline character.
- **STY-08** · MUST · Medium · `SA1401` `CA1051` — Fields are kept `private` (`protected` when necessary); exposed state is presented through properties.
  Exception: `public const` and `public static readonly` constants.
- **STY-09** · MUST · Medium ⁺ · `CA1305` `CA1307` `CA1309` `CA1310` — Culture-sensitive operations (`ToString`, `Parse`, `Compare`, `StartsWith`, `ToUpper`) are called with an explicit `CultureInfo`/`StringComparison`: `InvariantCulture`/`Ordinal` for machine/protocol data, the current culture for text shown to the user.
  Example: `decimal.Parse(s, CultureInfo.InvariantCulture)` ✅ · `decimal.Parse(s)` ❌
- **STY-10** · SHOULD · Low ⁺ — Literal values whose meaning is not obvious (magic numbers/strings) are replaced with a named `const`, `enum` or an Options parameter.
  Exception: Self-explanatory values such as `0`, `1`, `-1`, the empty string.
  Example: `if (retryCount > MaxRetries)` ✅ · `if (retryCount > 3)` ❌

---

## 4. DOC — Comments and documentation

- **DOC-01** · MUST · Low · `SA1600` `SA1611` `SA1615` `CS1591` — XML documentation is written for public (and, if enabled in the configuration, protected) types and members: `<summary>`, `<param>` for each parameter, `<returns>`, `<exception>` for exceptions that may be thrown.
  Exception: Test code, generated code; for interface implementations and `override`s, `<inheritdoc/>` is sufficient.
- **DOC-02** · MUST · Medium — When code changes, XML documentation and comments are updated too; outdated documentation (contradicting the code) is a finding.
- **DOC-03** · MUST · Low — A comment does not repeat *what* the code does; it explains *why* it is written this way and any non-obvious logic. No explanatory comment is required for self-explanatory code and simple CRUD members (DOC-01 still applies).
- **DOC-04** · SHOULD · Low — Comments are short, professional and neutral in tone; personal/informal expressions and author signatures are not written (see SEC-04).
- **DOC-05** · MUST · Medium — `TODO`, `HACK`, `UNDONE` markers are written with context (task number, reason) and do not reach the release branch; this is enforced by a CI check.
  Exception: Allowed in development branches.
  Example: `// TODO(PROJ-123): remove after v2 migration` ✅ · `// TODO fix later` ❌
- **DOC-06** · MUST · Critical — Sensitive data (passwords, server names, IPs, PII) is not written in comments or documents. See SEC-01…SEC-03.

---

## 5. ARCH — Architecture and SOLID

- **ARCH-01** · MUST · Medium — *SRP*: A class must have only one reason to change; different responsibilities (e.g. business logic + e-mail sending) are split into separate classes.
- **ARCH-02** · MUST · Medium — *OCP*: New behavior is added without modifying the existing class (via strategy, polymorphism, extension points); growing `switch`/`if` chains over types are a finding.
- **ARCH-03** · MUST · Medium — *LSP*: A derived type does not break the base type's contract (an override throwing `NotSupportedException`, a strengthened precondition, a weakened postcondition ❌).
- **ARCH-04** · MUST · Medium — *ISP*: Interfaces are small and purpose-focused; an implementation does not carry members it does not use.
- **ARCH-05** · MUST · Medium — *DIP*: Modules depend on abstractions, not on concrete implementations; dependencies are passed via constructor DI, infrastructure objects are not created with `new` inside a service; manual resolution with `IServiceProvider.GetService` (service locator) in business code ❌.
- **ARCH-06** · MUST · High — Layer/module dependencies conform to the architecture declared by the project and point inward only. Clean/Onion (DotnetTemplate): `Api → Application → Core`, `Infrastructure → Core`; `Core` depends on no layer. Vertical Slice / modular monolith: between modules only via public contracts (`*.Contracts`), types inside a slice are `internal`. In any case, infrastructure types such as EF Core, HTTP, broker SDKs do not appear in domain/application contracts (in a library — LIB-03).
- **ARCH-07** · MUST · High ⁺ · `ASP0000` — DI lifetimes are chosen correctly: a `Scoped` or `Transient` service is not injected into a `Singleton` (captive dependency); `DbContext` is `Scoped`; in a `Singleton`, `IOptions<T>` (or `IOptionsMonitor<T>` if reload is needed) is used instead of `IOptionsSnapshot<T>`; `BuildServiceProvider()` is not called at startup (second container → duplicate singletons).
- **ARCH-08** · MUST · Medium · `CA1000` — Static members are not declared on generic types.
- **ARCH-09** · MUST · Low · `CA1012` — Abstract types have no `public` constructor (`protected` is used).
- **ARCH-10** · MUST · Medium · `CA2000` `CA1816` `CA1001` `CA2213` — `IDisposable`/`IAsyncDisposable` resources are released with `using` / `await using`; a type holding a disposable field implements `IDisposable` itself and releases the field in `Dispose`; the dispose pattern is applied correctly.
- **ARCH-11** · MUST · High ⁺ — Mutable static state (`static` fields/collections, a `static` cache instead of a `Singleton`) is prohibited; shared state is kept thread-safe in a `Singleton` service (immutable, `ConcurrentDictionary`, `lock`); request-specific data (user, tenant, `DbContext`) is not stored in a `Singleton`.
  Exception: `static readonly` immutable constants and `Lazy<T>`.

---

## 6. ASY — Asynchronous programming

- **ASY-01** · MUST · Low — Names of methods returning `Task`/`ValueTask` end with the `Async` suffix.
  Example: `GetAccountBalanceAsync` ✅
- **ASY-02** · MUST · High · `VSTHRD100` `AsyncFixer03` — `async void` is not used; an asynchronous method returns `Task` or `ValueTask`. An async lambda passed to an `Action` parameter is also `async void` (`list.ForEach(async x => …)` ❌) — an overload accepting `Func<Task>` is used.
  Exception: Event handlers.
- **ASY-03** · MUST · High · `VSTHRD002` `AsyncFixer02` — Sync-over-async is prohibited: `await` is used instead of `.Result`, `.Wait()`, `.GetAwaiter().GetResult()`.
  Profile: `Legacy`, `UI` → **Critical** (deadlock because a `SynchronizationContext` is present).
- **ASY-04** · MUST · Medium · `CA1849` `VSTHRD103` — I/O operations (DB, file, HTTP) are executed with asynchronous APIs along the whole chain (`ToListAsync`, `SaveChangesAsync`, `ReadAsync`); there is no blocking I/O on the request path.
- **ASY-05** · MUST · Medium · `CA2016` `CA1068` — Cancellable operations accept a `CancellationToken` (as the last parameter) and pass it to all downstream calls. The token source depends on the profile: controller/endpoint action parameter, `BackgroundService.ExecuteAsync(stoppingToken)`, gRPC `ServerCallContext.CancellationToken`, the parameter of the public async API in a library.
  Exception: Side effects *after* commit (e-mail, event publishing, audit) are not cancelled with the request token — to avoid leaving a half-finished state, `CancellationToken.None`/the host lifetime token is used, and this is noted with a comment.
  Example: `GetDataAsync(id, cancellationToken)` ✅ · `GetDataAsync(id)` (token swallowed) ❌
- **ASY-06** · SHOULD · Low · `CA2007` `VSTHRD111` — In library code, `ConfigureAwait(false)` is used for `await`.
  Profile: `Library` → MUST · Low; `Legacy` (ASP.NET 4.x, WPF/WinForms) → MUST · Medium (deadlock risk); `UI` → the reverse: `ConfigureAwait(false)` in code that must return to the UI thread ❌ (UI-01); `WebApi`/`MinimalApi`/`Worker`/`Console` → not required and not a finding, since there is no `SynchronizationContext`.
- **ASY-07** · SHOULD · Low — Independent asynchronous operations are executed in parallel with `Task.WhenAll`; if order matters, they are `await`ed sequentially. Parallel operations on the same `DbContext` are prohibited (see DB-04).
- **ASY-08** · SHOULD · Low · `AsyncFixer01` — If a method only passes through the result of another asynchronous call, the `Task` is returned directly (`async`/`await` elision).
  Exception: Inside `using`, `try/catch`, or when there is additional processing on the result, `await` is mandatory.
- **ASY-09** · SHOULD · Low · `CA2012` — `ValueTask` is used only on measured hot paths that frequently complete synchronously; a `ValueTask` is not `await`ed twice, and its `.Result` is read only after checking `IsCompletedSuccessfully`.
- **ASY-10** · SHOULD · Low — Large data streams are returned with `IAsyncEnumerable<T>` without buffering everything in memory.
  Exception: When the whole result is needed at once, a list may be returned.
- **ASY-11** · MUST · Medium ⁺ · `VSTHRD110` `AsyncFixer04` — Fire-and-forget is prohibited: a started `Task` is either `await`ed or its failure is observed; background work is executed via `IHostedService`/a queue (the MSG family for message processing).
- **ASY-12** · MUST · Medium ⁺ — Blocking primitives are not used in asynchronous code: `Thread.Sleep` → `Task.Delay(…, cancellationToken)`; `SemaphoreSlim.WaitAsync` + `try/finally Release` instead of `lock`/`Monitor`; time limits are set with `CancellationTokenSource.CancelAfter`/`CreateLinkedTokenSource`, and the `CancellationTokenSource` is released with `using`.

---

## 7. ERR — Error handling

- **ERR-01** · MUST · Medium · `CA1031` — Specific exception types are caught (`ArgumentException`, `InvalidOperationException`, `DbException`…).
  Exception: `catch (Exception)` only at the boundary — `GlobalExceptionMiddleware`/`IExceptionHandler`, a hosted service iteration, a message consumer — together with logging.
- **ERR-02** · MUST · High · `CA2200` — Empty `catch` blocks and silently swallowing errors are prohibited. Rethrowing is done with `throw;` (the stack trace is preserved), wrapping with `new XException("…", ex)`; `throw ex;` ❌.
- **ERR-03** · MUST · High · `CA3004` — Responses returned to the user contain no internal details (stack trace, SQL, server name, connection string); the error response is returned centrally with a **single contract**: in DotnetTemplate `GlobalExceptionMiddleware` + `RequestResult<T>` (TPL-06, TPL-07); in other projects `IExceptionHandler`/`UseExceptionHandler` + `AddProblemDetails()` (RFC 9457 `ProblemDetails`). In both cases a `traceId`/correlation id is included in the response (LOG-07).
  Profile: `WebApi`, `MinimalApi`, Blazor Server; for gRPC, RPC-02.
- **ERR-04** · SHOULD · Low — Exceptions are not used for control flow; `TryParse`, `TryGetValue` and validators are used for input checks.
- **ERR-05** · MUST · Medium ⁺ — An error is handled once along the chain: catch–log–rethrow in every layer (double logging) is prohibited; logging happens at the boundary.
- **ERR-06** · MUST · Medium ⁺ — `OperationCanceledException` is treated as request cancellation: it is not logged at `Error` level and is not turned into a 500 response.
- **ERR-07** · MUST · Medium ⁺ · `CA2201` `CA1032` — For domain errors, custom exceptions deriving from a common base (`NotFoundException`, `ConflictException`, `ValidationException`…) are used — `Exception`/`SystemException`/`ApplicationException` are not thrown directly — and are mapped to status codes at the boundary (`GlobalExceptionMiddleware`/`IExceptionHandler`) (API-06; in HTTP host profiles); the exception message carries no PII. Where possible, an expected business outcome (not found, validation error) is returned as a failure of the result type (`RequestResult<T>` / Result pattern); exceptions are for exceptional cases (ERR-04).

---

## 8. LOG — Logging

- **LOG-01** · MUST · Medium · `CA2254` `CA1727` `CA2253` `CA2017` — Logging is done with `ILogger<T>` and a structured message template (PascalCase named placeholders, matching argument count); string interpolation/concatenation is not used in log messages.
  Example: `logger.LogInformation("Patient {PatientId} updated", id)` ✅ · `logger.LogInformation($"Patient {id} updated")` ❌
- **LOG-02** · MUST · Critical — Passwords, tokens, keys, connection strings and PII are not written to logs; when necessary they are masked (`****`) and a filter is applied in the logging system.
- **LOG-03** · MUST · Medium — The log level matches the event: `Trace`/`Debug` diagnostics · `Information` normal business event · `Warning` potential problem, processing can continue · `Error` the operation failed · `Critical` system-level failure.
- **LOG-04** · MUST · Medium — When logging an exception, the exception object is passed as the first argument and non-sensitive context (operation, entity/correlation id) is added.
  Example: `logger.LogError(ex, "Failed to update patient {PatientId}", id)` ✅ · `logger.LogError(ex.Message)` ❌
- **LOG-05** · SHOULD · Low — `Debug`/`Trace` levels are turned off in the production configuration.
- **LOG-06** · MUST · High ⁺ — `EnableSensitiveDataLogging()`, `EnableDetailedErrors()` (EF Core and gRPC) and HTTP request/response body logging are enabled only in the Development environment; in HTTP logging the `Authorization`, `Cookie`, `Set-Cookie` headers are redacted.
  Profile: the EF part via the `EFCore` flag, the gRPC part via the `gRPC` flag, the HTTP logging part in HTTP host profiles.
- **LOG-07** · SHOULD · Low ⁺ · `CA1848` `CA1873` — A correlation/trace id is included in the log scope for every request/message (`BeginScope`, `Activity.Current`); the `[LoggerMessage]` source generator is used on hot paths; expensive expressions in `Debug` logs are not evaluated without an `IsEnabled` check.

---

## 9. SEC — Security and sensitive data

- **SEC-01** · MUST · Critical — Secrets (passwords, connection strings, API keys, tokens, encryption keys) are not stored in code, committed configuration, comments, documents or tests; `user-secrets`, environment variables or a vault (Azure Key Vault, HashiCorp Vault) are used.
- **SEC-02** · MUST · Critical — PII (patient/user ID, tax ID (VÖEN/TIN), full name, contact details, financial data) does not appear in code, comments, documents, test data or logs; fake data is used in tests.
- **SEC-03** · MUST · High — Internal infrastructure details (IP address, port, hostname, server URL) are not hard-coded and not mentioned in comments; they are read from configuration.
  Example: `options.Value.ServerAddress` ✅ · `"http://10.0.0.15:8080"` ❌
- **SEC-04** · MUST · Medium — Names, e-mails, signatures and contact details of team members are not shared in comments and documents.
- **SEC-05** · MUST · Critical · `CA3001` `CA2100` `EF1002` — SQL is always parameterized (bind variables); SQL is not built via string concatenation. In EF Core, `FromSqlRaw`/`ExecuteSqlRaw` only with parameters, otherwise `FromSqlInterpolated`/`ExecuteSqlInterpolated`; in Dapper, a parameter object (DB-14).
  Example: `WHERE PATIENT_ID = :patientId` ✅ · `"WHERE PATIENT_ID = " + id` ❌
- **SEC-06** · MUST · Critical · `SYSLIB0011` — Insecure deserialization such as `BinaryFormatter` and `TypeNameHandling.All` is not used; `System.Text.Json` is preferred.
- **SEC-07** · MUST · High — Sensitive data is encrypted when stored and anonymized where possible; transmission is over HTTPS only.
- **SEC-08** · MUST · Critical ⁺ — Endpoints require authentication by default — secure-by-default: `AddAuthorizationBuilder().SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build())` or `MapGroup(...).RequireAuthorization()`; writing `[Authorize]` on each controller separately does not replace the fallback. `[AllowAnonymous]` is given with explicit justification; access to a resource is checked against the user's permissions (resource-based authorization, `IAuthorizationService`) — knowing the `Id` alone is not sufficient (IDOR). SignalR hubs and gRPC services are subject to the same rule.
  Profile: `WebApi`, `MinimalApi`, Blazor Server, `gRPC`.
- **SEC-09** · SHOULD · Low — Secret scanning (`git-secrets`, `gitleaks`) and scanning for internal IPs and log expressions (`password|secret|token|ssn`) are performed in CI/CD.
- **SEC-10** · MUST · High ⁺ — Over-posting is prohibited: a controller/endpoint accepts only an operation-specific input DTO (an entity as `[FromBody]` ❌); the input DTO contains no server-assigned fields (`Id`, `CreatedAt`, `IsDeleted`, `Role`, `OwnerId`); server-side validation runs regardless of client-side validation (TPL-04, TPL-05, API-13).
  Profile: `WebApi`, `MinimalApi`, Blazor Server (including `EditForm` models).
  Example: `CreateUserRequest { Name, Email }` ✅ · `Update([FromBody] User entity)` ❌
- **SEC-11** · MUST · High ⁺ — CORS is configured with a named policy, with origins read from configuration; `AllowAnyOrigin()` is not used in production or together with `AllowCredentials()`; `UseCors` is called after `UseRouting` and before `UseAuthorization` (OPS-07).
  Profile: `WebApi`, `MinimalApi`, Blazor Server — only APIs with browser clients; no CORS policy is added to an API called only server-to-server (an unnecessarily permissive policy is itself a finding).
- **SEC-12** · MUST · Medium ⁺ — `UseHttpsRedirection()` and `UseHsts()` are active in production; the `Server`/`X-Powered-By` headers are removed (`AddServerHeader = false`); the `X-Content-Type-Options: nosniff`, `X-Frame-Options`/CSP, `Referrer-Policy` headers are added via middleware; `DeveloperExceptionPage` and Swagger UI are exposed only in Development (or behind authentication).
  Profile: `WebApi`, `MinimalApi`, Blazor Server.
  Exception: If TLS is terminated at the gateway/ingress, `UseHttpsRedirection`/`UseHsts` are not required in the application — in that case `UseForwardedHeaders` (`X-Forwarded-Proto`) is configured correctly and the decision is documented.
- **SEC-13** · MUST · Medium ⁺ — Endpoints exposed to brute force (login, token refresh, OTP, password reset, registration) are protected with rate limiting (`AddRateLimiter` + `[EnableRateLimiting]`/`RequireRateLimiting` or at the API gateway level); limits are read from configuration. For other endpoints, SEC-16.
  Profile: `WebApi`, `MinimalApi`, Blazor Server.
- **SEC-14** · MUST · High ⁺ · `CA3003` `CA3006` — User input is not placed directly into a file path, URL or process argument: file paths via `Path.GetFullPath` + root folder check (path traversal), external URLs via an allow-list (SSRF), `Process.Start` arguments via an allow-list. Uploaded files are accepted with a size limit and an extension/content-type allow-list, and stored outside the webroot under a server-generated name.
- **SEC-15** · MUST · High ⁺ · `CA5350` `CA5351` `CA5394` `CA5404` — Cryptography: passwords are stored with an irreversible, slow hash (`PasswordHasher<T>`, PBKDF2/Argon2); `MD5`/`SHA1` and `System.Random` are not used for security purposes (`SHA256`+, `RandomNumberGenerator`); in JWT, `ValidateIssuer`/`ValidateAudience`/`ValidateLifetime`/`ValidateIssuerSigningKey` are not disabled, the signing key is ≥ 256 bits; no home-grown cryptographic algorithms.
- **SEC-16** · SHOULD · Low ⁺ — A general (global/per-client) rate limit policy is applied to public endpoints (`GlobalLimiter` or a named policy); the `429` response returns a `Retry-After` header.
  Profile: `WebApi`, `MinimalApi`, Blazor Server.
  Exception: If the limit is applied at the gateway/WAF level.
- **SEC-17** · MUST · High ⁺ · `CA3075` `CA3077` — XXE is prohibited in XML processing: `XmlReaderSettings { DtdProcessing = DtdProcessing.Prohibit, XmlResolver = null }`; `XmlResolver = null` on `XmlDocument`/`XmlTextReader`; `XslCompiledTransform`/`XmlSchema` are not loaded from untrusted sources; `System.Text.Json` instead of XML where possible.
- **SEC-18** · MUST · Medium ⁺ · `CA3007` — Open redirects are prohibited: a user-supplied `returnUrl`/`redirect` value is checked with `Url.IsLocalUrl(...)` or an allow-list before redirecting; redirects to external URLs only from a fixed list.
  Profile: `WebApi`, `MinimalApi`, Blazor Server, `Legacy` (MVC 5).
- **SEC-19** · MUST · Medium ⁺ · `CA3012` — Regex injection and ReDoS: user input is not used as a regex *pattern* (if unavoidable, `Regex.Escape`); every regex applied to untrusted input has a `MatchTimeout` or `RegexOptions.NonBacktracking`; patterns are static via `[GeneratedRegex]` (PERF-06).
- **SEC-20** · MUST · Critical ⁺ · `CA5359` `CA5364` `CA5386` `CA5397` — TLS/certificate validation is not disabled: `ServerCertificateCustomValidationCallback = (…) => true`, `DangerousAcceptAnyServerCertificateValidator`, `ServicePointManager.ServerCertificateValidationCallback` ❌ (even in Development only behind a configuration flag and never reaching the production build); `SslProtocols`/`SecurityProtocolType` are not hard-coded (`Tls`/`Tls11` ❌) — OS default (`SslProtocols.None`/`SystemDefault`); an internal CA certificate is trusted via the trust store, not via a callback.

---

## 10. PERF — Performance

- **PERF-01** · MUST · High — `HttpClient` is not created on every call; `IHttpClientFactory` / typed clients (`services.AddHttpClient<T>()`) are used; `BaseAddress` and `Timeout` come from configuration (Options) (see PERF-12).
- **PERF-02** · MUST · Medium — `new Thread` is not created directly; `Task`/ThreadPool is used. Wrapping I/O in `Task.Run` on the ASP.NET Core request path is a finding.
- **PERF-03** · SHOULD · Low — `StringBuilder` is used for string concatenation inside loops. For a fixed number of parts, interpolation and `string.Concat` are equally acceptable; no optimization without measurement.
- **PERF-04** · SHOULD · Low · `CA1862` — Case-insensitive comparison is done with `StringComparison.OrdinalIgnoreCase`, not with `ToLower()`/`ToUpper()`.
- **PERF-05** · SHOULD · Low · `CA1827` `CA1851` — LINQ: `Any()` for existence checks (`Count() > 0` ❌; the `Count`/`Length` property is acceptable on a materialized collection); filters are combined and the result is materialized once; the same `IEnumerable` is not enumerated repeatedly; if the size is known, collection capacity is set in advance.
- **PERF-06** · SHOULD · Low · `CA1869` `SYSLIB1045` — Expensive, reusable objects are cached: `Regex` static and via `[GeneratedRegex]`, `JsonSerializerOptions` created once and shared (`new JsonSerializerOptions` on every call ❌), reflection results, delegates; lazy creation via `Lazy<T>`.
- **PERF-07** · SHOULD · Medium — Frequently read, rarely changing data is cached with `IMemoryCache`/`IDistributedCache`/`HybridCache` with an expiration policy; PII is not used in cache keys; cache stampedes are prevented — `HybridCache.GetOrCreateAsync` (built-in stampede protection) or a per-key `SemaphoreSlim`; `IMemoryCache.GetOrCreateAsync` alone does not coalesce concurrent misses.
- **PERF-08** · SHOULD · Low — `System.Text.Json` is the default choice for serialization; `record` is used for DTOs that require value equality.
- **PERF-09** · SHOULD · Low — Thread-safe collections (`ConcurrentDictionary`) are chosen only when there is real concurrent access; otherwise `Dictionary`.
- **PERF-10** · SHOULD · Low — Allocation-reduction techniques (`Span<T>`, `ArrayPool<T>`, `struct`, `ValueTuple`, `stackalloc`, frozen collections, etc.) are applied only on measured hot paths; the list is in §A.2. Speculative micro-optimization is neither a finding nor a requirement.
- **PERF-11** · SHOULD · Low — `const` is used for compile-time constants, `static readonly` for immutable values computed at runtime.
- **PERF-12** · MUST · Medium ⁺ — External calls (HTTP, DB, message broker, gRPC) are executed with a resilience policy: an explicit timeout, a bounded number of retries with jitter (only for idempotent operations and transient errors), a circuit breaker where needed — via `AddStandardResilienceHandler()` (`Microsoft.Extensions.Http.Resilience`) or Polly; unbounded retries and calls without a timeout ❌.
  Exception: If the policy is applied at the gateway/service mesh level, it is not duplicated in code.

---

## 11. DB — Database, EF Core and Dapper/ADO.NET

- **DB-01** · MUST · High — No N+1 queries: related data is eager-loaded in EF Core with `Include`/`ThenInclude` or projected to a DTO with `Select`; in Dapper it is fetched in a single query with multi-mapping/`IN (...)`; queries inside loops and lazy loading on the request path ❌.
- **DB-02** · MUST · Medium — `AsNoTracking()` is applied to read-only queries; only the required columns are selected (`Select` projection, `SELECT *` ❌).
  Profile: `EFCore` (the column-selection part applies to every DB access).
- **DB-03** · MUST · Medium — Filtering, sorting and paging are done server-side (`Where`/`OrderBy`/`Skip`/`Take` on `IQueryable` → `ToListAsync`; `WHERE`/`ORDER BY`/`OFFSET … FETCH` in raw SQL); unbounded result sets and client-side evaluation are prohibited.
- **DB-04** · MUST · High ⁺ — The same `DbContext` instance is not used concurrently (`Task.WhenAll` on the same context ❌); `DbContext` has a `Scoped` lifetime.
  Profile: `EFCore`.
- **DB-05** · MUST · Medium — An operation writing to multiple entities/tables is atomic: `IUnitOfWork.CommitAsync` in DotnetTemplate, a single `SaveChangesAsync` or an explicit transaction (`BeginTransactionAsync`, `TransactionScope` + `TransactionScopeAsyncFlowOption.Enabled`) in other projects; transactions are kept short, large-volume operations are split into chunks.
- **DB-06** · MUST · Medium — Every schema change comes with a migration (EF Core migration, FluentMigrator/DbUp script); an applied migration is not edited. A destructive migration (dropping a table/column) → **High**, a data-preservation plan is required.
- **DB-07** · SHOULD · Low — Indexes are created for frequently filtered/joined columns; redundant indexes are avoided (because of the write cost); bottlenecks are investigated with `EXPLAIN PLAN`.
- **DB-08** · MUST · Medium — Every table has a `PRIMARY KEY`, relationships have `FOREIGN KEY`s, `NOT NULL`/`CHECK` constraints exist for integrity; `ON DELETE CASCADE` is a deliberate choice (the default is soft delete — TPL-08).
  Example: `CHECK (AGE >= 0 AND AGE <= 150)`
- **DB-09** · MUST · Low — Oracle object names are `UPPER_SNAKE_CASE`, table names are singular (`PATIENT`, `PATIENT_ID`); SQL is indented and carries a comment explaining its purpose (style recommendations — DB-15).
  Profile: `Oracle`.
- **DB-10** · MUST · Medium — Bulk operations are executed with batch/PL/SQL procedures or `ExecuteUpdateAsync`/`ExecuteDeleteAsync`, not with row-by-row loops.
- **DB-11** · MUST · Medium ⁺ — For soft-deleted entities the filter is centralized: a global query filter in EF Core (`HasQueryFilter(e => !e.IsDeleted)`), a view or a common `WHERE IS_DELETED = 0` condition in raw SQL; bypassing the filter with `IgnoreQueryFilters()` is justified.
- **DB-12** · MUST · Medium ⁺ — Entities that can be updated concurrently have an optimistic concurrency token (`[Timestamp]`/`RowVersion`, `IsRowVersion()`/`IsConcurrencyToken()`; a version column in Oracle; `WHERE ROW_VERSION = :expected` in raw SQL); `DbUpdateConcurrencyException` is caught and returned as `409 Conflict` (API-06); a read–modify–write sequence without a token ❌.
- **DB-13** · SHOULD · Medium ⁺ — The provider's execution strategy is enabled for transient DB errors (`EnableRetryOnFailure`); a manually opened transaction combined with retry is executed inside `CreateExecutionStrategy().ExecuteAsync(...)`, otherwise the transaction breaks on re-execution.
  Profile: `EFCore` (for Dapper/ADO.NET, the PERF-12 policy).
  Exception: Retry is disabled for non-idempotent operations.
- **DB-14** · MUST · Medium ⁺ · `CA2100` — Dapper/ADO.NET access: the connection and command are released with `await using` (returned to the pool), `CommandTimeout` is set explicitly (the default 30 s is not suitable for heavy queries/batches), parameters via `DynamicParameters`/`DbParameter` (SEC-05), multi-row writes inside a transaction (DB-05); the result of `QueryAsync(..., buffered: false)` is enumerated once while the connection is open.
  Profile: code with direct DB access outside EF Core.
- **DB-15** · SHOULD · Low ⁺ — Hand-written SQL style: ANSI `JOIN … ON` (`USING` for same-named columns in Oracle), comma joins + `WHERE` ❌; the column list is written explicitly in `INSERT`; aliases and bind variable names are meaningful; keywords in a consistent case.

SQL injection → SEC-05.

---

## 12. API — HTTP API design and versioning

- **API-01** · MUST · High — Breaking changes (removing/renaming a field, type changes, behavior changes) are not made in the existing version; a new version is created and backward compatibility is preserved.
- **API-02** · MUST · Medium — The version is specified in the URL path and configured in `Program.cs` with the `Asp.Versioning.*` packages (the successor of `Microsoft.AspNetCore.Mvc.Versioning`): in controllers `[Route("api/v{version:apiVersion}/[controller]")]` + `[ApiVersion("1.0")]` (`Asp.Versioning.Mvc`); in Minimal API `app.NewVersionedApi().MapGroup("api/v{version:apiVersion}/patients").HasApiVersion(1.0)` (`Asp.Versioning.Http`).
  Example: `/api/v1/patients`
- **API-03** · MUST · Medium — Before an old version is removed, it is marked with `[ApiVersion("1.0", Deprecated = true)]`, clients are notified and a transition period (6 months by default) is kept; changes are documented in `docs/api_changes.md`.
- **API-04** · SHOULD · Low — Version-specific controllers are kept in separate folders (`Controllers/v1`, `Controllers/v2`).
- **API-05** · MUST · Medium — Controllers are thin: they only accept the input DTO, call the service and return the result (`RequestResult<T>` — DotnetTemplate; `ActionResult<T>` — other projects); business logic, EF queries and mapping are not in the controller (see TPL-04…TPL-07). Minimal API equivalent — API-11.
- **API-06** · MUST · Medium ⁺ · `API1000`–`API1003` — HTTP status codes match the semantics (`201` created, `204` no content, `400` validation, `401`/`403` auth, `404` not found, `409` conflict); every endpoint is documented in OpenAPI: `[ProducesResponseType]` in controllers, `TypedResults`/`.Produces<T>()` in Minimal API (API-12).
- **API-07** · MUST · Medium ⁺ — Operations with side effects that can be resubmitted (payments, creating an application, integration callbacks) are idempotent: via an `Idempotency-Key` header or a natural unique key/constraint, a duplicate request does not create a second write and returns the same response; `PUT`/`DELETE` are kept naturally idempotent (for message consumers, MSG-01).
- **API-08** · MUST · Medium ⁺ — Date/time in the contract is transmitted in ISO 8601 format as UTC or with an offset (`DateTimeOffset` or UTC `DateTime`) and stored in the DB as UTC; in code, the injected `TimeProvider` is used instead of `DateTime.Now`/`DateTime.UtcNow` directly. Monetary values are `decimal` (`double`/`float` ❌).
  Profile: all profiles (unlike the API family — the `TimeProvider` and `decimal` requirement is universal).
- **API-09** · MUST · Medium ⁺ — List-returning endpoints are paged (`page`/`pageSize` or cursor); an upper bound (e.g. 100) is enforced for `pageSize` and metadata (`TotalCount`, `HasNext`) is returned in the response (DB-03).
  Exception: Dictionary lists of known, small size (enum values, country/currency lists) may be returned without paging; this is noted in the response type/documentation.
- **API-10** · SHOULD · Low ⁺ — Routes are built with plural nouns, in kebab-case, without verbs; JSON property names are camelCase, enums are serialized as strings (`JsonStringEnumConverter`) — by team agreement.
  Example: `GET /api/v1/patient-records/{id}` ✅ · `GET /api/v1/getPatientRecord?id=` ❌
- **API-11** · MUST · Medium ⁺ · `ASP0014` — Endpoint handlers are thin (API-05 equivalent): endpoints are grouped with `MapGroup` and registered in a separate static class/extension method (`MapPatientEndpoints`) — long lambda chains in `Program.cs` ❌; dependencies are injected as handler parameters; business logic and EF queries live in the service.
  Profile: `MinimalApi`.
- **API-12** · MUST · Medium ⁺ · `ASP0003` `ASP0004` `ASP0017` `ASP0018` `ASP0022` — Responses are returned with `TypedResults` (`Results<Ok<PatientDto>, NotFound, ValidationProblem>`) — status codes and OpenAPI metadata are known at compile time; if `IResult`/`Results.Ok(...)` is used, `.Produces<T>()`/`.ProducesProblem()` is written explicitly (API-06); MVC `ActionResult` and model-binding attributes in route handlers ❌; route parameters match handler parameters, there are no route conflicts.
  Profile: `MinimalApi`.
- **API-13** · MUST · High ⁺ · `ASP0001` `ASP0025` — Authorization at group level: `MapGroup(...).RequireAuthorization()` or a fallback policy (SEC-08); `AllowAnonymous()` at endpoint level with explicit justification. Validation is executed at the boundary with an `IEndpointFilter` (`AddEndpointFilter<ValidationFilter<T>>`) / FluentValidation filter — the automatic `400` response of `[ApiController]` does not exist in Minimal API, `ValidationProblem` is returned explicitly (TPL-05 equivalent).
  Profile: `MinimalApi`.

---

## 13. TEST — Tests

- **TEST-01** · MUST · Medium — Unit tests are written/updated for every new or changed service, controller/endpoint, validator and mapping; positive, negative and edge scenarios are covered.
- **TEST-02** · SHOULD · Low — The default framework is `xUnit` + `Moq`; the project's existing test stack (NUnit/MSTest, NSubstitute/FakeItEasy, Shouldly) takes precedence and is not a finding — two stacks are not mixed in one project. `FluentAssertions` is allowed only on the 7.x line (≥ 8 has a commercial license — TECH-08).
- **TEST-03** · MUST · Low — The test name expresses the behavior and the scenario: `Method_Scenario_ExpectedResult` or `Should_…_When_…`; the body is structured with `Arrange` / `Act` / `Assert` phases.
  Example: `GetBalance_Should_Return_Zero_When_Account_Is_Negative`
- **TEST-04** · MUST · Medium — Each test checks one behavior, is independent of other tests and is deterministic: real time, network, DB and shared static state are not used (time is abstracted with `TimeProvider`/`FakeTimeProvider`, waiting with `Thread.Sleep`/`Task.Delay` ❌); only the required dependencies are mocked.
- **TEST-05** · MUST · Medium — Asserts are meaningful (just "did not throw" is not enough); a message explaining the failure is added when useful.
- **TEST-06** · MUST · Low — Different inputs for the same behavior are checked with `[Theory]` + `[InlineData]`/`[MemberData]`/`[ClassData]`; common setup is shared via `IClassFixture`/`CollectionFixture`; large test data is loaded from a separate file (JSON).
- **TEST-07** · MUST · Critical — No real PII in test data (SEC-02).
- **TEST-08** · SHOULD · Low — Coverage target for business logic ≥ 80 %; coverage is collected with `coverlet`, tracked in CI, and a decrease raises a warning.
- **TEST-09** · SHOULD · Low — Layer dependencies and DI rules are verified with architecture tests.
- **TEST-10** · SHOULD · Low — Unit tests are fast (one test ≤ 5 s); scenarios requiring external systems are moved to integration tests.
- **TEST-11** · SHOULD · Medium ⁺ — The middleware pipeline, authentication/authorization, routing, model binding and validation are verified in integration tests with `WebApplicationFactory<Program>`; EF queries are tested against a real provider (Testcontainers, local DB) — the EF `InMemory` provider is not used for query tests because it does not emulate relational behavior (constraints, transactions, SQL translation).
  Profile: the integration part `WebApi`, `MinimalApi`, Blazor Server; the EF part via the `EFCore` flag.
  Exception: SQLite in-memory is allowed in simple scenarios, with its limitations documented.

---

## 14. TPL — DotnetTemplate conformance

Applies to: only projects with the `DotnetTemplate` flag. For other projects, equivalent mechanisms are stated in ERR-03, ERR-07, DB-05, API-05, API-11…API-13, and no TPL finding is created.

- **TPL-01** · MUST · Medium — New services are based on the DotnetTemplate structure: `src/Api`, `src/Application`, `src/Core`, `src/Infrastructure`, `test/Tests` and the folder convention in §A.1.
- **TPL-02** · MUST · High — The layer dependency direction conforms to ARCH-06.
- **TPL-03** · MUST · Medium — Data access goes through `IRepository<T>` and `IUnitOfWork` (`CommitAsync`) declared in `Core`; `Application` services do not access the `DbContext` directly.
- **TPL-04** · MUST · Medium — API contracts are DTOs only; entities do not leave the `Application` boundary; mapping is centralized in `Application/Mappings` — AutoMapper `Profile` (template default; version ≤ 14.0 or a license — TECH-08) or Mapperly / a manual mapping class; mapping scattered across controllers and services ❌.
- **TPL-05** · MUST · Medium — Every input DTO has a FluentValidation validator in `Application/Validators`; validation runs at the boundary.
- **TPL-06** · MUST · Medium — Errors are handled centrally in `GlobalExceptionMiddleware`; no `try/catch` is written in controllers to format responses.
- **TPL-07** · MUST · Medium — All responses are in the `RequestResult<T>` format (`IsSuccess`, `Data`, `Errors`, `StatusCode`).
- **TPL-08** · MUST · Medium — Entities are soft-deleted via `BaseEntity` (`IsDeleted`); physical deletion only with justification.
- **TPL-09** · MUST · Medium — Configuration is bound to strongly-typed classes with the Options pattern (`JwtSetting`); `IConfiguration["…"]` is not read directly in services.
- **TPL-10** · MUST · Medium — Authentication is via JWT Bearer; current user information in services is obtained from the `ICurrentUserService` abstraction, not from `HttpContext`.
- **TPL-11** · SHOULD · Low — Primary constructor + constructor injection, nullable enabled, endpoints must be documented in Swagger/OpenAPI.

---

## 15. OPS — Hosting, configuration and operational readiness

- **OPS-01** · MUST · Medium ⁺ — Health checks are wired up (`AddHealthChecks()` + `AddDbContextCheck<T>()` and critical dependencies); `/health/live` (process) and `/health/ready` (dependencies) are separate; the response does not disclose internal details (connection string, host name) (SEC-03).
  Profile: `WebApi`, `MinimalApi`, Blazor Server; `Worker` — only if it exposes an HTTP health endpoint (otherwise the orchestrator's probe mechanism is documented).
- **OPS-02** · MUST · Medium ⁺ — `BackgroundService`/`IHostedService` respects the `stoppingToken` (checked in the loop, `Task.Delay(…, stoppingToken)`), does not block startup (`ExecuteAsync` does no heavy synchronous work before the first `await`) and does not swallow errors — it catches and logs them at iteration level so that the host does not stop silently; a scope is created for each iteration with `IServiceScopeFactory` (ARCH-07).
  Profile: every project with a hosted service (`WebApi`, `MinimalApi`, `Worker`, `Console`).
- **OPS-03** · MUST · Medium ⁺ — Options classes are validated at startup (`.ValidateDataAnnotations().ValidateOnStart()` or `IValidateOptions<T>`); missing/invalid configuration fails at start time, not on the first request. Branching on the environment name in business code (`if (env.IsProduction())`) ❌ — the difference is expressed through configuration (TPL-09).
  Profile: every project using Generic Host/`WebApplicationBuilder`.
- **OPS-04** · MUST · Medium ⁺ — Request resources are bounded: `MaxRequestBodySize`/`[RequestSizeLimit]`, endpoint timeouts with `AddRequestTimeouts` (.NET 8+), Kestrel limits; CPU/memory limits are set in the container.
  Profile: `WebApi`, `MinimalApi`, Blazor Server; the container-limits part via the `Container` flag.
- **OPS-05** · SHOULD · Low ⁺ — Observability: trace context is propagated with W3C `traceparent`, OpenTelemetry (trace/metric/log) or an equivalent is wired up; the correlation id is returned in a response header (LOG-07).
  Profile: `WebApi`, `MinimalApi`, `Worker`, Blazor Server.
- **OPS-06** · SHOULD · Low ⁺ — The Dockerfile is multi-stage (`sdk` → `aspnet`/`runtime`), the application runs as a non-root user (`USER app`/`APP_UID`), secrets and `appsettings.Development.json` are not included in the image, a `.dockerignore` exists.
  Profile: `Container` flag.
- **OPS-07** · MUST · Medium ⁺ — The middleware order is correct: `GlobalExceptionMiddleware`/`UseExceptionHandler` → `UseHsts`/`UseHttpsRedirection` → `UseRouting` → `UseCors` → `UseRateLimiter` → `UseAuthentication` → `UseAuthorization` → endpoints; `UseAuthentication` always comes before `UseAuthorization`.
  Profile: `WebApi`, `MinimalApi`, Blazor Server.

---

## 16. LIB — Library and NuGet package

Applies to: the `Library` profile (internal shared libraries and NuGet packages). Profile overrides: ASY-06 → MUST (`ConfigureAwait(false)`), ASY-05 → the public async API accepts a `CancellationToken`; ARCH-06 → no third-party types in the public contract (LIB-03).

- **LIB-01** · MUST · High ⁺ · `RS0016` `RS0017` `CP0001`–`CP0009` — The public API surface is tracked and breaking changes are detected at build time: `Microsoft.CodeAnalysis.PublicApiAnalyzers` (`PublicAPI.Shipped.txt` / `PublicAPI.Unshipped.txt`) or `<EnablePackageValidation>true</EnablePackageValidation>` + `<PackageValidationBaselineVersion>`; removing a public type/member or changing its signature or behavioral contract only in a major version (SemVer); the `Unshipped` file is updated in the PR.
- **LIB-02** · MUST · Medium ⁺ — Obsolete APIs are marked with `[Obsolete("reason + alternative", DiagnosticId = "XYZ0001", UrlFormat = "…")]`, kept for at least one minor version and removed only in the next major; `error: true` only at a major transition; the change is recorded in the package's `CHANGELOG`/release notes.
- **LIB-03** · MUST · Medium ⁺ · `CA1002` `CA1819` — Public signatures are stable and minimal: `IReadOnlyList<T>`/`IReadOnlyCollection<T>`/`IEnumerable<T>` is returned instead of `List<T>`/arrays, the most general interface is accepted as a parameter; an empty collection, not `null`, is returned for collections; third-party types (EF Core, Newtonsoft, broker SDKs) do not leak into the public contract (ARCH-06); public types are `sealed` by default — extensibility is a deliberate decision.
- **LIB-04** · MUST · Low ⁺ — `InternalsVisibleTo` only for the test assembly (`<InternalsVisibleTo Include="$(AssemblyName).Tests" />`); a type needed by consumers is promoted from `internal` to `public` only through the LIB-01 process; `internal` types are not exposed to other product assemblies via `InternalsVisibleTo`.
- **LIB-05** · SHOULD · Low ⁺ · `IL2026` `IL2075` `IL3050` — A package for general use is trimming/AOT-ready: warnings are surfaced at build time with `<IsTrimmable>true</IsTrimmable>` (+ `<IsAotCompatible>true</IsAotCompatible>`); reflection-based code is annotated with `[RequiresUnreferencedCode]`/`[RequiresDynamicCode]`/`[DynamicallyAccessedMembers]`; a source-generated `JsonSerializerContext` for `System.Text.Json`.
- **LIB-06** · SHOULD · Low ⁺ — Package metadata and reproducibility: `PackageId`, `Authors`, `Description`, `PackageLicenseExpression`, `PackageReadmeFile`, `RepositoryUrl` are filled in; `<Deterministic>true</Deterministic>` + `<ContinuousIntegrationBuild>true</ContinuousIntegrationBuild>` in CI, SourceLink and a symbol package (`.snupkg`) are published; `netstandard2.0`/multi-TFM targeting is chosen according to consumer requirements (TECH-01).

---

## 17. MSG — Messaging and background processing

Applies to: every project with the `Messaging` flag (broker consumer/producer, outbox relay). The hosted service rules (OPS-02) and the ASY family apply additionally.

- **MSG-01** · MUST · High ⁺ — Consumers are idempotent: under at-least-once delivery and redelivery, reprocessing the same message does not repeat the side effect — an inbox (dedup) table or a unique constraint keyed by `MessageId`/business key; the check is performed in the same transaction as the write (the non-HTTP equivalent of API-07).
- **MSG-02** · MUST · High ⁺ — The DB write and message publishing are atomic: dual-write (`SaveChangesAsync` + `PublishAsync` separately) ❌; the Transactional Outbox is used (MassTransit `AddEntityFrameworkOutbox`, NServiceBus Outbox, Wolverine durable outbox or a manual outbox table + relay); the message is sent only after the commit.
- **MSG-03** · MUST · Medium ⁺ — Poison messages are not retried indefinitely: a bounded number of retries with increasing delay (`UseMessageRetry`, `UseDelayedRedelivery`), then a dead-letter/error queue; permanent errors (deserialization, validation, business rejection) go to the DLQ immediately without retry, transient errors (timeout, `Unavailable`) with retry; the DLQ is wired to monitoring and alerting.
- **MSG-04** · MUST · Medium ⁺ — Concurrency is bounded: `PrefetchCount`/`ConcurrentMessageLimit`/`MaxConcurrentCalls` are set explicitly (not left at the default); for in-process producer–consumer, a bounded `Channel<T>` (with `BoundedChannelFullMode` chosen), `Parallel.ForEachAsync` only with `MaxDegreeOfParallelism`; if ordering matters, a partition/session key is used and parallel consumers do not break the order.
- **MSG-05** · MUST · Medium ⁺ — Graceful shutdown: `HostOptions.ShutdownTimeout` is set according to the longest message processing; in-flight messages are completed with the `stoppingToken` or returned without ack (nack/requeue), partial processing is not committed; acceptance of new messages stops during shutdown (consumer `Stop` first, connection `Dispose` after).
- **MSG-06** · SHOULD · Low ⁺ — The message contract is versioned: adding a field is backward compatible, removal/renaming goes through a new message type/version (API-01 equivalent); PII in the message body is minimal and encrypted when necessary (SEC-02, SEC-07); trace context (`traceparent`) and the correlation id are passed in message headers (OPS-05, LOG-07).

---

## 18. UI — User interface (Blazor, WPF, WinForms, MAUI)

Applies to: the `UI` profile. Profile overrides: ASY-03 → Critical (UI thread deadlock), ASY-06 → reversed (UI-01). For Blazor Server/Interactive Server, the OPS and HTTP host SEC rules apply as well.

- **UI-01** · MUST · High ⁺ — The UI thread is accessed only with correct marshaling: WPF `Dispatcher.InvokeAsync`, WinForms `Control.InvokeAsync`/`BeginInvoke`, MAUI `MainThread.InvokeOnMainThreadAsync`, in Blazor `InvokeAsync(StateHasChanged)` for events coming from a foreign thread; synchronous I/O and `.Result`/`.Wait()` on the UI thread ❌ (ASY-03 — Critical); `ConfigureAwait(false)` in code that must return to the UI thread ❌.
- **UI-02** · MUST · Medium ⁺ — Leak sources are closed: event subscriptions (`+=`), timers, `IObservable`/`IOptionsMonitor.OnChange` subscriptions are cancelled in the component's/window's `Dispose`/`DisposeAsync`; Blazor components implement `IAsyncDisposable`, dispose JS interop objects (`IJSObjectReference`, `DotNetObjectReference`) and cancel long-running work from `OnInitializedAsync` with a `CancellationTokenSource` when the component is torn down; an infinite `StateHasChanged` loop in `OnAfterRenderAsync` ❌.
- **UI-03** · MUST · Critical ⁺ — No secrets are shipped to the client side: no API keys, connection strings or signing keys in Blazor WebAssembly/MAUI code and `wwwroot/appsettings.json` (SEC-01); client-side `[Authorize]`/`AuthorizeView` is UI hiding only — the server API re-authorizes on every call (SEC-08); `IHttpContextAccessor` is not used in Blazor Server components — the auth state comes from `AuthenticationStateProvider`, user information from the `ICurrentUserService` equivalent.
- **UI-04** · SHOULD · Low ⁺ — UI logic lives in a testable layer: MVVM in WPF/MAUI (`INotifyPropertyChanged`/`ObservableObject`, commands as `AsyncRelayCommand` — not `async void`, ASY-02), code-behind only for view logic; in Blazor the render load is managed (`@key`, `ShouldRender`, large lists with `Virtualize`), `[Parameter]` values are not mutated inside the component.

---

## 19. LEG — Legacy .NET Framework 4.x

Applies to: the `Legacy` profile (ASP.NET MVC 5 / Web API 2, WCF, Windows Service, WinForms/WPF 4.x) — changed code only. TECH-01/TECH-07/TECH-09, TPL, OPS, API-02 are not required. Profile overrides: ASY-03 → Critical (`SynchronizationContext` deadlock), ASY-06 → MUST · Medium, ASY-04 → with the available async APIs (`HttpClient`, ADO.NET `*Async`).

- **LEG-01** · MUST · High ⁺ · `SYSLIB0014` — `WebRequest`/`HttpWebRequest`/`WebClient` are not used in new code — `HttpClient` (a shared static instance or `IHttpClientFactory`, PERF-01); `ServicePointManager.SecurityProtocol` is not hard-coded (`SystemDefault`, .NET 4.7+) and certificate validation is not disabled (SEC-20); `ServicePointManager.DefaultConnectionLimit` is changed only based on measurement.
- **LEG-02** · MUST · Medium ⁺ — Ambient state is not used in business code: instead of `HttpContext.Current`, `Thread.CurrentPrincipal`, `CallContext`, the current user/correlation is passed through an abstraction (`ICurrentUserService` equivalent, TPL-10) or `AsyncLocal<T>` — `HttpContext.Current` may be `null` after `ConfigureAwait(false)`; large/sensitive objects are not stored in `Session`.
- **LEG-03** · SHOULD · Low ⁺ — New code is written migration-ready: business logic in a form that can be extracted into a `netstandard2.0` library, `System.Web`/`System.ServiceModel` dependencies kept in the boundary layer; `packages.config` → `PackageReference`; the .NET Upgrade Assistant report is tracked for the changed modules; `BinaryFormatter`/`SoapFormatter` (SEC-06) and .NET Remoting in new code ❌.

---

## 20. RPC — gRPC

Applies to: projects with the `gRPC` flag (`Grpc.AspNetCore` services, `Grpc.Net.Client` clients). SEC-08 (`[Authorize]` at service/method level) and LOG-06 (`EnableDetailedErrors` only in Development) apply.

- **RPC-01** · MUST · Medium ⁺ — A deadline is set on every client call (`CallOptions.Deadline`/`WithDeadline`, value from configuration); on the server side `ServerCallContext.CancellationToken` is passed to all downstream calls (ASY-05); the `DeadlineExceeded`/`Cancelled` statuses are not logged as `Error` (ERR-06); `GrpcChannel` is not created on every call — `AddGrpcClient<T>()` (PERF-01), retry policy via `MethodConfig` (PERF-12).
- **RPC-02** · MUST · Medium ⁺ — Errors are returned as `RpcException` + a semantic `StatusCode` (`NotFound`, `InvalidArgument`, `AlreadyExists`, `PermissionDenied`, `Unavailable`); `Unknown`/`Internal` only for unexpected errors and without internal details (ERR-03 equivalent); the mapping lives in a central `Interceptor`, `try/catch` in every service method ❌ (ERR-05); validation errors as `InvalidArgument` + `Trailers`/`Google.Rpc.Status` details.
- **RPC-03** · MUST · High ⁺ — The proto contract evolves backward-compatibly: field numbers are not reused, removed fields are marked `reserved`; a field's type is not changed (renaming is wire-compatible but breaks JSON transcoding/`json_name` clients); new fields with default values/`optional`; removing a service/method or changing semantics goes through a new package version (API-01); `.proto` files come from a shared repo/package and are not copied by hand.

---

## Appendix A — Informational (not findings)

### A.1 DotnetTemplate summary

- **Layers:** `Api → Application → Core`; `Infrastructure → Core`.
- **Folders:** `src/Api/{Controllers, Extentions, Program.cs, appsettings.json}` (`Extentions` — the spelling as it currently exists in the template) · `src/Application/{Commons, Dtos, Enums, Mappings, Services, Validators}` · `src/Core/{Entities, Repositories}` · `src/Infrastructure/{Configurations, Data/Contexts, Migrations, Repositories}` · `test/Tests/{Services, Controllers, Validators, Mappings}`.
- **Stack:** .NET 10 / C# 13 · ASP.NET Core Web API · EF Core (SQL Server, replaceable) · AutoMapper 16 (⚠ commercial license — TECH-08; pinning to `14.0.0` or migrating to Mapperly must be resolved by the template team) · FluentValidation · JWT Bearer · `Microsoft.Extensions.Logging` · Swagger/OpenAPI · Docker.
- **Patterns:** Clean/Onion Architecture · Repository + Unit of Work · DTO + AutoMapper Profile · FluentValidation · `GlobalExceptionMiddleware` · `RequestResult<T>` · `BaseEntity` soft delete · Options pattern · `ICurrentUserService` · Primary constructors.
- **Tests:** `xUnit` + `Moq`, coverage with `coverlet`.
- **Profile:** `WebApi` + the `DotnetTemplate`, `EFCore`, `Container` flags.

### A.2 Allocation and hot-path techniques (MAY — only at a measured bottleneck)

`Span<T>` / `Memory<T>` / `ReadOnlySpan<char>` · `ArrayPool<T>` / object pools · `struct` for small immutable values · `ValueTuple` · `stackalloc` (small buffers) · `FrozenDictionary`/`FrozenSet` (.NET 8+) · `SearchValues<T>` (.NET 8+) · `Array.Fill` · `CollectionsMarshal.AsSpan` · generic math (`IAdditionOperators<T,T,T>`) · `[MethodImpl(MethodImplOptions.AggressiveInlining)]` · bit operations · `GC.TryStartNoGCRegion` · `WeakReference`. Reducing boxing/unboxing is a general recommendation.

### A.3 Hosting and operations recommendations

`ResponseCompression` · `ThreadPool.SetMinThreads` only based on measurement · load testing (`k6`) and profiling (`dotnet-counters`, `dotnet-trace`, Visual Studio Profiler) · micro-benchmarks with `BenchmarkDotNet`. Container and request limits → OPS-04.

### A.4 Process rules (not checked in code review)

At least two reviewers per PR · TDD (Red–Green–Refactor) recommendation · running the tests locally before deployment · test, coverage, TODO/HACK, secret, license and log scans in CI/CD · agreeing the naming, error handling and SQL standards with the team and keeping them in the project documents · keeping the profile list (§0) aligned with the project types that actually exist in the team.

### A.5 Analyzer index

| Analyzer | Rule | Analyzer | Rule |
|---|---|---|---|
| `SA1101` | STY-06 | `SA1600` `SA1611` `SA1615` `CS1591` | DOC-01 |
| `SA1300` | NAM-01 | `SA1649` `SA1402` | STY-01 |
| `SA1302` | NAM-04 | `CA1000` | ARCH-08 |
| `SA1306` `SA1312` `SA1313` | NAM-02 | `CA1012` | ARCH-09 |
| `SA1308` `SA1309` `SA1310` `CA1707` | NAM-03 | `CA2000` `CA1816` `CA1001` `CA2213` | ARCH-10 |
| `SA1401` `CA1051` | STY-08 | `ASP0000` | ARCH-07 |
| `SA1403` | STY-02 | `CA1710` `CA1720` | NAM-07 |
| `SA1407` `SA1408` | STY-05 | `CA1827` `CA1851` | PERF-05 |
| `SA1500` `SA1503` | STY-04 | `CA1862` | PERF-04 |
| `SA1502` | STY-03 | `CA1869` `SYSLIB1045` | PERF-06 |
| `SA1518` | STY-07 | `CA2254` `CA1727` `CA2253` `CA2017` | LOG-01 |
| `CA1305` `CA1307` `CA1309` `CA1310` | STY-09 | `CA1848` `CA1873` | LOG-07 |
| `CS8600`–`CS8625` | TECH-06 | `CA1031` | ERR-01 |
| `NU1901`–`NU1904` | TECH-07 | `CA2200` | ERR-02 |
| `VSTHRD100` `AsyncFixer03` | ASY-02 | `CA3004` | ERR-03 |
| `VSTHRD002` `AsyncFixer02` | ASY-03 | `CA2201` `CA1032` | ERR-07 |
| `CA1849` `VSTHRD103` | ASY-04 | `CA3001` `CA2100` `EF1002` | SEC-05 |
| `CA2016` `CA1068` | ASY-05 | `SYSLIB0011` | SEC-06 |
| `CA2007` `VSTHRD111` | ASY-06 | `CA3003` `CA3006` | SEC-14 |
| `AsyncFixer01` | ASY-08 | `CA5350` `CA5351` `CA5394` `CA5404` | SEC-15 |
| `CA2012` | ASY-09 | `CA3075` `CA3077` | SEC-17 |
| `VSTHRD110` `AsyncFixer04` | ASY-11 | `CA3007` | SEC-18 |
| `CA2100` | DB-14 | `CA3012` | SEC-19 |
| `API1000`–`API1003` | API-06 | `CA5359` `CA5364` `CA5386` `CA5397` | SEC-20 |
| `ASP0014` | API-11 | `RS0016` `RS0017` `CP0001`–`CP0009` | LIB-01 |
| `ASP0003` `ASP0004` `ASP0017` `ASP0018` `ASP0022` | API-12 | `CA1002` `CA1819` | LIB-03 |
| `ASP0001` `ASP0025` | API-13 | `IL2026` `IL2075` `IL3050` | LIB-05 |
| `SYSLIB0014` | LEG-01 | | |

Analyzers that require an additional package (their codes count as "the analyzer should have caught it" only if the package is referenced): `Microsoft.VisualStudio.Threading.Analyzers` (`VSTHRD…`), `AsyncFixer` (`AsyncFixer0…`), `Microsoft.CodeAnalysis.PublicApiAnalyzers` (`RS0016`/`RS0017`), `Microsoft.CodeAnalysis.BannedApiAnalyzers` (`RS0030` — `DateTime.Now`, `Thread.Sleep`, `BinaryFormatter` can be banned via `BannedSymbols.txt`: API-08, ASY-12, SEC-06), `Microsoft.AspNetCore.Mvc.Api.Analyzers` (`API1000`+). `ASP0…` is included in the ASP.NET Core SDK, `IL…`/`CP…` in the .NET SDK (with the corresponding MSBuild flag). The security category (`CA2100`, `CA3…`, `CA5…`) is disabled by default — TECH-02.

### A.6 Change history

**v2.2 (2026-10)**
- Profile layer: base profiles in §0 (`WebApi`, `MinimalApi`, `Worker`, `Library`, `Console`, `UI`, `Legacy`), flags (`DotnetTemplate`, `EFCore`, `Oracle`, `Messaging`, `gRPC`, `Container`), a family-level applicability matrix and a rule-level `Profile:` field (including per-profile level/severity overrides: ASY-03, ASY-06); `SKILLS.md` §5 step 0 and a `Profile:` line in the Summary.
- Template dependency gated: TPL only with the `DotnetTemplate` flag; ERR-03, ERR-07, DB-05, API-05, TPL-04, ARCH-06 rewritten with equivalent mechanisms; DB-01/DB-03/DB-06/DB-11/DB-12 generalized for non-EF forms.
- New families (all ⁺): `LIB` (LIB-01…LIB-06), `MSG` (MSG-01…MSG-06), `UI` (UI-01…UI-04), `LEG` (LEG-01…LEG-03), `RPC` (RPC-01…RPC-03).
- New rules (⁺): TECH-08 (license compliance), TECH-09 (preview/EOL — split from TECH-01), SEC-16 (general rate limit — split from SEC-13), SEC-17 (XXE), SEC-18 (open redirect), SEC-19 (regex injection/ReDoS), SEC-20 (TLS/certificates), DB-14 (Dapper/ADO.NET), DB-15 (SQL style — `USING` split from DB-09), API-11…API-13 (Minimal API).
- Analyzer codes added: ARCH-07, ARCH-10, ASY-02…ASY-06, ASY-08, ASY-09, ASY-11, ERR-01…ERR-03, ERR-07, LOG-01, LOG-07, SEC-05, PERF-06, API-06; TECH-02 now requires explicit enabling of the security analyzers.
- Clarifications: SHOULD severity ceiling (§0); the `†` deprecated marker and the `⁺` lifecycle; ASY-05 (post-commit side effects, token source); SEC-08 (fallback policy, IDOR, hub/gRPC); SEC-11 (browser clients only); SEC-12 (gateway TLS exception); API-02 (Minimal API versioning); API-08 (all profiles); API-09 (dictionary-list exception); PERF-07 (stampede/`HybridCache`); TEST-02 (MUST → SHOULD, the project's test stack takes precedence, FluentAssertions 7.x; AAA requirement → TEST-03); TEST-11 profile.
- Structure: `§16 Appendices` → `Appendix A` (stable references: §A.1, §A.2, §A.5…); A.7 open issues section; AutoMapper license note in §A.1.
- Requires team approval: the profile list (unused profiles may be removed from the matrix), TECH-08 (permitted license list, AutoMapper/FluentAssertions strategy), `SKILLS.md` §7 verdict thresholds.

**v2.1 (2026-10)**
- New rules for review gaps (all ⁺): TECH-07, STY-09, STY-10, ARCH-11, ASY-12, ERR-07, LOG-06, LOG-07, SEC-10…SEC-15, PERF-12, DB-12, DB-13, API-07…API-10, TEST-11; new family `OPS` (OPS-01…OPS-07).
- Extended: TECH-01 (target version clarified — same as the template, minimum .NET 8), TECH-03, TECH-06 (nullable analyzer codes), NAM-03/STY-06 (project-convention exception), ARCH-05 (service locator), ASY-02 (async lambda), SEC-05 (analyzer codes), PERF-01 (timeout/`BaseAddress`), TEST-04 (`TimeProvider`).
- Appendices moved §15 → §16 (in v2.2 → Appendix A); container limits moved from §16.3 to OPS-04.
- Requires team approval: NAM-03 (`_camelCase` or `this.` choice), SEC-13 (limit values), API-10 (enum serialization), TEST-11 (use of Testcontainers).

**v2.0 (2026-10)**
- The document was turned from a docx dump (5,299 lines) into a rulebook: every rule was given an ID, MUST/SHOULD/MAY, a default severity, an analyzer and an exception.
- Removed: the AI system prompt and the review output format (→ `SKILLS.md`), the docx abstract/review calls-to-action, the "getting started"/Docker/license parts of the DotnetTemplate README and its Azerbaijani duplicate, image (`images/`) references — code samples were converted to text.
- Rules marked with ⁺ did not exist in v1: ARCH-07, ASY-11, ERR-05, ERR-06, SEC-08, DB-04, DB-11, API-06.
- Outdated content removed: the `Task.Run`/`AsyncContext` recommendation for asynchronous tests (xUnit supports `async Task` tests directly); treating `static readonly` as generally "slow"; `Microsoft.AspNetCore.Mvc.Versioning` → shown as `Asp.Versioning.Mvc`.
- Contradiction resolved: Oracle table names in singular form (`PATIENT`); the v1 example used `PATIENTS`.

### A.7 Open issues and next steps

- **Skill packaging:** The Agent Skills specification requires the name `SKILL.md` — a move to the `dotnet-code-review/SKILL.md` + `dotnet-code-review/reference/guideline.md` structure is planned; until the file names change, this document and `SKILLS.md` remain in force.
- **Calibration set:** `fixtures/` — 8–10 small diffs (WebApi, MinimalApi, Worker, Library, UI) + expected finding IDs and verdict; every time the guideline changes, the skill's behavior should be checked as a regression.
- **Approval of ⁺ rules:** The v2.0–v2.2 additions (71 rules) should be reviewed with the team; approved ones get their marker removed, rejected ones are marked with `†`.
- **DotnetTemplate:** the AutoMapper 16 license decision (TECH-08), the `Extentions` folder name, confirmation of the `.NET 10` target.
- **Profile list:** profiles that do not actually exist in the team (`UI`, `Legacy`, `gRPC`) may be removed from the matrix or kept — the decision should be documented.
