# .NET diagnostics examples

## Low-impact first pass

For an authorized process and a short observation window, capture a baseline before changing code:

```text
dotnet --info
dotnet-counters monitor --process-id 1234
```

Replace the PID with the verified process ID. Tool support and counter names vary by runtime/tool version; do not leave monitoring running indefinitely. Correlate timestamps with request latency, GC heap, allocation rate, thread-pool queue/thread count, and application logs.

## Protected trace or dump

Only with authorization and secure storage:

```text
dotnet-trace collect --process-id 1234 --duration 00:00:30 --output incident.nettrace
dotnet-dump collect --process-id 1234 --output incident.dmp
```

Trace/dump files may contain secrets, tokens, PII, and request data. Restrict access, retain only under incident policy, and do not attach them to public issues. One snapshot suggests hypotheses; it does not prove a leak or deadlock by itself.

## Add a bounded operational signal

For application-specific queue pressure, expose a stable metric that can be correlated with runtime counters:

```csharp
using System.Diagnostics.Metrics;

public sealed class QueueTelemetry
{
    private static readonly Meter Meter = new("Contoso.Worker");
    private static readonly UpDownCounter<int> PendingJobs = Meter.CreateUpDownCounter<int>("worker.jobs.pending");

    public void JobQueued() => PendingJobs.Add(1);

    public void JobCompleted() => PendingJobs.Add(-1);
}
```

Keep labels bounded and verify instrument ownership/lifetime. A metric helps distinguish queue growth but does not replace trace/dump evidence when the cause is unknown.