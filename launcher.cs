// Small Windows launcher. Keep this executable alongside app.py and the local .venv.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

class Launcher
{
    [STAThread]
    static void Main()
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, @".venv\Scripts\pythonw.exe");
        try
        {
            var start = new ProcessStartInfo(python, "app.py");
            start.WorkingDirectory = root;
            start.UseShellExecute = false;
            using (Process app = Process.Start(start))
            {
                app.WaitForExit();
                if (app.ExitCode == 0) return;
            }
            throw new Exception("程序异常退出。");
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message + "\n请在项目目录运行 start.bat 查看详细信息。",
                            "表情分拣站", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
