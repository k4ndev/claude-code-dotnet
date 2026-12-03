using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;

namespace CcdnExamples.Tests;

/// <summary>
/// A private SQLite in-memory database: relational, with real transactions and constraints.
/// The connection stays open for the lifetime of the fixture so the database survives across contexts.
/// </summary>
public sealed class SqliteDatabase<TContext> : IDisposable where TContext : DbContext
{
    private readonly SqliteConnection _connection = new("Data Source=:memory:");
    private readonly Func<DbContextOptions<TContext>, TContext> _factory;

    public SqliteDatabase(Func<DbContextOptions<TContext>, TContext> factory)
    {
        _factory = factory;
        _connection.Open();
        using var context = CreateContext();
        context.Database.EnsureCreated();
    }

    public TContext CreateContext(params IInterceptor[] interceptors) =>
        _factory(new DbContextOptionsBuilder<TContext>().UseSqlite(_connection).AddInterceptors(interceptors).Options);

    public void Execute(string sql)
    {
        using var command = _connection.CreateCommand();
        command.CommandText = sql;
        command.ExecuteNonQuery();
    }

    public void Dispose() => _connection.Dispose();
}
