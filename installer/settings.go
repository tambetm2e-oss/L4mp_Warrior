package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
)

type Settings struct {
	Lang      int             `json:"lang"`
	Game      string          `json:"game"`
	Reticle   int             `json:"reticle"`
	Zoom      int             `json:"zoom"`
	HpCb      bool            `json:"hpCb"`
	DistSize  int             `json:"distSize"`
	DistColor uint32          `json:"distColor"`
	Mods      map[string]bool `json:"mods"`
}

func settingsPath() string {
	d := os.Getenv("APPDATA")
	if d == "" {
		return ""
	}
	return filepath.Join(d, "L4mp-Installer", "settings.json")
}

func (a *App) saveSettings() {
	p := settingsPath()
	if p == "" {
		return
	}
	s := Settings{Lang: lang, Game: strings.TrimSpace(getText(a.edit)), Reticle: a.reticle, Zoom: a.zoom, HpCb: a.hpCb,
		DistSize: a.distSize, DistColor: a.distColor, Mods: map[string]bool{}}
	for _, m := range mods {
		if m.Avail {
			s.Mods[m.ID] = m.On
		}
	}
	b, _ := json.MarshalIndent(s, "", "  ")
	os.MkdirAll(filepath.Dir(p), 0o755)
	os.WriteFile(p, b, 0o644)
}

// loadSettings applies saved choices; returns true if a language was saved.
func (a *App) loadSettings() (bool, string) {
	p := settingsPath()
	if p == "" {
		return false, ""
	}
	b, err := os.ReadFile(p)
	if err != nil {
		return false, ""
	}
	var s Settings
	if json.Unmarshal(b, &s) != nil || s.Lang < 0 || s.Lang >= len(langNames) {
		return false, ""
	}
	lang = s.Lang
	if s.Reticle == 0 || s.Reticle == 1 {
		a.reticle = s.Reticle
	}
	switch s.Zoom {
	case 100, 200, 300, 400:
		a.zoom = s.Zoom
	}
	a.hpCb = s.HpCb
	if s.DistSize >= 8 && s.DistSize <= 40 {
		a.distSize = s.DistSize
	}
	if s.DistColor <= 0xFFFFFF {
		a.distColor = s.DistColor
	}
	for _, m := range mods {
		if v, ok := s.Mods[m.ID]; ok && m.Avail {
			m.On = v
		}
	}
	return true, s.Game
}
