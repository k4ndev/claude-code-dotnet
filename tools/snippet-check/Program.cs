using System.Text.RegularExpressions;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

if (args.Length != 1 || !Directory.Exists(args[0]))
{
    Console.Error.WriteLine("Usage: snippet-check <directory-containing-markdown>");
    return 2;
}

var sourceFiles = Directory.EnumerateFiles(args[0], "*.md", SearchOption.AllDirectories).OrderBy(path => path, StringComparer.OrdinalIgnoreCase);
var codeFence = new Regex("^```csharp\\s*\\r?\\n(.*?)^```[ \\t]*$", RegexOptions.Compiled | RegexOptions.IgnoreCase | RegexOptions.Multiline | RegexOptions.Singleline);
var failures = new List<string>();
var snippetCount = 0;

foreach (var file in sourceFiles)
{
    var markdown = File.ReadAllText(file);
    var matches = codeFence.Matches(markdown);
    for (var index = 0; index < matches.Count; index++)
    {
        snippetCount++;
        var code = matches[index].Groups[1].Value;
        var candidates = new[]
        {
            code,
            $"class __SnippetMemberContext {{\n{code}\n}}",
            $"class __SnippetBodyContext {{ private static async System.Threading.Tasks.Task BodyAsync() {{\n{code}\n}} }}"
        };
        var parseOptions = new CSharpParseOptions(LanguageVersion.Latest);
        var diagnostics = candidates
            .Select(candidate => CSharpSyntaxTree.ParseText(candidate, parseOptions).GetDiagnostics().Where(item => item.Severity == DiagnosticSeverity.Error).ToList())
            .OrderBy(items => items.Count)
            .First();
        foreach (var diagnostic in diagnostics)
        {
            var line = diagnostic.Location.GetLineSpan().StartLinePosition.Line + 1;
            failures.Add($"{Path.GetRelativePath(args[0], file)} (snippet {index + 1}, line {line}): {diagnostic.GetMessage()}");
        }
    }
}

if (snippetCount == 0)
{
    Console.Error.WriteLine("No ```csharp fences were found.");
    return 1;
}

if (failures.Count > 0)
{
    foreach (var failure in failures)
    {
        Console.Error.WriteLine(failure);
    }

    Console.Error.WriteLine($"C# syntax check failed: {failures.Count} error(s) in {snippetCount} snippet(s).");
    return 1;
}

Console.WriteLine($"C# syntax check passed: {snippetCount} snippet(s) parsed from {args[0]}.");
return 0;