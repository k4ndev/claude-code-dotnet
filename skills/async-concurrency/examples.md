# Async and concurrency examples

## Bounded producer/consumer channel

```csharp
using System.Threading.Channels;

var channel = Channel.CreateBounded<WorkItem>(new BoundedChannelOptions(128)
{
    FullMode = BoundedChannelFullMode.Wait,
    SingleReader = true,
    SingleWriter = false
});

public sealed class WorkItemHandler
{
    public async Task ConsumeAsync(ChannelReader<WorkItem> reader, CancellationToken stoppingToken)
    {
        await foreach (var item in reader.ReadAllAsync(stoppingToken))
        {
            await ProcessAsync(item, stoppingToken);
        }
    }

    private static Task ProcessAsync(WorkItem item, CancellationToken cancellationToken) => Task.CompletedTask;
}
```

Bounded capacity and `Wait` make overload visible through producer backpressure. In production, the host must own the consumer task, complete the writer during shutdown, observe exceptions, and decide whether queued work is durable.

## Detached work anti-pattern

```csharp
_ = SaveOrderAsync(order); // failure is unobserved; request can end while work is still using scoped dependencies
```

Await request-owned work, or enqueue it to a hosted worker with explicit ownership, bounded capacity, persistence/retry policy, and shutdown behavior. Cancellation alone does not undo a database commit.