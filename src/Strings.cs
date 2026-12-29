using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace L4mpInstaller {

public static partial class Data {
    // language index: 0 en, 1 pl, 2 de, 3 ru, 4 et
    public static int Lang = 0;

    public static string S(string[] a) {
        if (a == null) return "";
        string v = a[Lang];
        return !string.IsNullOrEmpty(v) ? v : a[0];
    }

    public static string T(string key) {
        string[] a;
        if (!Ui.TryGetValue(key, out a)) return key;
        return S(a);
    }

    public static string ModName(Mod m) { return S(m.Name); }
    public static string ModShort(Mod m) { return S(m.Short); }
    public static string ModDetail(Mod m) { return S(m.Short) + "\n\n" + S(m.Extra); }
    public static string Whats() { return WhatsNew[Lang]; }
    public static string Before() { return BeforeText[Lang]; }
}

// Saved choices: %APPDATA%\L4mp-Installer\settings.json (same keys as the earlier installer versions).
public class SavedSettings {
    public int lang;
    public string game;
    public int reticle;
    public int zoom;
    public bool hpCb;
    public int distSize;
    public long distColor;
    public Dictionary<string, bool> mods;
}

public static class SettingsStore {
    static string PathOf() {
        string d = Environment.GetEnvironmentVariable("APPDATA");
        if (string.IsNullOrEmpty(d)) return null;
        return Path.Combine(Path.Combine(d, "L4mp-Installer"), "settings.json");
    }

    static int Int(object o, int def) {
        int v;
        return o != null && int.TryParse(Convert.ToString(o, System.Globalization.CultureInfo.InvariantCulture), out v) ? v : def;
    }

    public static void Save(SavedSettings s) {
        string p = PathOf();
        if (p == null) return;
        try {
            var m = new Dictionary<string, object>();
            m["lang"] = new Util.RawNum(s.lang.ToString());
            m["game"] = s.game ?? "";
            m["reticle"] = new Util.RawNum(s.reticle.ToString());
            m["zoom"] = new Util.RawNum(s.zoom.ToString());
            m["hpCb"] = s.hpCb;
            m["distSize"] = new Util.RawNum(s.distSize.ToString());
            m["distColor"] = new Util.RawNum(s.distColor.ToString());
            var mods = new Dictionary<string, object>();
            if (s.mods != null) foreach (var kv in s.mods) mods[kv.Key] = kv.Value;
            m["mods"] = mods;
            var sb = new StringBuilder();
            Util.JsonWrite(sb, m, 0);
            sb.Append('\n');
            Directory.CreateDirectory(Path.GetDirectoryName(p));
            File.WriteAllText(p, sb.ToString(), new UTF8Encoding(false));
        } catch (Exception) { }
    }

    public static SavedSettings Load() {
        string p = PathOf();
        if (p == null || !File.Exists(p)) return null;
        try {
            var m = Util.JsonParse(File.ReadAllText(p)) as Dictionary<string, object>;
            if (m == null) return null;
            var s = new SavedSettings();
            s.lang = Int(m.ContainsKey("lang") ? m["lang"] : null, -1);
            if (s.lang < 0 || s.lang >= Data.LangNames.Length) return null;
            s.game = m.ContainsKey("game") ? m["game"] as string : null;
            s.reticle = Int(m.ContainsKey("reticle") ? m["reticle"] : null, 1);
            s.zoom = Int(m.ContainsKey("zoom") ? m["zoom"] : null, 200);
            s.hpCb = !m.ContainsKey("hpCb") || !(m["hpCb"] is bool) || (bool)m["hpCb"];
            s.distSize = Int(m.ContainsKey("distSize") ? m["distSize"] : null, 14);
            long dc;
            s.distColor = m.ContainsKey("distColor") && long.TryParse(Convert.ToString(m["distColor"]), out dc) ? dc : 0xC0C0C0;
            s.mods = new Dictionary<string, bool>();
            var mm = m.ContainsKey("mods") ? m["mods"] as Dictionary<string, object> : null;
            if (mm != null) foreach (var kv in mm) if (kv.Value is bool) s.mods[kv.Key] = (bool)kv.Value;
            return s;
        } catch (Exception) { return null; }
    }
}
}
