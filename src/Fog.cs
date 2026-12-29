using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;

namespace L4mpInstaller {

// Reader/writer for Wargaming packed XML (own code), port of fog.go.
public class PEl {
    public uint Typ;
    public byte[] Data = new byte[0];
    public List<PKid> Kids = new List<PKid>();
    public bool Sec;
}
public class PKid {
    public int Name;
    public PEl El;
    public PKid(int n, PEl e) { Name = n; El = e; }
}

public class FogEntry {
    public string Path;
    public string OriginalSha256;
    public string PatchedSha256;
}

public static class Fog {
    static readonly byte[] Magic = { 0x45, 0x4e, 0xa1, 0x62 };
    const double FogStartMetres = 565.0;

    static int U16(byte[] d, int p) { return d[p] | (d[p + 1] << 8); }
    static uint U32(byte[] d, int p) { return (uint)(d[p] | (d[p + 1] << 8) | (d[p + 2] << 16) | (d[p + 3] << 24)); }

    static bool HasMagic(byte[] d) {
        if (d.Length < 4) return false;
        for (int i = 0; i < 4; i++) if (d[i] != Magic[i]) return false;
        return true;
    }

    // returns the element; p is advanced past it (end position in 'end')
    static PEl ParseEl(byte[] d, int p, out int end) {
        end = 0;
        if (p + 6 > d.Length) throw new Exception("short");
        int n = U16(d, p);
        uint own = U32(d, p + 2);
        p += 6;
        if (p + 6 * n > d.Length) throw new Exception("short descs");
        var ni = new int[n];
        var dd = new uint[n];
        for (int i = 0; i < n; i++) {
            ni[i] = U16(d, p);
            dd[i] = U32(d, p + 2);
            p += 6;
        }
        int ownEnd = (int)(own & 0x0fffffffu);
        int bas = p;
        if (bas + ownEnd > d.Length) throw new Exception("own data");
        var el = new PEl();
        el.Typ = own >> 28;
        el.Data = Util.Slice(d, bas, ownEnd);
        el.Sec = true;
        int prev = ownEnd;
        for (int i = 0; i < n; i++) {
            int e = (int)(dd[i] & 0x0fffffffu);
            uint typ = dd[i] >> 28;
            if (e < prev || bas + e > d.Length) throw new Exception("child bounds");
            byte[] raw = Util.Slice(d, bas + prev, e - prev);
            prev = e;
            PEl ch;
            if (typ == 0) {
                int dummy;
                ch = ParseEl(raw, 0, out dummy);
            } else {
                ch = new PEl();
                ch.Typ = typ;
                ch.Data = raw;
            }
            el.Kids.Add(new PKid(ni[i], ch));
        }
        end = bas + prev;
        return el;
    }

    static List<byte[]> Parse(byte[] d, out PEl root) {
        root = null;
        if (d.Length < 6 || !HasMagic(d)) throw new Exception("not packed");
        int p = 5;
        var names = new List<byte[]>();
        while (true) {
            int e = -1;
            for (int i = p; i < d.Length; i++) { if (d[i] == 0) { e = i - p; break; } }
            if (e < 0) throw new Exception("dict");
            byte[] s = Util.Slice(d, p, e);
            p += e + 1;
            if (s.Length == 0) break;
            names.Add(s);
        }
        int end;
        root = ParseEl(d, p, out end);
        return names;
    }

    static byte[] SerEl(PEl el) {
        var body = new List<byte>(el.Data);
        var niList = new List<int>();
        var ddList = new List<uint>();
        foreach (var k in el.Kids) {
            byte[] raw;
            uint t = 0;
            if (k.El.Sec) {
                raw = SerEl(k.El);
            } else {
                raw = k.El.Data;
                t = k.El.Typ;
            }
            body.AddRange(raw);
            niList.Add(k.Name);
            ddList.Add((uint)body.Count | (t << 28));
        }
        var outb = new List<byte>();
        outb.Add((byte)ddList.Count);
        outb.Add((byte)(ddList.Count >> 8));
        uint ownv = (uint)el.Data.Length | (el.Typ << 28);
        outb.Add((byte)ownv); outb.Add((byte)(ownv >> 8)); outb.Add((byte)(ownv >> 16)); outb.Add((byte)(ownv >> 24));
        for (int i = 0; i < ddList.Count; i++) {
            outb.Add((byte)niList[i]); outb.Add((byte)(niList[i] >> 8));
            uint v = ddList[i];
            outb.Add((byte)v); outb.Add((byte)(v >> 8)); outb.Add((byte)(v >> 16)); outb.Add((byte)(v >> 24));
        }
        outb.AddRange(body);
        return outb.ToArray();
    }

    static byte[] Serialize(List<byte[]> names, PEl root) {
        var o = new List<byte>(Magic);
        o.Add(0);
        foreach (var n in names) { o.AddRange(n); o.Add(0); }
        o.Add(0);
        o.AddRange(SerEl(root));
        return o.ToArray();
    }

    static PEl Kid(List<byte[]> names, PEl el, string name) {
        if (el == null) return null;
        foreach (var k in el.Kids) {
            if (Encoding.UTF8.GetString(names[k.Name]) == name) return k.El;
        }
        return null;
    }

    // A missing child is false. A child that is not a plain bool is treated as true, so the map is left alone when unsure.
    static bool FlagOn(List<byte[]> names, PEl el, string name) {
        PEl k = Kid(names, el, name);
        if (k == null) return false;
        if (k.Typ != 4 || k.Sec || k.Data.Length > 1) return true;
        return k.Data.Length == 1;
    }

    // true when the map itself uses fog/visibility as a game rule; such maps are never changed
    static bool GameplayFog(List<byte[]> names, PEl root) {
        PEl vf = Kid(names, root, "VolumetricFog");
        if (vf != null && FlagOn(names, vf, "enableGameplay")) return true;
        PEl vt = Kid(names, root, "VisibilityTunnel");
        if (vt != null && FlagOn(names, vt, "shouldOverrideSettings")) return true;
        return false;
    }

    // moves Fog/<layer>/startDistance to at least FogStartMetres; true when anything changed
    static bool StartFar(List<byte[]> names, PEl fog) {
        bool changed = false;
        foreach (string layer in new string[] { "deferred", "simplifiedDeferred", "forward" }) {
            PEl sd = Kid(names, Kid(names, fog, layer), "startDistance");
            if (sd == null || sd.Typ != 3 || sd.Data.Length != 4) continue;
            float cur = BitConverter.ToSingle(sd.Data, 0);
            if (cur >= (float)FogStartMetres) continue;
            byte[] nb = BitConverter.GetBytes((float)FogStartMetres);
            Buffer.BlockCopy(nb, 0, sd.Data, 0, 4);
            changed = true;
        }
        return changed;
    }

    // returns the patched file (null when there is nothing to change); guarded = true when fog is part of the map's game rules
    public static byte[] Patch(byte[] data, out bool guarded) {
        guarded = false;
        if (data.Length < 4 || !HasMagic(data)) return null;
        PEl root;
        List<byte[]> names;
        try { names = Parse(data, out root); } catch (Exception) { return null; }
        PEl fog = Kid(names, root, "Fog");
        if (fog == null) return null;
        foreach (var k in fog.Kids) {
            if (Encoding.UTF8.GetString(names[k.Name]) == "enable" && k.El.Typ == 4) {
                if (k.El.Data.Length == 0) return null;
                if (GameplayFog(names, root)) { guarded = true; return null; }
                if (!StartFar(names, fog)) return null;
                return Serialize(names, root);
            }
        }
        return null;
    }

    public static bool IsEnvXml(string n) {
        string l = n.Replace("\\", "/");
        return l.StartsWith("spaces/", StringComparison.Ordinal) && l.EndsWith("/environment.xml", StringComparison.Ordinal) && l.Contains("/environments/");
    }

    // writes patched environment files through 'write'; returns the entries written
    public static List<FogEntry> Build(string game, Func<string, byte[], bool> write, List<string> guarded) {
        string pk = Path.Combine(Path.Combine(game, "res"), "packages");
        var names = new List<string>();
        foreach (string f in Directory.GetFiles(pk, "*.pkg")) {
            string n = Path.GetFileName(f);
            if (n.Length > 0 && n[0] >= '0' && n[0] <= '9') names.Add(n);
        }
        names.Sort(StringComparer.Ordinal);
        var done = new List<FogEntry>();
        foreach (string n in names) {
            ZipArchive z;
            try { z = ZipFile.OpenRead(Path.Combine(pk, n)); } catch (Exception) { continue; }
            using (z) {
                foreach (ZipArchiveEntry f in z.Entries) {
                    if (!IsEnvXml(f.FullName)) continue;
                    byte[] b;
                    try {
                        using (Stream rc = f.Open()) b = Util.ReadAll(rc);
                    } catch (Exception) { continue; }
                    string origSha = Util.Sha256Hex(b);
                    bool g;
                    byte[] outb = Patch(b, out g);
                    string rel = f.FullName.Replace("\\", "/");
                    if (g) { guarded.Add(rel); continue; }
                    if (outb != null) {
                        write(rel, outb);
                        var e = new FogEntry();
                        e.Path = rel; e.OriginalSha256 = origSha; e.PatchedSha256 = Util.Sha256Hex(outb);
                        done.Add(e);
                    }
                }
            }
        }
        return done;
    }
}
}
