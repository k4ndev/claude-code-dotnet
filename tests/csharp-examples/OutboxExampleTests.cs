using System.Data.Common;
using System.Text.Json;
using CcdnExamples.Messaging;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Xunit;

namespace CcdnExamples.Tests;

public sealed class OutboxExampleTests : IDisposable
{
    private readonly SqliteDatabase<OrderingDbContext> _database = new(options => new OrderingDbContext(options));

    public void Dispose() => _database.Dispose();

    [Fact]
    public async Task Event_carries_the_final_order_id_and_both_rows_are_committed()
    {
        Order order;
        await using (var db = _database.CreateContext())
        {
            order = await OutboxExample.PlaceOrderAsync(db, Guid.NewGuid(), 42.50m, CancellationToken.None);
        }

        await using var verify = _database.CreateContext();
        var stored = await verify.Orders.SingleAsync();
        var message = await verify.OutboxMessages.SingleAsync();
        var payload = JsonSerializer.Deserialize<OrderPlaced>(message.Payload)!;
        Assert.NotEqual(Guid.Empty, stored.Id);
        Assert.Equal(order.Id, stored.Id);
        Assert.Equal(stored.Id, payload.OrderId);
        Assert.Equal("OrderPlaced.v1", message.Type);
    }

    [Fact]
    public async Task Order_and_outbox_rows_are_written_in_one_transaction()
    {
        var recorder = new TransactionRecorder();
        await using (var db = _database.CreateContext(recorder, recorder.Commands))
        {
            await OutboxExample.PlaceOrderAsync(db, Guid.NewGuid(), 10m, CancellationToken.None);
        }

        Assert.Equal(1, recorder.Started);
        Assert.Equal(1, recorder.Committed);
        var inserts = recorder.Commands.Executed.Where(x => x.Sql.Contains("INSERT", StringComparison.OrdinalIgnoreCase)).ToList();
        Assert.Contains(inserts, x => x.Sql.Contains("\"Orders\"", StringComparison.Ordinal));
        Assert.Contains(inserts, x => x.Sql.Contains("\"OutboxMessages\"", StringComparison.Ordinal));
        Assert.All(inserts, x => Assert.NotNull(x.Transaction));
        Assert.Single(inserts.Select(x => x.Transaction).Distinct());
    }

    [Fact]
    public async Task Failed_outbox_insert_rolls_back_the_order()
    {
        _database.Execute("CREATE TRIGGER reject_outbox BEFORE INSERT ON OutboxMessages BEGIN SELECT RAISE(ABORT, 'simulated outbox failure'); END;");
        await using (var db = _database.CreateContext())
        {
            await Assert.ThrowsAsync<DbUpdateException>(() => OutboxExample.PlaceOrderAsync(db, Guid.NewGuid(), 10m, CancellationToken.None));
        }

        await using var verify = _database.CreateContext();
        Assert.Equal(0, await verify.Orders.CountAsync());
        Assert.Equal(0, await verify.OutboxMessages.CountAsync());
    }

    [Fact]
    public async Task Database_generated_key_is_not_known_before_SaveChanges()
    {
        // Why the example assigns the key in the application: with an identity key, an event created
        // before SaveChangesAsync captures the CLR default, not the final database value.
        using var database = new SqliteDatabase<IdentityKeyDbContext>(options => new IdentityKeyDbContext(options));
        await using var db = database.CreateContext();
        var order = new IdentityKeyOrder();
        db.Orders.Add(order);
        var capturedBeforeSave = order.Id;
        await db.SaveChangesAsync();
        Assert.Equal(0, capturedBeforeSave);
        Assert.NotEqual(0, order.Id);
    }

    private sealed class TransactionRecorder : DbTransactionInterceptor
    {
        public int Started { get; private set; }
        public int Committed { get; private set; }
        public CommandRecorder Commands { get; } = new();

        public override DbTransaction TransactionStarted(DbConnection connection, TransactionEndEventData eventData, DbTransaction result)
        {
            Started++;
            return result;
        }

        public override ValueTask<DbTransaction> TransactionStartedAsync(DbConnection connection, TransactionEndEventData eventData, DbTransaction result, CancellationToken cancellationToken = default)
        {
            Started++;
            return ValueTask.FromResult(result);
        }

        public override void TransactionCommitted(DbTransaction transaction, TransactionEndEventData eventData) => Committed++;

        public override Task TransactionCommittedAsync(DbTransaction transaction, TransactionEndEventData eventData, CancellationToken cancellationToken = default)
        {
            Committed++;
            return Task.CompletedTask;
        }
    }

    private sealed class CommandRecorder : DbCommandInterceptor
    {
        public List<(string Sql, DbTransaction? Transaction)> Executed { get; } = [];

        public override InterceptionResult<DbDataReader> ReaderExecuting(DbCommand command, CommandEventData eventData, InterceptionResult<DbDataReader> result)
        {
            Executed.Add((command.CommandText, command.Transaction));
            return result;
        }

        public override ValueTask<InterceptionResult<DbDataReader>> ReaderExecutingAsync(DbCommand command, CommandEventData eventData, InterceptionResult<DbDataReader> result, CancellationToken cancellationToken = default)
        {
            Executed.Add((command.CommandText, command.Transaction));
            return ValueTask.FromResult(result);
        }

        public override InterceptionResult<int> NonQueryExecuting(DbCommand command, CommandEventData eventData, InterceptionResult<int> result)
        {
            Executed.Add((command.CommandText, command.Transaction));
            return result;
        }

        public override ValueTask<InterceptionResult<int>> NonQueryExecutingAsync(DbCommand command, CommandEventData eventData, InterceptionResult<int> result, CancellationToken cancellationToken = default)
        {
            Executed.Add((command.CommandText, command.Transaction));
            return ValueTask.FromResult(result);
        }
    }
}

public sealed class IdentityKeyOrder
{
    public int Id { get; set; }
}

public sealed class IdentityKeyDbContext(DbContextOptions<IdentityKeyDbContext> options) : DbContext(options)
{
    public DbSet<IdentityKeyOrder> Orders => Set<IdentityKeyOrder>();
}
