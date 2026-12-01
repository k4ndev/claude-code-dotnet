using System.Text.RegularExpressions;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

// Syntax-only check of C# fences in Markdown. Snippets are parsed, never compiled or executed,
// so a pass says nothing about missing types, semantics, or runtime behaviour.
if (args.Length != 1 || !Directory.Exists(args[0]))
{
    Console.Error.WriteLine("Usage: snippet-check <directory-containing-markdown>");
    return 2;
}

var root = args[0];
var sourceFiles = Directory.EnumerateFiles(root, "*.md", SearchOption.AllDirectories).OrderBy(path => path, StringComparer.OrdinalIgnoreCase);
var csharpLanguages = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "csharp", "cs", "c#" };
var openingFence = new Regex("^[ \\t]*(?<fence>`{3,}|~{3,})[ \\t]*(?<info>.*?)[ \\t]*$", RegexOptions.Compiled);
var skipMarker = new Regex("^[ \\t]*<!--[ \\t]*snippet-check:[ \\t]*skip(?:[ \\t]+(?<reason>.*?))?[ \\t]*-->[ \\t]*$", RegexOptions.Compiled | RegexOptions.IgnoreCase);
var directiveLike = new Regex("^[ \\t]*<!--[ \\t]*snippet-check\\b", RegexOptions.Compiled | RegexOptions.IgnoreCase);
var parseOptions = new CSharpParseOptions(LanguageVersion.Latest);

// Candidate contexts for valid fragments; PrefixLines is the number of wrapper lines before the snippet's first line.
var contexts = new (string Name, string Prefix, string Suffix, int PrefixLines)[]
{
    ("compilation unit", "", "", 0),
    ("class member", "class __SnippetMemberContext {\n", "\n}", 1),
    ("async method body", "class __SnippetBodyContext { private static async System.Threading.Tasks.Task BodyAsync() {\n", "\n} }", 1),
};

var errors = new List<string>();
var skips = new List<string>();
int discovered = 0, parsed = 0, skipped = 0, failed = 0;

foreach (var file in sourceFiles)
{
    var relative = Path.GetRelativePath(root, file).Replace('\\', '/');
    var lines = File.ReadAllText(file).Split('\n').Select(line => line.TrimEnd('\r')).ToArray();
    var snippetIndex = 0;
    (int Line, string? Reason)? pendingSkip = null;

    for (var i = 0; i < lines.Length; i++)
    {
        var fence = CSharpFence(lines[i]);
        if (fence is null)
        {
            var markerMatch = skipMarker.Match(lines[i]);
            if (markerMatch.Success)
            {
                var reason = markerMatch.Groups["reason"].Value.Trim();
                if (i + 1 < lines.Length && CSharpFence(lines[i + 1]) is not null)
                {
                    pendingSkip = (i + 1, reason.Length == 0 ? null : reason);
                }
                else
                {
                    errors.Add($"{relative}:{i + 1}: snippet-check skip marker is not directly followed by a ```csharp, ```cs or ```c# fence.");
                }
            }
            else if (directiveLike.IsMatch(lines[i]))
            {
                errors.Add($"{relative}:{i + 1}: unrecognised snippet-check directive; expected <!-- snippet-check: skip <reason> -->.");
            }

            continue;
        }

        discovered++;
        snippetIndex++;
        var openLine = i + 1;
        var skip = pendingSkip is { } pending && pending.Line == i ? pending : ((int Line, string? Reason)?)null;
        pendingSkip = null;

        var close = -1;
        for (var j = i + 1; j < lines.Length; j++)
        {
            if (IsClosingFence(lines[j], fence.Value.Marker, fence.Value.Length))
            {
                close = j;
                break;
            }
        }

        var location = $"{relative}:{openLine} (snippet {snippetIndex})";
        if (close < 0)
        {
            failed++;
            errors.Add($"{location}: unclosed C# fence; no closing {new string(fence.Value.Marker, fence.Value.Length)} before end of file.");
            break;
        }

        if (skip is { } marker)
        {
            if (marker.Reason is null)
            {
                failed++;
                errors.Add($"{relative}:{marker.Line} (snippet {snippetIndex}): snippet-check skip marker has no reason; use <!-- snippet-check: skip <reason> -->.");
            }
            else
            {
                skipped++;
                skips.Add($"SKIP {location}: {marker.Reason}");
            }

            i = close;
            continue;
        }

        var contentLines = close - i - 1;
        var code = string.Join("\n", lines, i + 1, contentLines);
        var best = contexts
            .Select(context => (Context: context, Diagnostics: CSharpSyntaxTree.ParseText(context.Prefix + code + context.Suffix, parseOptions).GetDiagnostics().Where(item => item.Severity == DiagnosticSeverity.Error).ToList()))
            .OrderBy(result => result.Diagnostics.Count)
            .First();

        if (best.Diagnostics.Count == 0)
        {
            parsed++;
        }
        else
        {
            failed++;
            foreach (var diagnostic in best.Diagnostics)
            {
                var snippetLine = diagnostic.Location.GetLineSpan().StartLinePosition.Line - best.Context.PrefixLines;
                // Diagnostics inside the wrapper prefix/suffix are attributed to the opening/closing fence line.
                var markdownLine = snippetLine < 0 ? openLine : snippetLine >= contentLines ? close + 1 : openLine + 1 + snippetLine;
                errors.Add($"{relative}:{markdownLine} (snippet {snippetIndex}): {diagnostic.Id}: {diagnostic.GetMessage()} [best context: {best.Context.Name}]");
            }
        }

        i = close;
    }
}

foreach (var skip in skips)
{
    Console.WriteLine(skip);
}

var counts = $"discovered {discovered}, parsed {parsed}, skipped {skipped}, failed {failed}";

if (errors.Count > 0)
{
    foreach (var error in errors)
    {
        Console.Error.WriteLine(error);
    }

    Console.Error.WriteLine($"C# syntax check failed: {counts}; {errors.Count} error(s) (syntax only; not compiled).");
    return 1;
}

if (discovered == 0)
{
    Console.Error.WriteLine($"C# syntax check failed: no ```csharp, ```cs or ```c# fences were found under {root}.");
    return 1;
}

if (parsed == 0)
{
    Console.Error.WriteLine($"C# syntax check failed: {counts}; every discovered snippet is skipped, so nothing was parsed.");
    return 1;
}

Console.WriteLine($"C# syntax check passed: {counts} (syntax only; not compiled).");
return 0;

(char Marker, int Length)? CSharpFence(string line)
{
    var match = openingFence.Match(line);
    if (!match.Success)
    {
        return null;
    }

    var marker = match.Groups["fence"].Value;
    var info = match.Groups["info"].Value;
    if (marker[0] == '`' && info.Contains('`'))
    {
        return null;
    }

    var language = info.Split((char[]?)null, 2, StringSplitOptions.RemoveEmptyEntries).FirstOrDefault();
    return language is not null && csharpLanguages.Contains(language) ? (marker[0], marker.Length) : null;
}

static bool IsClosingFence(string line, char marker, int length)
{
    var trimmed = line.Trim(' ', '\t');
    return trimmed.Length >= length && trimmed.All(character => character == marker);
}
