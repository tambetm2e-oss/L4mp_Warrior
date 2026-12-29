using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;

namespace L4mpInstaller {

// Small helpers: byte search, hashes, zip (STORED) writer, zlib wrapper, JSON text writer.
public static class Util {
    public static string Sha256Hex(byte[] b) {
        using (var h = System.Security.Cryptography.SHA256.Create()) {
            byte[] d = h.ComputeHash(b);
            var sb = new StringBuilder(d.Length * 2);
            foreach (byte x in d) sb.Append(x.ToString("x2"));
            return sb.ToString();
        }
    }

    public static bool BytesEqual(byte[] a, byte[] b) {
        if (a == null || b == null) return false;
        if (a.Length != b.Length) return false;
        for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
        return true;
    }

    public static int IndexOf(byte[] hay, byte[] needle, int start) {
        if (needle.Length == 0) return start;
        for (int i = start; i + needle.Length <= hay.Length; i++) {
            if (hay[i] != needle[0]) continue;
            bool ok = true;
            for (int j = 1; j < needle.Length; j++) {
                if (hay[i + j] != needle[j]) { ok = false; break; }
            }
            if (ok) return i;
        }
        return -1;
    }

    public static int Count(byte[] hay, byte[] needle) {
        int n = 0, i = 0;
        while ((i = IndexOf(hay, needle, i)) >= 0) { n++; i += needle.Length; }
        return n;
    }

    public static byte[] Concat(params byte[][] parts) {
        int len = 0;
        foreach (var p in parts) len += p.Length;
        var o = new byte[len];
        int k = 0;
        foreach (var p in parts) { Buffer.BlockCopy(p, 0, o, k, p.Length); k += p.Length; }
        return o;
    }

    public static byte[] Slice(byte[] b, int start, int len) {
        var o = new byte[len];
        Buffer.BlockCopy(b, start, o, 0, len);
        return o;
    }

    public static byte[] ReadAll(Stream s) {
        using (var ms = new MemoryStream()) {
            s.CopyTo(ms);
            return ms.ToArray();
        }
    }

    // ---- CRC32 / Adler32 ----
    static uint[] crcTable;
    public static uint Crc32(byte[] data) {
        if (crcTable == null) {
            var t = new uint[256];
            for (uint n = 0; n < 256; n++) {
                uint c = n;
                for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1;
                t[n] = c;
            }
            crcTable = t;
        }
        uint crc = 0xFFFFFFFFu;
        foreach (byte b in data) crc = crcTable[(crc ^ b) & 0xFF] ^ (crc >> 8);
        return crc ^ 0xFFFFFFFFu;
    }

    public static uint Adler32(byte[] data) {
        uint a = 1, b = 0;
        foreach (byte x in data) {
            a = (a + x) % 65521;
            b = (b + a) % 65521;
        }
        return (b << 16) | a;
    }

    // ---- zlib (RFC 1950) on top of DeflateStream ----
    public static byte[] ZlibDecompress(byte[] src, int offset) {
        // skip the two zlib header bytes; the adler32 trailer after the deflate data is ignored
        using (var ms = new MemoryStream(src, offset + 2, src.Length - offset - 2))
        using (var ds = new DeflateStream(ms, CompressionMode.Decompress)) {
            return ReadAll(ds);
        }
    }

    public static byte[] ZlibCompress(byte[] data) {
        using (var ms = new MemoryStream()) {
            ms.WriteByte(0x78);
            ms.WriteByte(0xDA);
            using (var ds = new DeflateStream(ms, CompressionMode.Compress, true)) {
                ds.Write(data, 0, data.Length);
            }
            uint ad = Adler32(data);
            ms.WriteByte((byte)(ad >> 24));
            ms.WriteByte((byte)(ad >> 16));
            ms.WriteByte((byte)(ad >> 8));
            ms.WriteByte((byte)ad);
            return ms.ToArray();
        }
    }

    // ---- zip writer: STORED entries only (WoT reads .wotmod files only when they are not compressed) ----
    public class ZipItem {
        public string Name;
        public byte[] Data;
    }

    static bool Ascii(string n) { foreach (char c in n) if (c > 127) return false; return true; }
    static void W16(Stream s, int v) { s.WriteByte((byte)v); s.WriteByte((byte)(v >> 8)); }
    static void W32(Stream s, uint v) { W16(s, (int)(v & 0xFFFF)); W16(s, (int)(v >> 16)); }

    public static byte[] WriteStoredZip(List<ZipItem> items) {
        using (var ms = new MemoryStream()) {
            var offsets = new List<uint>();
            var crcs = new List<uint>();
            foreach (var it in items) {
                offsets.Add((uint)ms.Position);
                uint crc = Crc32(it.Data);
                crcs.Add(crc);
                byte[] name = Encoding.UTF8.GetBytes(it.Name);
                W32(ms, 0x04034b50u);
                W16(ms, 20);          // version needed
                W16(ms, Ascii(it.Name) ? 0 : 0x0800);      // flags: UTF-8 names only when needed
                W16(ms, 0);           // method 0 = stored
                W16(ms, 0);           // dos time
                W16(ms, 0x0021);      // dos date 1980-01-01
                W32(ms, crc);
                W32(ms, (uint)it.Data.Length);
                W32(ms, (uint)it.Data.Length);
                W16(ms, name.Length);
                W16(ms, 0);
                ms.Write(name, 0, name.Length);
                ms.Write(it.Data, 0, it.Data.Length);
            }
            uint cdStart = (uint)ms.Position;
            for (int i = 0; i < items.Count; i++) {
                var it = items[i];
                byte[] name = Encoding.UTF8.GetBytes(it.Name);
                W32(ms, 0x02014b50u);
                W16(ms, 20);          // version made by
                W16(ms, 20);          // version needed
                W16(ms, Ascii(it.Name) ? 0 : 0x0800);
                W16(ms, 0);
                W16(ms, 0);
                W16(ms, 0x0021);
                W32(ms, crcs[i]);
                W32(ms, (uint)it.Data.Length);
                W32(ms, (uint)it.Data.Length);
                W16(ms, name.Length);
                W16(ms, 0);           // extra
                W16(ms, 0);           // comment
                W16(ms, 0);           // disk
                W16(ms, 0);           // internal attrs
                W32(ms, 0);           // external attrs
                W32(ms, offsets[i]);
                ms.Write(name, 0, name.Length);
            }
            uint cdEnd = (uint)ms.Position;
            W32(ms, 0x06054b50u);
            W16(ms, 0); W16(ms, 0);
            W16(ms, items.Count); W16(ms, items.Count);
            W32(ms, cdEnd - cdStart);
            W32(ms, cdStart);
            W16(ms, 0);
            return ms.ToArray();
        }
    }

    // ---- JSON text ----
    public static string JsonString(string s) {
        var sb = new StringBuilder("\"");
        foreach (char c in s) {
            switch (c) {
                case '"': sb.Append("\\\""); break;
                case '\\': sb.Append("\\\\"); break;
                case '\n': sb.Append("\\n"); break;
                case '\r': sb.Append("\\r"); break;
                case '\t': sb.Append("\\t"); break;
                default:
                    if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4"));
                    else sb.Append(c);
                    break;
            }
        }
        return sb.Append('"').ToString();
    }

    // Writes a parsed JSON value (Dictionary / ArrayList / object[] / string / bool / number / null) with 2-space indent and sorted keys.
    public static void JsonWrite(StringBuilder sb, object v, int ind) {
        string pad = new string(' ', ind * 2);
        string pad2 = new string(' ', ind * 2 + 2);
        if (v == null) { sb.Append("null"); return; }
        if (v is bool) { sb.Append(((bool)v) ? "true" : "false"); return; }
        if (v is string) { sb.Append(JsonString((string)v)); return; }
        var dict = v as System.Collections.IDictionary;
        if (dict != null) {
            var keys = new List<string>();
            foreach (var k in dict.Keys) keys.Add(Convert.ToString(k));
            keys.Sort(StringComparer.Ordinal);
            if (keys.Count == 0) { sb.Append("{}"); return; }
            sb.Append("{\n");
            for (int i = 0; i < keys.Count; i++) {
                sb.Append(pad2).Append(JsonString(keys[i])).Append(": ");
                JsonWrite(sb, dict[keys[i]], ind + 1);
                sb.Append(i + 1 < keys.Count ? ",\n" : "\n");
            }
            sb.Append(pad).Append("}");
            return;
        }
        var list = v as System.Collections.IList;
        if (list != null) {
            if (list.Count == 0) { sb.Append("[]"); return; }
            sb.Append("[\n");
            for (int i = 0; i < list.Count; i++) {
                sb.Append(pad2);
                JsonWrite(sb, list[i], ind + 1);
                sb.Append(i + 1 < list.Count ? ",\n" : "\n");
            }
            sb.Append(pad).Append("]");
            return;
        }
        sb.Append(Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture));
    }

    // ---- JSON parsing (own, small): objects -> Dictionary<string,object>, arrays -> List<object>, numbers keep their text ----
    public sealed class RawNum {
        public string Text;
        public RawNum(string t) { Text = t; }
        public override string ToString() { return Text; }
    }

    public static object JsonParse(string text) {
        int i = 0;
        object v = JsonValue(text, ref i);
        JsonWs(text, ref i);
        if (i != text.Length) throw new FormatException("JSON: extra data");
        return v;
    }

    static void JsonWs(string t, ref int i) {
        while (i < t.Length && (t[i] == ' ' || t[i] == '\t' || t[i] == '\r' || t[i] == '\n' || t[i] == '\uFEFF')) i++;
    }

    static object JsonValue(string t, ref int i) {
        JsonWs(t, ref i);
        if (i >= t.Length) throw new FormatException("JSON: unexpected end");
        char c = t[i];
        if (c == '{') {
            i++;
            var d = new Dictionary<string, object>();
            JsonWs(t, ref i);
            if (i < t.Length && t[i] == '}') { i++; return d; }
            while (true) {
                JsonWs(t, ref i);
                if (i >= t.Length || t[i] != '"') throw new FormatException("JSON: key expected");
                string k = JsonStr(t, ref i);
                JsonWs(t, ref i);
                if (i >= t.Length || t[i] != ':') throw new FormatException("JSON: ':' expected");
                i++;
                d[k] = JsonValue(t, ref i);
                JsonWs(t, ref i);
                if (i < t.Length && t[i] == ',') { i++; continue; }
                if (i < t.Length && t[i] == '}') { i++; return d; }
                throw new FormatException("JSON: ',' or '}' expected");
            }
        }
        if (c == '[') {
            i++;
            var l = new List<object>();
            JsonWs(t, ref i);
            if (i < t.Length && t[i] == ']') { i++; return l; }
            while (true) {
                l.Add(JsonValue(t, ref i));
                JsonWs(t, ref i);
                if (i < t.Length && t[i] == ',') { i++; continue; }
                if (i < t.Length && t[i] == ']') { i++; return l; }
                throw new FormatException("JSON: ',' or ']' expected");
            }
        }
        if (c == '"') return JsonStr(t, ref i);
        if (string.CompareOrdinal(t, i, "true", 0, 4) == 0) { i += 4; return true; }
        if (string.CompareOrdinal(t, i, "false", 0, 5) == 0) { i += 5; return false; }
        if (string.CompareOrdinal(t, i, "null", 0, 4) == 0) { i += 4; return null; }
        int st = i;
        while (i < t.Length && "+-0123456789.eE".IndexOf(t[i]) >= 0) i++;
        if (i == st) throw new FormatException("JSON: unexpected character");
        return new RawNum(t.Substring(st, i - st));
    }

    static string JsonStr(string t, ref int i) {
        i++; // opening quote
        var sb = new StringBuilder();
        while (true) {
            if (i >= t.Length) throw new FormatException("JSON: unterminated string");
            char c = t[i++];
            if (c == '"') return sb.ToString();
            if (c != '\\') { sb.Append(c); continue; }
            if (i >= t.Length) throw new FormatException("JSON: bad escape");
            char e = t[i++];
            switch (e) {
                case '"': sb.Append('"'); break;
                case '\\': sb.Append('\\'); break;
                case '/': sb.Append('/'); break;
                case 'b': sb.Append('\b'); break;
                case 'f': sb.Append('\f'); break;
                case 'n': sb.Append('\n'); break;
                case 'r': sb.Append('\r'); break;
                case 't': sb.Append('\t'); break;
                case 'u':
                    if (i + 4 > t.Length) throw new FormatException("JSON: bad \\u escape");
                    sb.Append((char)Convert.ToInt32(t.Substring(i, 4), 16));
                    i += 4;
                    break;
                default: throw new FormatException("JSON: bad escape");
            }
        }
    }
}
}
