using System;
using System.Windows.Forms;

namespace L4mpInstaller {
static class Program {
    [STAThread]
    static void Main() {
        Application.SetHighDpiMode(HighDpiMode.SystemAware);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        MainForm.DetectLanguage();
        var main = new MainForm();
        if (!main.LoadSaved()) {
            using (var lf = new LangForm()) lf.ShowDialog();
            // refresh texts after the chosen language
            main.RefreshTexts();
        }
        Application.Run(main);
    }
}
}
