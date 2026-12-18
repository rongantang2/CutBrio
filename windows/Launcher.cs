// Minimal console launcher. Python hosts the in-process media engine.
using System;
using System.Diagnostics;
using System.IO;
using System.Text;

class Launcher
{
    // Inverse of the Windows C runtime argv parser.
    static string Quote(string arg)
    {
        var result = new StringBuilder("\"");
        int backslashes = 0;
        foreach (char ch in arg)
        {
            if (ch == '\\') { ++backslashes; continue; }
            result.Append('\\', ch == '"' ? backslashes * 2 + 1 : backslashes);
            result.Append(ch);
            backslashes = 0;
        }
        return result.Append('\\', backslashes * 2).Append('"').ToString();
    }

    static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        var info = new ProcessStartInfo {
            FileName = Path.Combine(root, "runtime", "python", "python.exe"),
            Arguments = "-I -B -X utf8 " + Quote(Path.Combine(root, "app.py"))
                        + " " + string.Join(" ", Array.ConvertAll(args, Quote)),
            UseShellExecute = false,
            WorkingDirectory = Environment.CurrentDirectory
        };
        try
        {
            using (var child = Process.Start(info))
            {
                child.WaitForExit();
                return child.ExitCode;
            }
        }
        catch (Exception e)
        {
            Console.Error.WriteLine("CutBrio launcher: " + e.Message);
            return 1;
        }
    }
}
