package main

import (
	"archive/zip"
	"bytes"
	"compress/zlib"
	"crypto/sha256"
	"embed"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

//go:embed payload
var payload embed.FS

type Plan struct {
	Game      string
	On        map[string]bool
	Reticle   int // 1 = BRS
	Zoom      int
	HpCb      bool
	DistSize  int
	DistColor uint32 // GDI COLORREF 0x00BBGGRR
}

type Inst struct {
	Plan
	ver    string
	backup string
	log    func(string)
	nBk    int
}

func b2i(b bool) int {
	if b {
		return 1
	}
	return 0
}

// module -> payload wotmods
var modFiles = map[string][]string{
	"hits":          {"l4mp.hits_viewer_1.0.164.14", "l4mp.hits_recorder_0.1.6", "l4mp.hits_extra_0.1.5"},
	"hp":            {"@hp"},
	"distance":      {"l4mp.distance_0.1.6", "l4mp.overhead_distance_0.3.0"},
	"armor":         {"l4mp.armor_0.1.7"},
	"moe":           {"l4mp.moe_battle_0.1.22", "l4mp.moe_garage_0.1.47"},
	"equipment":     {"l4mp.equipment_0.4.8", "l4mp.eqtrophy_0.1.1"},
	"clock":         {"l4mp.clock_0.1.3"},
	"spot_logo":     {"l4mp.spot_logo_0.1.12"},
	"ping":          {"l4mp.ping_0.1.5"},
	"missions":      {"l4mp.missions_0.3.3"},
	"reticle_limit": {"l4mp.reticle_limit_0.1.0"},
	"pet":           {"l4mp.rewards_0.1.2"},
	"clan":          {"l4mp.rewards_0.1.2"},
	"crew":          {"l4mp.crew_book_claim_0.1.0"},
	"ratings":       {"l4mp.battle_ratings_0.4.8", "l4mp.ratings_guard_0.4.9"},
	"win_rate":      {"l4mp.win_rate_0.2.6"},
	"high_caliber":  {"l4mp.high_caliber_0.1.17"},
	"zoom":          {"@zoom"},
	"minimap":       {"l4mp.minimap_grid_0.2.1"},
	"advent":        {"l4mp.advent_claim_0.1.2"},
	"platoon":       {"l4mp.platoon_pin_0.2.7"},
	"settings":      {"l4mp.settings_1.2.1"},
	"ring":          {"l4mp.ring_0.2.0"},
	"menutop":       {"l4mp.menutop_0.1.32"},
	"reserves":      {"l4mp.reserves_0.5.11"},
}

var defCfg = map[string]string{
	"armor.json":         "{\n  \"effective\": true,\n  \"enabled\": true,\n  \"x\": 65,\n  \"y\": 34\n}\n",
	"equipment.json":     "{\n  \"enabled\": true\n}\n",
	"hits_recorder.json": "{\n  \"enabled\": true,\n  \"maxHits\": 1000,\n  \"recordReplays\": true\n}\n",
	"reticle_limit.json": "{\n  \"enabled\": true\n}\n",
	"reticle_size.json":  "{\n  \"calibration\": \"brs_1_71\",\n  \"enabled\": true,\n  \"extraReductionPercent\": 0,\n  \"schemaVersion\": 2\n}\n",
	"high_caliber.json":  "{\n  \"all_modes\": false,\n  \"anchor\": \"center\",\n  \"enabled\": true,\n  \"font\": \"default_large.font\",\n  \"bold\": false,\n  \"outline_px\": 0,\n  \"percent\": 20,\n  \"star_size\": 22,\n  \"x\": 650,\n  \"y\": 6,\n  \"letter_spacing\": 1.5\n}\n",
	"ratings.json":       "{\n  \"battle\": true,\n  \"battle_gap\": 18,\n  \"battle_x\": 262,\n  \"battle_y\": 4,\n  \"bold\": false,\n  \"bold_px\": 1,\n  \"colour\": [238, 244, 250, 255],\n  \"colours\": true,\n  \"font\": \"\",\n  \"garage\": true,\n  \"garage_x\": 72,\n  \"garage_y\": 122,\n  \"line_gap\": 34\n}\n",
	"win_rate.json":      "{\"application_id\":\"eb5ded425cb071784a2d9cde66b292f9\"}\n",
}

// config file needed by module id
var modCfg = map[string][]string{
	"hits": {"hits_recorder.json"}, "armor": {"armor.json"}, "equipment": {"equipment.json"},
	"reticle_limit": {"reticle_limit.json"}, "high_caliber": {"high_caliber.json"},
	"ratings": {"ratings.json"}, "win_rate": {"win_rate.json"},
}

// the mandatory L4mp garage logo (frog lamp next to the battle button); replaces every older garage_logo_* file
const logoWotmod = "l4mp.garage_logo_0.7.6.wotmod"

const resultsRes = "gui/gameface/_dist/production/mono/post_battle/random/bundle.js"

func (in *Inst) say(f string, a ...interface{}) { in.log(fmt.Sprintf(f, a...)) }

// ---- helpers ----
func sha(b []byte) string { h := sha256.Sum256(b); return hex.EncodeToString(h[:]) }

func (in *Inst) abs(rel string) string { return filepath.Join(in.Game, filepath.FromSlash(rel)) }

func (in *Inst) moveToBackup(rel string) error {
	src := in.abs(rel)
	if in.backup == "" {
		in.backup = filepath.Join(in.Game, "L4mp-varukoopiad", time.Now().Format("20060102-150405"))
	}
	dst := filepath.Join(in.backup, filepath.FromSlash(rel))
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return err
	}
	if err := os.Rename(src, dst); err != nil {
		return err
	}
	in.nBk++
	return nil
}

// put writes data to rel (relative to game). Identical file: untouched. Different: old moved to backup.
func (in *Inst) put(rel string, data []byte) error {
	dst := in.abs(rel)
	if old, err := os.ReadFile(dst); err == nil {
		if bytes.Equal(old, data) {
			return nil
		}
		if err := in.moveToBackup(rel); err != nil {
			return fmt.Errorf("backup %s: %w", rel, err)
		}
	}
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return err
	}
	tmp := dst + ".l4mp-tmp"
	if err := os.WriteFile(tmp, data, 0o644); err != nil {
		return err
	}
	return os.Rename(tmp, dst)
}

func (in *Inst) putIfMissing(rel string, data []byte) {
	dst := in.abs(rel)
	if st, err := os.Stat(dst); err == nil && st.Size() > 2 {
		return
	}
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err == nil {
		os.WriteFile(dst, data, 0o644)
	}
}

func pay(name string) ([]byte, error) { return payload.ReadFile("payload/" + name) }

func gameVersion(game string) (string, string, error) {
	b, err := os.ReadFile(filepath.Join(game, "version.xml"))
	if err != nil {
		return "", "", errors.New("version.xml")
	}
	s := string(b)
	m := regexp.MustCompile(`v\.(\d+\.\d+\.\d+\.\d+)`).FindStringSubmatch(s)
	if m == nil {
		return "", "", errors.New("version")
	}
	realm := ""
	if r := regexp.MustCompile(`<realm>\s*([A-Za-z]+)\s*</realm>`).FindStringSubmatch(s); r != nil {
		realm = r[1]
	}
	return m[1], realm, nil
}

// ---- process check ----
type procEntry struct {
	Size, Usage, PID uint32
	Heap             uintptr
	Module, Threads  uint32
	Parent           uint32
	Pri              int32
	Flags            uint32
	Exe              [260]uint16
}

var (
	pSnap   = p(kernel32, "CreateToolhelp32Snapshot")
	pP32F   = p(kernel32, "Process32FirstW")
	pP32N   = p(kernel32, "Process32NextW")
	pCloseH = p(kernel32, "CloseHandle")
)

func gameRunning() bool {
	h, _, _ := pSnap.Call(2, 0)
	if h == 0 || h == ^uintptr(0) {
		return false
	}
	defer pCloseH.Call(h)
	var e procEntry
	e.Size = uint32(unsafe.Sizeof(e))
	r, _, _ := pP32F.Call(h, uintptr(unsafe.Pointer(&e)))
	for r != 0 {
		if strings.EqualFold(syscall.UTF16ToString(e.Exe[:]), "WorldOfTanks.exe") {
			return true
		}
		r, _, _ = pP32N.Call(h, uintptr(unsafe.Pointer(&e)))
	}
	return false
}

// ---- generated / patched payloads ----
func zoomWotmod(max int) ([]byte, error) {
	src, err := pay("mods/l4mp.zoom_out_0.2.0.wotmod")
	if err != nil {
		return nil, err
	}
	zr, err := zip.NewReader(bytes.NewReader(src), int64(len(src)))
	if err != nil {
		return nil, err
	}
	var out bytes.Buffer
	zw := zip.NewWriter(&out)
	for _, f := range zr.File {
		rc, err := f.Open()
		if err != nil {
			return nil, err
		}
		b, _ := io.ReadAll(rc)
		rc.Close()
		if f.Name == "res/mods/l4mp_zoom_out.xml" {
			b = []byte(fmt.Sprintf("<root><maximum>%d</maximum></root>", max))
		}
		w, err := zw.CreateHeader(&zip.FileHeader{Name: f.Name, Method: zip.Store})
		if err != nil {
			return nil, err
		}
		w.Write(b)
	}
	if err := zw.Close(); err != nil {
		return nil, err
	}
	return out.Bytes(), nil
}

// distance marker swf: size + colour patched into the TextFormat constants of the L4mp label
func distSWF(path string, size int, colorref uint32) ([]byte, error) {
	src, err := pay(path)
	if err != nil {
		return nil, err
	}
	if len(src) < 8 || string(src[:3]) != "CWS" {
		return nil, errors.New("swf format")
	}
	zr, err := zlib.NewReader(bytes.NewReader(src[8:]))
	if err != nil {
		return nil, err
	}
	body, err := io.ReadAll(zr)
	if err != nil {
		return nil, err
	}
	colOld := []byte{0xc0, 0x81, 0x83, 0x06} // 0xC0C0C0 as s32
	sizeOld := []byte{0x24, 0x0e, 0x2d, 0x5c, 0x26}
	if bytes.Count(body, colOld) != 1 || bytes.Count(body, sizeOld) != 1 {
		return nil, errors.New("Unexpected distance marker template.")
	}
	r, g, b := colorref&255, colorref>>8&255, colorref>>16&255
	c := r<<16 | g<<8 | b
	// fixed four-byte varint (padded, always valid)
	nc := []byte{byte(c&0x7f) | 0x80, byte(c>>7&0x7f) | 0x80, byte(c>>14&0x7f) | 0x80, byte(c >> 21 & 0x7f)}
	if size < 8 {
		size = 8
	}
	if size > 100 {
		size = 100
	}
	body = bytes.Replace(body, colOld, nc, 1)
	body = bytes.Replace(body, sizeOld, []byte{0x24, byte(size), 0x2d, 0x5c, 0x26}, 1)
	var out bytes.Buffer
	out.Write(src[:8])
	zw, _ := zlib.NewWriterLevel(&out, 9)
	zw.Write(body)
	zw.Close()
	return out.Bytes(), nil
}

func mergeJSONKeys(path string, kv map[string]interface{}, def string) {
	m := map[string]interface{}{}
	if b, err := os.ReadFile(path); err == nil && len(bytes.TrimSpace(b)) > 2 {
		if json.Unmarshal(b, &m) != nil {
			m = map[string]interface{}{}
		}
	} else {
		json.Unmarshal([]byte(def), &m)
	}
	for k, v := range kv {
		m[k] = v
	}
	b, _ := json.MarshalIndent(m, "", "  ")
	os.MkdirAll(filepath.Dir(path), 0o755)
	os.WriteFile(path, append(b, '\n'), 0o644)
}

// ---- results theme ----
func (in *Inst) resultsTheme() error {
	kit := struct {
		Anchor string `json:"anchor"`
		Sha    string `json:"source_sha256"`
	}{}
	kb, _ := pay("box/kit.json")
	json.Unmarshal(kb, &kit)
	pk := filepath.Join(in.Game, "res", "packages")
	ents, err := os.ReadDir(pk)
	if err != nil {
		return err
	}
	var src []byte
	for _, e := range ents {
		n := e.Name()
		if !strings.HasPrefix(n, "gui") || !strings.HasSuffix(n, ".pkg") {
			continue
		}
		z, err := zip.OpenReader(filepath.Join(pk, n))
		if err != nil {
			continue
		}
		for _, f := range z.File {
			if f.Name == resultsRes {
				rc, err := f.Open()
				if err == nil {
					src, _ = io.ReadAll(rc)
					rc.Close()
				}
			}
		}
		z.Close()
		if src != nil {
			break
		}
	}
	if src == nil {
		return errors.New("The game results bundle is missing.")
	}
	if !strings.EqualFold(sha(src), kit.Sha) {
		return errors.New("The results theme requires the tested WoT EU client build.")
	}
	orig := string(src)
	i := strings.Index(orig, kit.Anchor)
	if i < 0 || i != strings.LastIndex(orig, kit.Anchor) {
		return errors.New("Could not identify the results status card.")
	}
	rep, _ := pay("box/replacement.txt")
	help, _ := pay("box/boxing.js")
	out := orig[:i] + string(rep) + orig[i+len(kit.Anchor):] + "\n" + string(help) + "\n"
	dir := "res_mods/" + in.ver + "/" + resultsRes[:strings.LastIndex(resultsRes, "/")]
	for _, o := range []string{"win", "lose", "draw"} {
		b, _ := pay("box/l4mp-boxing-" + o + ".png")
		if err := in.put(dir+"/l4mp-boxing-"+o+".png", b); err != nil {
			return err
		}
	}
	return in.put("res_mods/"+in.ver+"/"+resultsRes, []byte(out))
}

// ---- main ----
func (in *Inst) Run() (err error) {
	defer func() {
		if r := recover(); r != nil {
			err = fmt.Errorf("%v", r)
		}
	}()
	if _, e := os.Stat(filepath.Join(in.Game, "WorldOfTanks.exe")); e != nil {
		return errors.New(T("selFolder"))
	}
	ver, realm, e := gameVersion(in.Game)
	if e != nil {
		return e
	}
	if ver != gameVer || (realm != "" && !strings.EqualFold(realm, "EU")) {
		return fmt.Errorf("%s %s (found %s %s)", T("needVer"), gameVer, ver, realm)
	}
	in.ver = ver
	if gameRunning() {
		return errors.New(T("closeGame"))
	}
	modsDir := "mods/" + ver + "/"
	if in.On["ring"] && !in.On["settings"] {
		in.On["settings"] = true // colour and thickness of the ring are set in L4mp Settings
		in.say("%s", "L4mp Ring: L4mp Settings")
	}
	if in.On["settings"] && !in.On["hits"] {
		in.On["hits"] = true // the L4mp button sits in the Battle Hits footer
		in.say("%s", "L4mp Settings: Battle Hits")
	}

	// wanted wotmod files
	want := map[string][]byte{}
	any := false
	for id, files := range modFiles {
		if !in.On[id] {
			continue
		}
		any = true
		for _, f := range files {
			var name string
			var data []byte
			var e error
			switch f {
			case "@hp":
				v := "std"
				if in.HpCb {
					v = "cb"
				}
				data, e = pay("mods/l4mp.hp_0.1.11." + v + ".wotmod")
				name = "l4mp.hp_0.1.11.wotmod"
			case "@zoom":
				data, e = zoomWotmod(in.Zoom)
				name = "l4mp.zoom_out_0.2.0.wotmod"
			default:
				data, e = pay("mods/" + f + ".wotmod")
				name = f + ".wotmod"
			}
			if e != nil {
				return fmt.Errorf("%s: %v", f, e)
			}
			want[name] = data
		}
	}
	if in.Reticle == 1 {
		d, _ := pay("mods/l4mp.reticle_size_0.2.0.wotmod")
		want["l4mp.reticle_size_0.2.0.wotmod"] = d
		any = true
	}
	if any {
		// the L4mp logo is not a choice: it always goes with any L4mp module (one file, same name in every package)
		ld, le := pay("mods/" + logoWotmod)
		if le != nil {
			return fmt.Errorf("%s: %v", logoWotmod, le)
		}
		want[logoWotmod] = ld
	}
	if any {
		d, _ := pay("mods/net.openwg.gameface_1.2.2.wotmod")
		in.say("%s", "net.openwg.gameface_1.2.2.wotmod")
		if e := in.put(modsDir+"net.openwg/net.openwg.gameface_1.2.2.wotmod", d); e != nil {
			return e
		}
	}
	// clear old/unselected L4mp wotmods in this version folder
	if ents, e := os.ReadDir(in.abs(modsDir)); e == nil {
		for _, en := range ents {
			n := en.Name()
			if en.IsDir() || !strings.HasPrefix(n, "l4mp.") || !strings.HasSuffix(n, ".wotmod") {
				continue
			}
			if _, keep := want[n]; keep {
				continue
			}
			in.say("%s: %s", T("moved"), n)
			if e := in.moveToBackup(modsDir + n); e != nil {
				return e
			}
		}
	}
	names := make([]string, 0, len(want))
	for n := range want {
		names = append(names, n)
	}
	for _, n := range names {
		in.say("%s", n)
		if e := in.put(modsDir+n, want[n]); e != nil {
			return e
		}
	}

	// swf
	resFlash := "res_mods/" + ver + "/gui/flash/"
	needSwf := map[string]bool{
		"battle.swf":                  in.On["hp"] || in.On["win_rate"],
		"battleVehicleMarkersApp.swf": in.On["distance"],
		"battleCrosshairsApp.swf":     in.On["armor"] || in.On["reticle_limit"] || in.Reticle == 1 || in.On["ring"],
	}
	for n, need := range needSwf {
		if need {
			var d []byte
			var e error
			if n == "battleVehicleMarkersApp.swf" {
				src := "swf/" + n
				if in.On["settings"] {
					src = "swf_settings/" + n
				}
				d, e = distSWF(src, in.DistSize, in.DistColor)
			} else if n == "battleCrosshairsApp.swf" && in.On["ring"] {
				d, e = pay("swf_ring/" + n)
			} else {
				d, e = pay("swf/" + n)
			}
			if e != nil {
				return fmt.Errorf("%s: %v", n, e)
			}
			in.say("%s", n)
			if e := in.put(resFlash+n, d); e != nil {
				return e
			}
		} else if old, e := os.ReadFile(in.abs(resFlash + n)); e == nil {
			// remove only our own earlier file
			own, _ := pay("swf/" + n)
			ownS, _ := pay("swf_settings/" + n)
			ownR, _ := pay("swf_ring/" + n)
			if bytes.Equal(old, own) || bytes.Equal(old, ownS) || bytes.Equal(old, ownR) || n == "battleVehicleMarkersApp.swf" && isL4mpMarkers(old) {
				in.say("%s: %s", T("moved"), n)
				if e := in.moveToBackup(resFlash + n); e != nil {
					return e
				}
			}
		}
	}

	// configs
	cfgDir := "mods/configs/l4mp/"
	os.MkdirAll(in.abs(cfgDir), 0o755)
	for id, files := range modCfg {
		if in.On[id] {
			for _, f := range files {
				in.putIfMissing(cfgDir+f, []byte(defCfg[f]))
			}
		}
	}
	if in.On["settings"] {
		// the in-game L4mp Settings window follows the installer language (own file, settings.json is never touched)
		codes := [5]string{"en", "pl", "de", "ru", "et"}
		if err := os.WriteFile(in.abs(cfgDir+"language.json"), []byte(`{"lang": "`+codes[lang]+`"}`), 0o644); err == nil {
			in.say("%s", "language.json: "+codes[lang])
		}
	}
	if in.Reticle == 1 {
		in.putIfMissing(cfgDir+"reticle_size.json", []byte(defCfg["reticle_size.json"]))
	}
	if in.On["pet"] || in.On["clan"] {
		mergeJSONKeys(in.abs(cfgDir+"rewards.json"), map[string]interface{}{"enabled": true, "pet": in.On["pet"], "clan": in.On["clan"]}, `{"clan":false,"clanCheckSeconds":60,"enabled":false,"pet":false}`)
	}

	// fog
	fogMan := cfgDir + "fog_manifest_" + ver + ".txt"
	fogJSON := cfgDir + "fog_manifest_" + ver + ".json"
	if b, e := os.ReadFile(in.abs(fogMan)); e == nil && !in.On["fog"] {
		for _, l := range strings.Split(string(b), "\n") {
			l = strings.TrimSpace(l)
			if l != "" {
				rel := "res_mods/" + ver + "/" + l
				if _, e := os.Stat(in.abs(rel)); e == nil {
					in.moveToBackup(rel)
				}
			}
		}
		os.Remove(in.abs(fogMan))
		os.Remove(in.abs(fogJSON))
	}
	if in.On["fog"] {
		in.say("%s", T("fogBuild"))
		done, guarded, e := buildFog(in.Game, ver, func(rel string, data []byte) error {
			return in.put("res_mods/"+ver+"/"+rel, data)
		}, in.log)
		if e != nil {
			return e
		}
		paths := make([]string, 0, len(done))
		for _, d := range done {
			paths = append(paths, d.Path)
		}
		os.WriteFile(in.abs(fogMan), []byte(strings.Join(paths, "\n")), 0o644)
		if jb, je := json.MarshalIndent(map[string]interface{}{
			"game_version":                    ver,
			"changed_value":                   "Fog/deferred, simplifiedDeferred and forward startDistance raised to 565 m (Fog/enable stays true); no other value is changed",
			"files_written":                   done,
			"left_unchanged_fog_is_game_rule": guarded,
		}, "", "  "); je == nil {
			os.WriteFile(in.abs(fogJSON), jb, 0o644)
		}
		in.say("%s: %d", T("fogDone"), len(done))
	}

	// results theme
	if in.On["results"] {
		if e := in.resultsTheme(); e != nil {
			in.say("%s: %v", T("themeSkip"), e)
		} else {
			in.say("%s", T("themeOk"))
		}
	}
	return nil
}

func isL4mpMarkers(b []byte) bool {
	if len(b) > 8 && string(b[:3]) == "CWS" {
		if zr, err := zlib.NewReader(bytes.NewReader(b[8:])); err == nil {
			if d, err := io.ReadAll(zr); err == nil {
				return bytes.Contains(d, []byte("l4mpSetDistance"))
			}
		}
		return false
	}
	return bytes.Contains(b, []byte("l4mpSetDistance"))
}

var _ = binary.LittleEndian
