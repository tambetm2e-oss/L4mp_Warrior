using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;

namespace L4mpInstaller {

public class Plan {
    public string Game;
    public Dictionary<string, bool> On = new Dictionary<string, bool>();
    public int Reticle;      // 1 = BRS
    public int Zoom;
    public bool HpCb;
    public int DistSize;
    public uint DistColor;   // GDI COLORREF 0x00BBGGRR
}

// The payload (wotmods, swf, results theme files) lives in the "payload" folder next to the installer exe.
public static class Payload {
    static string root;

    public static string Root {
        get {
            if (root == null) {
                string dir = AppContext.BaseDirectory;
                try {
                    string exe = Environment.ProcessPath;
                    if (!string.IsNullOrEmpty(exe)) dir = Path.GetDirectoryName(exe);
                } catch (Exception) { }
                root = Path.Combine(dir, "payload");
            }
            return root;
        }
    }

    public static bool Exists() { return Directory.Exists(Root); }

    static string Full(string name) {
        return Path.Combine(Root, name.Replace('/', Path.DirectorySeparatorChar));
    }

    public static byte[] Get(string name) {
        string f = Full(name);
        if (!File.Exists(f)) throw new Exception("payload file missing: " + name + " (keep the payload folder next to the installer)");
        return File.ReadAllBytes(f);
    }

    public static byte[] TryGet(string name) {
        string f = Full(name);
        return File.Exists(f) ? File.ReadAllBytes(f) : null;
    }

    // Finds the one wotmod of a module in payload\mods, whatever its version number is
    // ("l4mp.armor" finds l4mp.armor_0.1.7.wotmod). variant is "cb" or "std" for the HP bars, otherwise null.
    // To update a module: put the new file into payload\mods, delete the old one, build again.
    public static string FindMod(string baseName, string variant) {
        string dir = Full("mods");
        string pat = "^" + Regex.Escape(baseName) + @"_\d[0-9.]*" + (variant == null ? "" : Regex.Escape("." + variant)) + @"\.wotmod$";
        var found = new List<string>();
        if (Directory.Exists(dir)) {
            foreach (string f in Directory.GetFiles(dir)) {
                string n = Path.GetFileName(f);
                if (Regex.IsMatch(n, pat)) found.Add(n);
            }
        }
        if (found.Count == 0) throw new Exception("payload file missing: mods/" + baseName + "_<version>" + (variant == null ? "" : "." + variant) + ".wotmod (keep the payload folder next to the installer)");
        if (found.Count > 1) throw new Exception("more than one file for " + baseName + " in payload\\mods: " + string.Join(", ", found.ToArray()) + " (keep only one)");
        return found[0];
    }

    public static string FindMod(string baseName) { return FindMod(baseName, null); }
}

public class Inst {
    public Plan P;
    public Action<string> Log;
    string ver;

    public Inst(Plan p, Action<string> log) { P = p; Log = log; }

    static Dictionary<string, string[]> ModFiles = new Dictionary<string, string[]> {
        { "hits", new string[] { "l4mp.hits_viewer", "l4mp.hits_recorder", "l4mp.hits_extra" } },
        { "hp", new string[] { "@hp" } },
        { "distance", new string[] { "l4mp.distance", "l4mp.overhead_distance" } },
        { "armor", new string[] { "l4mp.armor" } },
        { "moe", new string[] { "l4mp.moe_battle", "l4mp.moe_garage" } },
        { "equipment", new string[] { "l4mp.equipment", "l4mp.eqtrophy" } },
        { "clock", new string[] { "l4mp.clock" } },
        { "spot_logo", new string[] { "l4mp.spot_logo" } },
        { "ping", new string[] { "l4mp.ping" } },
        { "missions", new string[] { "l4mp.missions" } },
        { "reticle_limit", new string[] { "l4mp.reticle_limit" } },
        { "pet", new string[] { "l4mp.rewards" } },
        { "clan", new string[] { "l4mp.rewards" } },
        { "crew", new string[] { "l4mp.crew_book_claim" } },
        { "ratings", new string[] { "l4mp.battle_ratings", "l4mp.ratings_guard" } },
        { "win_rate", new string[] { "l4mp.win_rate" } },
        { "high_caliber", new string[] { "l4mp.high_caliber" } },
        { "zoom", new string[] { "@zoom" } },
        { "minimap", new string[] { "l4mp.minimap_grid" } },
        { "advent", new string[] { "l4mp.advent_claim" } },
        { "platoon", new string[] { "l4mp.platoon_pin" } },
        { "settings", new string[] { "l4mp.settings" } },
        { "ring", new string[] { "l4mp.ring" } },
        { "menutop", new string[] { "l4mp.menutop" } },
        { "reserves", new string[] { "l4mp.reserves" } },
    };

    // config file needed by module id
    static Dictionary<string, string[]> ModCfg = new Dictionary<string, string[]> {
        { "hits", new string[] { "hits_recorder.json" } },
        { "armor", new string[] { "armor.json" } },
        { "equipment", new string[] { "equipment.json" } },
        { "reticle_limit", new string[] { "reticle_limit.json" } },
        { "high_caliber", new string[] { "high_caliber.json" } },
        { "ratings", new string[] { "ratings.json" } },
        { "win_rate", new string[] { "win_rate.json" } },
    };

    // the mandatory L4mp garage logo; replaces every older garage_logo_* file
    const string ResultsRes = "gui/gameface/_dist/production/mono/post_battle/random/bundle.js";

    void Say(string s) { Log(s); }
    bool On(string id) { bool v; return P.On.TryGetValue(id, out v) && v; }
    string Abs(string rel) { return Path.Combine(P.Game, rel.Replace('/', Path.DirectorySeparatorChar)); }

    // ---- file helpers (no backup copies are made) ----
    void RemoveOld(string rel) {
        string f = Abs(rel);
        File.SetAttributes(f, FileAttributes.Normal);
        File.Delete(f);
    }

    // Writes data to rel (relative to the game folder). Identical file: untouched. Different: replaced.
    void Put(string rel, byte[] data) {
        string dst = Abs(rel);
        if (File.Exists(dst)) {
            byte[] old = File.ReadAllBytes(dst);
            if (Util.BytesEqual(old, data)) return;
        }
        Directory.CreateDirectory(Path.GetDirectoryName(dst));
        string tmp = dst + ".l4mp-tmp";
        File.WriteAllBytes(tmp, data);
        if (File.Exists(dst)) {
            File.SetAttributes(dst, FileAttributes.Normal);
            File.Delete(dst);
        }
        File.Move(tmp, dst);
    }

    void PutIfMissing(string rel, byte[] data) {
        string dst = Abs(rel);
        FileInfo fi = new FileInfo(dst);
        if (fi.Exists && fi.Length > 2) return;
        try {
            Directory.CreateDirectory(Path.GetDirectoryName(dst));
            File.WriteAllBytes(dst, data);
        } catch (Exception) { }
    }

    static byte[] Utf8(string s) { return new UTF8Encoding(false).GetBytes(s); }

    // ---- game checks ----
    public static bool GameRunning() {
        return Process.GetProcessesByName("WorldOfTanks").Length > 0;
    }

    static void GameVersion(string game, out string ver, out string realm) {
        string s;
        try { s = File.ReadAllText(Path.Combine(game, "version.xml")); } catch (Exception) { throw new Exception("version.xml"); }
        Match m = Regex.Match(s, @"v\.(\d+\.\d+\.\d+\.\d+)");
        if (!m.Success) throw new Exception("version");
        ver = m.Groups[1].Value;
        realm = "";
        Match r = Regex.Match(s, @"<realm>\s*([A-Za-z]+)\s*</realm>");
        if (r.Success) realm = r.Groups[1].Value;
    }

    // ---- generated / patched payloads ----
    static byte[] ZoomWotmod(int max) {
        byte[] src = Payload.Get("mods/" + Payload.FindMod("l4mp.zoom_out"));
        var items = new List<Util.ZipItem>();
        using (var ms = new MemoryStream(src))
        using (var za = new ZipArchive(ms, ZipArchiveMode.Read)) {
            foreach (ZipArchiveEntry e in za.Entries) {
                byte[] b;
                using (Stream s = e.Open()) b = Util.ReadAll(s);
                if (e.FullName == "res/mods/l4mp_zoom_out.xml")
                    b = Utf8("<root><maximum>" + max.ToString(System.Globalization.CultureInfo.InvariantCulture) + "</maximum></root>");
                var it = new Util.ZipItem();
                it.Name = e.FullName;
                it.Data = b;
                items.Add(it);
            }
        }
        return Util.WriteStoredZip(items);
    }

    // distance marker swf: size and colour patched into the TextFormat constants of the L4mp label
    static byte[] DistSwf(string path, int size, uint colorref) {
        byte[] src = Payload.Get(path);
        if (src.Length < 8 || src[0] != (byte)'C' || src[1] != (byte)'W' || src[2] != (byte)'S') throw new Exception("swf format");
        byte[] body = Util.ZlibDecompress(src, 8);
        byte[] colOld = new byte[] { 0xc0, 0x81, 0x83, 0x06 };          // 0xC0C0C0 as s32
        byte[] sizeOld = new byte[] { 0x24, 0x0e, 0x2d, 0x5c, 0x26 };
        if (Util.Count(body, colOld) != 1 || Util.Count(body, sizeOld) != 1) throw new Exception("Unexpected distance marker template.");
        uint r = colorref & 255, g = (colorref >> 8) & 255, b = (colorref >> 16) & 255;
        uint c = (r << 16) | (g << 8) | b;
        // fixed four-byte varint (padded, always valid)
        byte[] nc = new byte[] { (byte)((c & 0x7f) | 0x80), (byte)(((c >> 7) & 0x7f) | 0x80), (byte)(((c >> 14) & 0x7f) | 0x80), (byte)((c >> 21) & 0x7f) };
        if (size < 8) size = 8;
        if (size > 100) size = 100;
        byte[] newSize = new byte[] { 0x24, (byte)size, 0x2d, 0x5c, 0x26 };
        int i = Util.IndexOf(body, colOld, 0);
        Buffer.BlockCopy(nc, 0, body, i, 4);
        i = Util.IndexOf(body, sizeOld, 0);
        Buffer.BlockCopy(newSize, 0, body, i, 5);
        return Util.Concat(Util.Slice(src, 0, 8), Util.ZlibCompress(body));
    }

    static bool IsL4mpMarkers(byte[] b) {
        byte[] needle = Encoding.ASCII.GetBytes("l4mpSetDistance");
        if (b.Length > 8 && b[0] == (byte)'C' && b[1] == (byte)'W' && b[2] == (byte)'S') {
            try {
                byte[] d = Util.ZlibDecompress(b, 8);
                return Util.IndexOf(d, needle, 0) >= 0;
            } catch (Exception) { return false; }
        }
        return Util.IndexOf(b, needle, 0) >= 0;
    }

    static void MergeJsonKeys(string path, Dictionary<string, object> kv, string def) {
        Dictionary<string, object> m = null;
        try {
            if (File.Exists(path)) {
                string txt = File.ReadAllText(path);
                if (txt.Trim().Length > 2) m = Util.JsonParse(txt) as Dictionary<string, object>;
            } else {
                m = Util.JsonParse(def) as Dictionary<string, object>;
            }
        } catch (Exception) { m = null; }
        if (m == null) m = new Dictionary<string, object>();
        foreach (var p in kv) m[p.Key] = p.Value;
        var sb = new StringBuilder();
        Util.JsonWrite(sb, m, 0);
        sb.Append('\n');
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        File.WriteAllBytes(path, Utf8(sb.ToString()));
    }

    // ---- results theme ----
    void ResultsTheme() {
        var kit = (Dictionary<string, object>)Util.JsonParse(Encoding.UTF8.GetString(Payload.Get("box/kit.json")));
        string anchor = Convert.ToString(kit["anchor"]);
        string wantSha = Convert.ToString(kit["source_sha256"]);
        string pk = Path.Combine(Path.Combine(P.Game, "res"), "packages");
        byte[] src = null;
        foreach (string f in Directory.GetFiles(pk, "gui*.pkg")) {
            ZipArchive z;
            try { z = ZipFile.OpenRead(f); } catch (Exception) { continue; }
            using (z) {
                foreach (ZipArchiveEntry e in z.Entries) {
                    if (e.FullName == ResultsRes) {
                        try { using (Stream s = e.Open()) src = Util.ReadAll(s); } catch (Exception) { }
                    }
                }
            }
            if (src != null) break;
        }
        if (src == null) throw new Exception("The game results bundle is missing.");
        if (!string.Equals(Util.Sha256Hex(src), wantSha, StringComparison.OrdinalIgnoreCase))
            throw new Exception("The results theme requires the tested WoT EU client build.");
        byte[] a = Utf8(anchor);
        int i = Util.IndexOf(src, a, 0);
        if (i < 0 || Util.Count(src, a) != 1) throw new Exception("Could not identify the results status card.");
        byte[] rep = Payload.Get("box/replacement.txt");
        byte[] help = Payload.Get("box/boxing.js");
        byte[] nl = Utf8("\n");
        byte[] outb = Util.Concat(Util.Slice(src, 0, i), rep, Util.Slice(src, i + a.Length, src.Length - i - a.Length), nl, help, nl);
        string dir = "res_mods/" + ver + "/" + ResultsRes.Substring(0, ResultsRes.LastIndexOf('/'));
        foreach (string o in new string[] { "win", "lose", "draw" }) {
            Put(dir + "/l4mp-boxing-" + o + ".png", Payload.Get("box/l4mp-boxing-" + o + ".png"));
        }
        Put("res_mods/" + ver + "/" + ResultsRes, outb);
    }

    // ---- main ----
    public void Run() {
        if (!File.Exists(Path.Combine(P.Game, "WorldOfTanks.exe"))) throw new Exception(Data.T("selFolder"));
        if (!Payload.Exists()) throw new Exception("The \"payload\" folder is missing. Unpack the whole zip and keep the payload folder next to the installer.");
        string realm;
        GameVersion(P.Game, out ver, out realm);
        if (ver != Data.GameVer || (realm != "" && !string.Equals(realm, "EU", StringComparison.OrdinalIgnoreCase)))
            throw new Exception(Data.T("needVer") + " " + Data.GameVer + " (found " + ver + " " + realm + ")");
        if (GameRunning()) throw new Exception(Data.T("closeGame"));
        string modsDir = "mods/" + ver + "/";

        if (On("ring") && !On("settings")) {
            P.On["settings"] = true; // colour and thickness of the ring are set in L4mp Settings
            Say("L4mp Ring: L4mp Settings");
        }
        if (On("settings") && !On("hits")) {
            P.On["hits"] = true; // the L4mp button sits in the Battle Hits footer
            Say("L4mp Settings: Battle Hits");
        }

        // wanted wotmod files
        var want = new Dictionary<string, byte[]>(StringComparer.Ordinal);
        bool any = false;
        foreach (var kv in ModFiles) {
            if (!On(kv.Key)) continue;
            any = true;
            foreach (string f in kv.Value) {
                string name;
                byte[] data;
                try {
                    if (f == "@hp") {
                        string v = P.HpCb ? "cb" : "std";
                        string hf = Payload.FindMod("l4mp.hp", v);
                        data = Payload.Get("mods/" + hf);
                        name = hf.Replace("." + v + ".wotmod", ".wotmod");
                    } else if (f == "@zoom") {
                        data = ZoomWotmod(P.Zoom);
                        name = Payload.FindMod("l4mp.zoom_out");
                    } else {
                        name = Payload.FindMod(f);
                        data = Payload.Get("mods/" + name);
                    }
                } catch (Exception e) { throw new Exception(f + ": " + e.Message); }
                want[name] = data;
            }
        }
        if (P.Reticle == 1) {
            string rsf = Payload.FindMod("l4mp.reticle_size");
            want[rsf] = Payload.Get("mods/" + rsf);
            any = true;
        }
        if (any) {
            // the L4mp logo is not a choice: it always goes with any L4mp module
            try { string lgf = Payload.FindMod("l4mp.garage_logo"); want[lgf] = Payload.Get("mods/" + lgf); }
            catch (Exception e) { throw new Exception("l4mp.garage_logo: " + e.Message); }
            Say("net.openwg.gameface_1.2.2.wotmod");
            Put(modsDir + "net.openwg/net.openwg.gameface_1.2.2.wotmod", Payload.Get("mods/net.openwg.gameface_1.2.2.wotmod"));
        }
        // clear old/unselected L4mp wotmods in this version folder
        if (Directory.Exists(Abs(modsDir))) {
            foreach (string full in Directory.GetFiles(Abs(modsDir))) {
                string n = Path.GetFileName(full);
                if (!n.StartsWith("l4mp.", StringComparison.Ordinal) || !n.EndsWith(".wotmod", StringComparison.Ordinal)) continue;
                if (want.ContainsKey(n)) continue;
                Say(Data.T("moved") + ": " + n);
                RemoveOld(modsDir + n);
            }
        }
        foreach (var kv in want) {
            Say(kv.Key);
            Put(modsDir + kv.Key, kv.Value);
        }

        // swf
        string resFlash = "res_mods/" + ver + "/gui/flash/";
        var needSwf = new Dictionary<string, bool> {
            { "battle.swf", On("hp") || On("win_rate") },
            { "battleVehicleMarkersApp.swf", On("distance") },
            { "battleCrosshairsApp.swf", On("armor") || On("reticle_limit") || P.Reticle == 1 || On("ring") },
        };
        foreach (var kv in needSwf) {
            string n = kv.Key;
            if (kv.Value) {
                byte[] d;
                try {
                    if (n == "battleVehicleMarkersApp.swf") {
                        string src = "swf/" + n;
                        if (On("settings")) src = "swf_settings/" + n;
                        d = DistSwf(src, P.DistSize, P.DistColor);
                    } else if (n == "battleCrosshairsApp.swf" && On("ring")) {
                        d = Payload.Get("swf_ring/" + n);
                    } else {
                        d = Payload.Get("swf/" + n);
                    }
                } catch (Exception e) { throw new Exception(n + ": " + e.Message); }
                Say(n);
                Put(resFlash + n, d);
            } else if (File.Exists(Abs(resFlash + n))) {
                // remove only our own earlier file
                byte[] old = File.ReadAllBytes(Abs(resFlash + n));
                byte[] own = Payload.TryGet("swf/" + n);
                byte[] ownS = Payload.TryGet("swf_settings/" + n);
                byte[] ownR = Payload.TryGet("swf_ring/" + n);
                if (Util.BytesEqual(old, own) || Util.BytesEqual(old, ownS) || Util.BytesEqual(old, ownR) ||
                    (n == "battleVehicleMarkersApp.swf" && IsL4mpMarkers(old))) {
                    Say(Data.T("moved") + ": " + n);
                    RemoveOld(resFlash + n);
                }
            }
        }

        // configs
        string cfgDir = "mods/configs/l4mp/";
        Directory.CreateDirectory(Abs(cfgDir));
        foreach (var kv in ModCfg) {
            if (!On(kv.Key)) continue;
            foreach (string f in kv.Value) PutIfMissing(cfgDir + f, Utf8(Data.DefCfg[f]));
        }
        if (On("settings")) {
            // the in-game L4mp Settings window follows the installer language (own file, settings.json is never touched)
            string[] codes = { "en", "pl", "de", "ru", "et" };
            try {
                File.WriteAllBytes(Abs(cfgDir + "language.json"), Utf8("{\"lang\": \"" + codes[Data.Lang] + "\"}"));
                Say("language.json: " + codes[Data.Lang]);
            } catch (Exception) { }
        }
        if (P.Reticle == 1) PutIfMissing(cfgDir + "reticle_size.json", Utf8(Data.DefCfg["reticle_size.json"]));
        if (On("pet") || On("clan")) {
            var kv = new Dictionary<string, object>();
            kv["enabled"] = true;
            kv["pet"] = On("pet");
            kv["clan"] = On("clan");
            MergeJsonKeys(Abs(cfgDir + "rewards.json"), kv, "{\"clan\":false,\"clanCheckSeconds\":60,\"enabled\":false,\"pet\":false}");
        }

        // fog
        string fogMan = cfgDir + "fog_manifest_" + ver + ".txt";
        string fogJson = cfgDir + "fog_manifest_" + ver + ".json";
        if (File.Exists(Abs(fogMan)) && !On("fog")) {
            int failed = 0;
            foreach (string raw in File.ReadAllText(Abs(fogMan)).Split('\n')) {
                string l = raw.Trim();
                if (l == "") continue;
                // only our own generated files: spaces/<map>/environments/<x>/environment.xml, no absolute or parent paths
                if (l.Contains("..") || l.Contains(":") || l.StartsWith("/") || l.StartsWith("\\") || !Fog.IsEnvXml(l)) {
                    Say("fog manifest: skipped unexpected path \"" + l + "\"");
                    failed++;
                    continue;
                }
                string rel = "res_mods/" + ver + "/" + l.Replace("\\", "/");
                if (File.Exists(Abs(rel))) {
                    try { RemoveOld(rel); }
                    catch (Exception e) {
                        Say("fog manifest: could not remove " + rel + ": " + e.Message);
                        failed++;
                    }
                }
            }
            // the manifests are removed only when every listed file was handled, so a later run can retry
            if (failed == 0) {
                try { File.Delete(Abs(fogMan)); } catch (Exception) { }
                try { File.Delete(Abs(fogJson)); } catch (Exception) { }
            } else {
                Say("fog manifest kept (" + failed + " problems)");
            }
        }
        if (On("fog")) {
            Say(Data.T("fogBuild"));
            var guarded = new List<string>();
            List<FogEntry> done = Fog.Build(P.Game, delegate (string rel, byte[] data) {
                Put("res_mods/" + ver + "/" + rel, data);
                return true;
            }, guarded);
            var paths = new List<string>();
            foreach (var d in done) paths.Add(d.Path);
            File.WriteAllBytes(Abs(fogMan), Utf8(string.Join("\n", paths.ToArray())));
            var sb = new StringBuilder();
            sb.Append("{\n");
            sb.Append("  \"files_written\": [");
            for (int i = 0; i < done.Count; i++) {
                sb.Append(i == 0 ? "\n" : ",\n");
                sb.Append("    {\n");
                sb.Append("      \"path\": ").Append(Util.JsonString(done[i].Path)).Append(",\n");
                sb.Append("      \"original_sha256\": ").Append(Util.JsonString(done[i].OriginalSha256)).Append(",\n");
                sb.Append("      \"patched_sha256\": ").Append(Util.JsonString(done[i].PatchedSha256)).Append("\n");
                sb.Append("    }");
            }
            sb.Append(done.Count > 0 ? "\n  ],\n" : "],\n");
            sb.Append("  \"game_version\": ").Append(Util.JsonString(ver)).Append(",\n");
            sb.Append("  \"changed_value\": ").Append(Util.JsonString("Fog/deferred, simplifiedDeferred and forward startDistance raised to 565 m (Fog/enable stays true); no other value is changed")).Append(",\n");
            sb.Append("  \"left_unchanged_fog_is_game_rule\": [");
            for (int i = 0; i < guarded.Count; i++) {
                sb.Append(i == 0 ? "\n    " : ",\n    ");
                sb.Append(Util.JsonString(guarded[i]));
            }
            sb.Append(guarded.Count > 0 ? "\n  ]\n" : "]\n");
            sb.Append("}");
            try { File.WriteAllBytes(Abs(fogJson), Utf8(sb.ToString())); } catch (Exception) { }
            Say(Data.T("fogDone") + ": " + done.Count);
        }

        // results theme
        if (On("results")) {
            try {
                ResultsTheme();
                Say(Data.T("themeOk"));
            } catch (Exception e) {
                Say(Data.T("themeSkip") + ": " + e.Message);
            }
        }
    }
}
}
