package main

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"io"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// Reader/writer for Wargaming packed XML (own code), see pxml.py of the L4mp project.
var pxMagic = []byte{0x45, 0x4e, 0xa1, 0x62}

type pel struct {
	typ  uint32
	data []byte
	kids []pkid
	sec  bool
}
type pkid struct {
	name int
	el   *pel
}

func pxParseEl(d []byte, p int) (*pel, int, error) {
	if p+6 > len(d) {
		return nil, 0, errors.New("short")
	}
	n := int(binary.LittleEndian.Uint16(d[p:]))
	own := binary.LittleEndian.Uint32(d[p+2:])
	p += 6
	if p+6*n > len(d) {
		return nil, 0, errors.New("short descs")
	}
	type dsc struct {
		ni int
		dd uint32
	}
	ds := make([]dsc, n)
	for i := 0; i < n; i++ {
		ds[i] = dsc{int(binary.LittleEndian.Uint16(d[p:])), binary.LittleEndian.Uint32(d[p+2:])}
		p += 6
	}
	ownEnd := int(own & 0x0fffffff)
	base := p
	if base+ownEnd > len(d) {
		return nil, 0, errors.New("own data")
	}
	el := &pel{typ: own >> 28, data: d[base : base+ownEnd], sec: true}
	prev := ownEnd
	for _, x := range ds {
		end := int(x.dd & 0x0fffffff)
		typ := x.dd >> 28
		if end < prev || base+end > len(d) {
			return nil, 0, errors.New("child bounds")
		}
		raw := d[base+prev : base+end]
		prev = end
		var ch *pel
		if typ == 0 {
			c, _, err := pxParseEl(raw, 0)
			if err != nil {
				return nil, 0, err
			}
			ch = c
		} else {
			ch = &pel{typ: typ, data: raw}
		}
		el.kids = append(el.kids, pkid{x.ni, ch})
	}
	return el, base + prev, nil
}

func pxParse(d []byte) ([][]byte, *pel, error) {
	if len(d) < 6 || !bytes.Equal(d[:4], pxMagic) {
		return nil, nil, errors.New("not packed")
	}
	p := 5
	var names [][]byte
	for {
		e := bytes.IndexByte(d[p:], 0)
		if e < 0 {
			return nil, nil, errors.New("dict")
		}
		s := d[p : p+e]
		p += e + 1
		if len(s) == 0 {
			break
		}
		names = append(names, s)
	}
	el, _, err := pxParseEl(d, p)
	return names, el, err
}

func pxSerEl(el *pel) []byte {
	body := append([]byte{}, el.data...)
	type dsc struct {
		ni int
		dd uint32
	}
	var ds []dsc
	for _, k := range el.kids {
		var raw []byte
		var t uint32
		if k.el.sec {
			raw = pxSerEl(k.el)
		} else {
			raw, t = k.el.data, k.el.typ
		}
		body = append(body, raw...)
		ds = append(ds, dsc{k.name, uint32(len(body)) | t<<28})
	}
	out := make([]byte, 6, 6+6*len(ds)+len(body))
	binary.LittleEndian.PutUint16(out, uint16(len(ds)))
	binary.LittleEndian.PutUint32(out[2:], uint32(len(el.data))|el.typ<<28)
	for _, x := range ds {
		var b [6]byte
		binary.LittleEndian.PutUint16(b[:], uint16(x.ni))
		binary.LittleEndian.PutUint32(b[2:], x.dd)
		out = append(out, b[:]...)
	}
	return append(out, body...)
}

func pxSerialize(names [][]byte, el *pel) []byte {
	out := append([]byte{}, pxMagic...)
	out = append(out, 0)
	for _, n := range names {
		out = append(out, n...)
		out = append(out, 0)
	}
	out = append(out, 0)
	return append(out, pxSerEl(el)...)
}

// pxKid returns the named child element, or nil.
func pxKid(names [][]byte, el *pel, name string) *pel {
	if el == nil {
		return nil
	}
	for _, k := range el.kids {
		if string(names[k.name]) == name {
			return k.el
		}
	}
	return nil
}

// flagOn reports whether a packed bool child is true. A missing child is false.
// A child that is not a plain bool is treated as true, so that the map is left alone when unsure.
func flagOn(names [][]byte, el *pel, name string) bool {
	k := pxKid(names, el, name)
	if k == nil {
		return false
	}
	if k.typ != 4 || k.sec || len(k.data) > 1 {
		return true
	}
	return len(k.data) == 1
}

// gameplayFog is true when the map itself uses fog/visibility as a game rule:
// VolumetricFog/enableGameplay or VisibilityTunnel/shouldOverrideSettings. Such maps are never changed.
func gameplayFog(names [][]byte, root *pel) bool {
	if vf := pxKid(names, root, "VolumetricFog"); vf != nil && flagOn(names, vf, "enableGameplay") {
		return true
	}
	if vt := pxKid(names, root, "VisibilityTunnel"); vt != nil && flagOn(names, vt, "shouldOverrideSettings") {
		return true
	}
	return false
}

// fogStart570 selects the test mode: the fog stays enabled and only its start distance is moved to 570 m
// (beyond the maximum view range). When false, Fog/enable is switched off as in earlier versions.
var fogStart570 = true

const fogStartMetres = 565.0

// startFar moves Fog/<layer>/startDistance to at least fogStartMetres. It reports whether anything changed.
func startFar(names [][]byte, fog *pel) bool {
	changed := false
	for _, layer := range []string{"deferred", "simplifiedDeferred", "forward"} {
		sd := pxKid(names, pxKid(names, fog, layer), "startDistance")
		if sd == nil || sd.typ != 3 || len(sd.data) != 4 {
			continue
		}
		if math.Float32frombits(binary.LittleEndian.Uint32(sd.data)) >= fogStartMetres {
			continue
		}
		binary.LittleEndian.PutUint32(sd.data, math.Float32bits(fogStartMetres))
		changed = true
	}
	return changed
}

// fogPatch returns the patched file (nil when there is nothing to change) and
// guarded=true when the map was left unchanged because fog is part of its game rules.
func fogPatch(data []byte) (out []byte, guarded bool) {
	if len(data) < 4 || !bytes.Equal(data[:4], pxMagic) {
		return nil, false
	}
	data = append([]byte(nil), data...) // parsed values point into this slice: never touch the caller's bytes
	names, root, err := pxParse(data)
	if err != nil {
		return nil, false
	}
	fog := pxKid(names, root, "Fog")
	if fog == nil {
		return nil, false
	}
	for _, k := range fog.kids {
		if string(names[k.name]) == "enable" && k.el.typ == 4 {
			if len(k.el.data) == 0 {
				return nil, false
			}
			if gameplayFog(names, root) {
				return nil, true
			}
			if fogStart570 {
				if !startFar(names, fog) {
					return nil, false
				}
				return pxSerialize(names, root), false
			}
			k.el.data = []byte{}
			return pxSerialize(names, root), false
		}
	}
	return nil, false
}

// fogOff returns the patched file or nil when nothing to change.
func fogOff(data []byte) []byte {
	out, _ := fogPatch(data)
	return out
}

// fogEntry describes one environment file written by the fog option.
type fogEntry struct {
	Path           string `json:"path"`
	OriginalSHA256 string `json:"original_sha256"`
	PatchedSHA256  string `json:"patched_sha256"`
}

func shaHex(b []byte) string {
	h := sha256.Sum256(b)
	return hex.EncodeToString(h[:])
}

func isEnvXML(n string) bool {
	l := strings.ReplaceAll(n, "\\", "/")
	return strings.HasPrefix(l, "spaces/") && strings.HasSuffix(l, "/environment.xml") && strings.Contains(l, "/environments/")
}

// buildFog writes patched environment files; returns relative paths written.
func buildFog(game, ver string, write func(rel string, data []byte) error, log func(string)) ([]fogEntry, []string, error) {
	pk := filepath.Join(game, "res", "packages")
	ents, err := os.ReadDir(pk)
	if err != nil {
		return nil, nil, err
	}
	var names []string
	for _, e := range ents {
		n := e.Name()
		if strings.HasSuffix(n, ".pkg") && len(n) > 0 && n[0] >= '0' && n[0] <= '9' {
			names = append(names, n)
		}
	}
	sort.Strings(names)
	var done []fogEntry
	var guarded []string
	for _, n := range names {
		z, err := zip.OpenReader(filepath.Join(pk, n))
		if err != nil {
			continue
		}
		for _, f := range z.File {
			if !isEnvXML(f.Name) {
				continue
			}
			rc, err := f.Open()
			if err != nil {
				continue
			}
			b, err := io.ReadAll(rc)
			rc.Close()
			if err != nil {
				continue
			}
			origSHA := shaHex(b) // hash of the game file as read, taken before patching
			out, g := fogPatch(b)
			rel := strings.ReplaceAll(f.Name, "\\", "/")
			if g {
				guarded = append(guarded, rel)
				continue
			}
			if out != nil {
				if err := write(rel, out); err != nil {
					z.Close()
					return done, guarded, err
				}
				done = append(done, fogEntry{rel, origSHA, shaHex(out)})
			}
		}
		z.Close()
	}
	return done, guarded, nil
}
