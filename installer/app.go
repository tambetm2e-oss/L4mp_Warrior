package main

import (
	"bytes"
	"embed"
	_ "embed"
	"fmt"
	"image"
	"image/color"
	_ "image/jpeg"
	_ "image/png"
	"os"
	"runtime"
	"strings"
	"syscall"
	"unsafe"
)

//go:embed assets/*
var assets embed.FS

const appVer = "1.1.5"
const gameVer = "2.4.2.2"

type App struct {
	main      *Win
	edit      uintptr
	sel       int
	scroll    int
	reticle   int // 0 std, 1 brs
	zoom      int // meters
	hpCb      bool
	distSize  int
	distColor uint32
	brand     *Bmp
	banW      int
	listR     RECT
}

var app = &App{sel: -1, reticle: 1, zoom: 200, hpCb: true, distSize: 14, distColor: rgb(192, 192, 192)}

const (
	idBrowse = 1 + iota
	idSupport
	idBefore
	idInstall
	idWhats
	idLicense
	idPreview
	idRet0
	idRet1
	idZoom
	idHp
	idRowBase  = 1000
	idChkBase  = 2000
	idInfoBase = 3000
)

func loadImg(name string) image.Image {
	b, err := assets.ReadFile(name)
	if err != nil {
		return nil
	}
	im, _, err := image.Decode(bytes.NewReader(b))
	if err != nil {
		return nil
	}
	return im
}

func (a *App) layoutDraw(w *Win, d *DC) {
	W := w.w
	m := sc(16)
	// banner
	bh := sc(64)
	d.box(R(m, m, W-2*m, bh), cPanel, cBorder, 6)
	if a.brand == nil || a.banW != bh {
		if im := loadImg("assets/brand.png"); im != nil {
			ih := bh - sc(8)
			iw := ih * im.Bounds().Dx() / im.Bounds().Dy()
			a.brand = makeBmp(scaleOver(im, iw, ih, color.RGBA{14, 32, 46, 255}))
			a.banW = bh
		}
	}
	if a.brand != nil {
		d.bitmap(a.brand, (W-a.brand.w)/2, m+(bh-a.brand.h2)/2)
	}
	// language button (top right of banner)
	d.button(R(W-m-sc(84), m+sc(6), sc(78), sc(20)), langNames[lang], 20, false, 8)

	y := m + bh + sc(8)
	d.text(R(m, y, W, sc(16)), T("folder"), cText, 9, false, DT_LEFT|DT_SINGLELINE)
	y += sc(20)
	ew := W - 2*m - sc(96)
	d.box(R(m-1, y-1, ew+2, sc(26)), cPanel, cBorder, 2)
	if w.edit != 0 {
		pMoveWindow.Call(w.edit, uintptr(m), uintptr(y), uintptr(ew), uintptr(sc(24)), 1)
	}
	d.button(R(m+ew+sc(8), y, sc(88), sc(24)), T("browse"), idBrowse, false, 9)
	y += sc(34)

	// columns
	lw := sc(350)
	rx := m + lw + sc(12)
	rw := W - m - rx
	top := y
	// ---- left: reticle
	d.text(R(m, y, lw, sc(16)), T("reticle"), cText, 9, false, DT_LEFT|DT_SINGLELINE)
	y += sc(18)
	d.box(R(m, y, lw, sc(68)), cPanel, cBorder, 4)
	a.radio(d, R(m+sc(10), y+sc(6), lw-sc(20), sc(18)), T("retStd"), a.reticle == 0, idRet0)
	a.radio(d, R(m+sc(10), y+sc(26), lw-sc(20), sc(18)), T("retBrs"), a.reticle == 1, idRet1)
	d.text(R(m+sc(26), y+sc(44), lw-sc(36), sc(22)), T("retNote"), cMuted, 7, false, DT_LEFT|DT_WORDBREAK)
	y += sc(68) + sc(8)
	d.text(R(m, y, lw, sc(16)), T("mods"), cText, 9, false, DT_LEFT|DT_SINGLELINE)
	y += sc(18)
	rows := 9
	rh := sc(22)
	a.listR = R(m, y, lw, rows*rh)
	d.box(a.listR, cPanel, cBorder, 2)
	maxScroll := (len(mods) - rows) * rh
	if a.scroll > maxScroll {
		a.scroll = maxScroll
	}
	if a.scroll < 0 {
		a.scroll = 0
	}
	first := a.scroll / rh
	off := a.scroll % rh
	for i := first; i < len(mods) && i <= first+rows; i++ {
		ry := y + (i-first)*rh - off
		if ry < y || ry+rh > y+rows*rh+1 {
			if ry+rh <= y || ry >= y+rows*rh {
				continue
			}
		}
		if ry < y-1 || ry+rh > y+rows*rh+1 {
			continue
		}
		mm := mods[i]
		row := R(m+2, ry, lw-sc(14), rh)
		if i == a.sel {
			d.rect(row, cSel)
		}
		d.w.hits = append(d.w.hits, Hit{row, idRowBase + i})
		cb := R(m+sc(8), ry+sc(4), sc(14), sc(14))
		d.box(cb, cBg, cMuted, 2)
		if mm.On && mm.Avail {
			d.line(int(cb.Left)+sc(3), int(cb.Top)+sc(7), int(cb.Left)+sc(6), int(cb.Top)+sc(10), cGreen, 2)
			d.line(int(cb.Left)+sc(6), int(cb.Top)+sc(10), int(cb.Left)+sc(11), int(cb.Top)+sc(3), cGreen, 2)
		}
		d.w.hits = append(d.w.hits, Hit{R(m+sc(4), ry, sc(24), rh), idChkBase + i})
		col := cText
		if !mm.Avail {
			col = cMuted
		}
		d.text(R(m+sc(30), ry, lw-sc(74), rh), mm.Name.t(), col, 9, false, DT_LEFT|DT_VCENTER|DT_SINGLELINE|DT_END_ELLIPSIS)
		// info button
		ib := R(m+lw-sc(40), ry+sc(3), sc(16), sc(16))
		hot := d.w.hover == idInfoBase+i
		f := cBtn
		if hot {
			f = cBtnHot
		}
		d.ellipse(ib, f, cGreen)
		d.text(ib, "i", cGreen, 8, true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		d.w.hits = append(d.w.hits, Hit{R(int(ib.Left)-2, int(ib.Top)-2, sc(20), sc(20)), idInfoBase + i})
	}
	// scrollbar
	if len(mods) > rows {
		th := a.listR.Bottom - a.listR.Top - 4
		bh2 := th * int32(rows) / int32(len(mods))
		by := a.listR.Top + 2 + th*int32(a.scroll)/int32(len(mods)*rh)
		d.rect(RECT{a.listR.Right - int32(sc(8)), by, a.listR.Right - 3, by + bh2}, cBorder)
	}
	y += rows*rh + sc(8)
	// zoom row
	d.text(R(m, y, lw-sc(130), sc(24)), T("zoomMax"), cText, 9, false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	d.button(R(m+lw-sc(110), y, sc(110), sc(24)), fmt.Sprintf("%d m  ▾", a.zoom), idZoom, false, 9)
	y += sc(30)
	d.text(R(m, y, lw, sc(40)), T("closeWot"), cMuted, 8, false, DT_LEFT|DT_WORDBREAK)
	y += sc(42)
	// support box
	d.box(R(m, y, lw, sc(40)), cPanel, cBorder, 4)
	d.text(R(m+sc(8), y+sc(2), lw-sc(130), sc(36)), T("supNote"), cMuted, 8, false, DT_LEFT|DT_VCENTER|DT_WORDBREAK)
	d.button(R(m+lw-sc(112), y+sc(6), sc(104), sc(28)), T("support"), idSupport, true, 9)
	leftEnd := y + sc(40)

	// ---- right column
	y = top
	d.text(R(rx, y, rw, sc(16)), T("details"), cText, 9, false, DT_LEFT|DT_SINGLELINE)
	y += sc(18)
	dh := sc(100)
	d.box(R(rx, y, rw, dh), cPanel, cBorder, 4)
	desc := T("pickMod")
	if a.sel >= 0 {
		desc = mods[a.sel].Short.t()
	}
	d.text(R(rx+sc(8), y+sc(6), rw-sc(16), dh-sc(12)), desc, cMuted, 8, false, DT_LEFT|DT_WORDBREAK)
	y += dh + sc(6)
	bw := (rw - sc(6)) / 2
	if a.sel >= 0 && (mods[a.sel].HasCfg || mods[a.sel].Preview != "") {
		lbl := T("preview")
		if mods[a.sel].HasCfg {
			lbl = T("sizeCol")
		}
		d.button(R(rx, y, bw, sc(24)), lbl, idPreview, false, 8)
	}
	d.button(R(rx+bw+sc(6), y, rw-bw-sc(6), sc(24)), T("whatsNew"), idWhats, false, 8)
	y += sc(34)
	d.text(R(rx, y, rw, sc(16)), T("licHead"), cGreen, 9, false, DT_LEFT|DT_SINGLELINE)
	y += sc(18)
	lh := sc(116)
	d.box(R(rx, y, rw, lh), cPanel, cBorder, 4)
	d.text(R(rx+sc(8), y+sc(6), rw-sc(16), lh-sc(10)), T("lic1")+"\n\n"+T("lic2")+"\n\n"+T("lic3"), cMuted, 7, false, DT_LEFT|DT_WORDBREAK)
	y += lh + sc(6)
	d.button(R(rx, y, rw, sc(24)), T("readLic"), idLicense, false, 8)
	y += sc(32)
	d.text(R(rx, y, rw, sc(16)), T("hpColors"), cText, 9, false, DT_LEFT|DT_SINGLELINE)
	y += sc(18)
	hpl := T("hpStd")
	if a.hpCb {
		hpl = T("hpCb")
	}
	d.button(R(rx, y, rw, sc(24)), hpl+"  ▾", idHp, false, 8)
	// bottom buttons
	by := leftEnd - sc(30)
	d.button(R(rx, by, bw, sc(30)), T("before"), idBefore, false, 8)
	d.button(R(rx+bw+sc(6), by, rw-bw-sc(6), sc(30)), T("install"), idInstall, true, 10)
}

func (a *App) radio(d *DC, r RECT, label string, on bool, id int) {
	c := R(int(r.Left), int(r.Top)+sc(2), sc(14), sc(14))
	d.ellipse(c, cBg, cMuted)
	if on {
		d.ellipse(R(int(c.Left)+sc(3), int(c.Top)+sc(3), sc(8), sc(8)), cGreen, cGreen)
	}
	d.text(R(int(r.Left)+sc(20), int(r.Top), int(r.Right-r.Left)-sc(20), sc(18)), label, cText, 9, false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	d.w.hits = append(d.w.hits, Hit{r, id})
}

func (a *App) clientSize() (int, int) { return sc(600), sc(600) }

func menuPick(w *Win, anchor RECT, items []string, checked int) int {
	hm, _, _ := pCreatePopupMenu.Call()
	for i, it := range items {
		fl := uintptr(MF_STRING)
		if i == checked {
			fl |= MF_CHECKED
		}
		pAppendMenuW.Call(hm, fl, uintptr(i+1), uintptr(unsafe.Pointer(u16(it))))
	}
	pt := POINT{anchor.Left, anchor.Bottom}
	pClientToScreen.Call(w.hwnd, uintptr(unsafe.Pointer(&pt)))
	r, _, _ := pTrackPopupMenu.Call(hm, TPM_RETURNCMD|TPM_LEFTALIGN, uintptr(pt.X), uintptr(pt.Y), 0, w.hwnd, 0)
	pDestroyMenu.Call(hm)
	return int(r) - 1
}

func hitRect(w *Win, id int) RECT {
	for _, h := range w.hits {
		if h.ID == id {
			return h.R
		}
	}
	return RECT{}
}

func (a *App) onClick(w *Win, id int) {
	switch {
	case id == 20:
		idx := menuPick(w, hitRect(w, 20), langNames[:], lang)
		if idx >= 0 {
			lang = idx
		}
	case id == idBrowse:
		if p := browseFolder(w.hwnd); p != "" {
			setText(w.edit, p)
		}
	case id == idSupport:
		openURL("https://paypal.me/L4mpSupport")
	case id == idRet0:
		a.reticle = 0
	case id == idRet1:
		a.reticle = 1
	case id == idZoom:
		opts := []string{"100 m", "200 m", "300 m", "400 m"}
		cur := a.zoom/100 - 1
		if i := menuPick(w, hitRect(w, idZoom), opts, cur); i >= 0 {
			a.zoom = (i + 1) * 100
		}
	case id == idHp:
		if i := menuPick(w, hitRect(w, idHp), []string{T("hpStd"), T("hpCb")}, map[bool]int{false: 0, true: 1}[a.hpCb]); i >= 0 {
			a.hpCb = i == 1
		}
	case id == idWhats:
		showText(w, T("whatsNew"), whatsNew())
	case id == idLicense:
		showText(w, T("readLic"), licenseText)
	case id == idBefore:
		showText(w, T("before"), beforeText())
	case id == idInstall:
		a.saveSettings()
		a.runInstall(w)
	case id == idPreview:
		if a.sel >= 0 {
			if mods[a.sel].HasCfg {
				a.distDialog(w)
			} else {
				showImage(w, mods[a.sel])
			}
		}
	case id >= idRowBase && id < idChkBase:
		a.sel = id - idRowBase
	case id >= idChkBase && id < idInfoBase:
		i := id - idChkBase
		a.sel = i
		if mods[i].Avail {
			mods[i].On = !mods[i].On
		}
	case id >= idInfoBase:
		i := id - idInfoBase
		a.sel = i
		showText(w, mods[i].Name.t(), mods[i].detail())
	}
	w.redraw()
}

func browseFolder(owner uintptr) string {
	buf := make([]uint16, 520)
	bi := BROWSEINFO{Owner: owner, Display: &buf[0], Title: u16("World of Tanks"), Flags: BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE}
	pidl, _, _ := pSHBrowseForFolderW.Call(uintptr(unsafe.Pointer(&bi)))
	if pidl == 0 {
		return ""
	}
	pSHGetPathFromIDListW.Call(pidl, uintptr(unsafe.Pointer(&buf[0])))
	pCoTaskMemFree.Call(pidl)
	return syscall.UTF16ToString(buf)
}

func whatsNew() string {
	return map[int]string{
		0: "L4mp " + appVer + " | WoT EU " + gameVer + "\n\n- Updated for World of Tanks EU " + gameVer + ".\n- Updated modules: Battle Hits 1.0.164.14 with Recorder 0.1.6, Marks of Excellence (Garage 0.1.47, Battle 0.1.22), Battle Ratings 0.4.8 with Ratings Guard 0.4.9, High Caliber 0.1.17, Personal Missions 0.3.3, Ping 0.1.5, L4mp Settings 1.2.1.\n- New optional modules, off by default: Garage Menu on Top (0.1.32) and Reserves Icons Position (0.5.11).\n- Atmospheric Fog and the garage logo work as before.",
		1: "L4mp " + appVer + " | WoT EU " + gameVer + "\n\n- Zaktualizowano dla World of Tanks EU " + gameVer + ".\n- Zaktualizowane moduły: Battle Hits 1.0.164.14 z Recorder 0.1.6, Odznaki biegłości (garaż 0.1.47, bitwa 0.1.22), Battle Ratings 0.4.8 z Ratings Guard 0.4.9, Duży kaliber 0.1.17, Misje osobiste 0.3.3, Ping 0.1.5, Ustawienia L4mp 1.2.1.\n- Nowe opcjonalne moduły, domyślnie wyłączone: Menu garażu na górze (0.1.32) i Pozycja ikon rezerw (0.5.11).\n- Mgła atmosferyczna i logo garażu działają jak dotąd.",
		2: "L4mp " + appVer + " | WoT EU " + gameVer + "\n\n- Aktualisiert für World of Tanks EU " + gameVer + ".\n- Aktualisierte Module: Battle Hits 1.0.164.14 mit Recorder 0.1.6, Erfolgsmarkierungen (Garage 0.1.47, Gefecht 0.1.22), Battle Ratings 0.4.8 mit Ratings Guard 0.4.9, Großkaliber 0.1.17, Persönliche Missionen 0.3.3, Ping 0.1.5, L4mp-Einstellungen 1.2.1.\n- Neue optionale Module, standardmäßig aus: Garagenmenü oben (0.1.32) und Position der Reservensymbole (0.5.11).\n- Atmosphärischer Nebel und das Garagenlogo funktionieren wie bisher.",
		3: "L4mp " + appVer + " | WoT EU " + gameVer + "\n\n- Обновлено для World of Tanks EU " + gameVer + ".\n- Обновлённые моды: Battle Hits 1.0.164.14 с Recorder 0.1.6, Отметки на орудии (Ангар 0.1.47, бой 0.1.22), Battle Ratings 0.4.8 с Ratings Guard 0.4.9, Основной калибр 0.1.17, Личные миссии 0.3.3, Пинг 0.1.5, Настройки L4mp 1.2.1.\n- Новые необязательные моды, по умолчанию выключены: Меню Ангара сверху (0.1.32) и Положение значков резервов (0.5.11).\n- Атмосферный туман и логотип Ангара работают как прежде.",
		4: "L4mp " + appVer + " | WoT EU " + gameVer + "\n\n- Uuendatud World of Tanks EU jaoks " + gameVer + ".\n- Uuendatud moodulid: Battle Hits 1.0.164.14 koos Recorder 0.1.6-ga, Silmapaistvuse märgid (garaaž 0.1.47, lahing 0.1.22), Battle Ratings 0.4.8 koos Ratings Guard 0.4.9-ga, Suur kaliiber 0.1.17, Isiklikud missioonid 0.3.3, Ping 0.1.5, L4mp seaded 1.2.1.\n- Uued valikulised moodulid, vaikimisi väljas: Garaažimenüü ülal (0.1.32) ja Reservide ikoonide asukoht (0.5.11).\n- Atmosfääriline udu ja garaaži logo töötavad nagu varem.",
	}[lang]
}

func beforeText() string {
	return map[int]string{
		0: "1. Close World of Tanks.\n2. Check that the game folder is the one that contains WorldOfTanks.exe.\n3. Choose the modules you want and press Install.\n\nFiles that conflict with L4mp are moved to the L4mp-varukoopiad folder in the game folder, nothing is deleted. Your existing L4mp settings are kept.\n\nNetwork use by modules: Win Rate sends account IDs from the battle roster to the Wargaming public API to retrieve win rates. Battle Ratings sends your account ID to the Wargaming public API for garage statistics, and downloads per-vehicle reference tables from XVM (WN8) and Tomato.gg (WNX); those downloads do not include player account IDs. The installer itself does not use the network.",
		1: "1. Zamknij World of Tanks.\n2. Sprawdź, czy folder gry zawiera WorldOfTanks.exe.\n3. Wybierz moduły i naciśnij Zainstaluj.\n\nPliki powodujące konflikt z L4mp są przenoszone do folderu L4mp-varukoopiad w folderze gry, nic nie jest usuwane. Istniejące ustawienia L4mp zostają zachowane.\n\nUżycie sieci przez moduły: Win Rate wysyła identyfikatory kont z listy uczestników bitwy do publicznego API Wargaming, aby pobrać procenty zwycięstw. Battle Ratings wysyła identyfikator twojego konta do publicznego API Wargaming po statystyki do garażu i pobiera tabele wartości oczekiwanych z XVM (WN8) i Tomato.gg (WNX); w tych pobraniach nie ma identyfikatorów graczy. Sam instalator nie korzysta z sieci.",
		2: "1. Schließe World of Tanks.\n2. Prüfe, ob der Spielordner WorldOfTanks.exe enthält.\n3. Wähle die Module und klicke auf Installieren.\n\nDateien, die mit L4mp in Konflikt stehen, werden in den Ordner L4mp-varukoopiad im Spielordner verschoben, nichts wird gelöscht. Vorhandene L4mp-Einstellungen bleiben erhalten.\n\nNetzwerknutzung durch Module: Win Rate sendet Konto-IDs aus der Gefechtsliste an die öffentliche Wargaming-API, um Siegraten abzurufen. Battle Ratings sendet deine Konto-ID für die Garagenstatistik an die öffentliche Wargaming-API und lädt Referenztabellen pro Fahrzeug von XVM (WN8) und Tomato.gg (WNX); diese Downloads enthalten keine Spieler-Konto-IDs. Der Installer selbst nutzt das Netzwerk nicht.",
		3: "1. Закройте World of Tanks.\n2. Убедитесь, что в папке игры есть WorldOfTanks.exe.\n3. Выберите моды и нажмите «Установить».\n\nФайлы, конфликтующие с L4mp, перемещаются в папку L4mp-varukoopiad внутри папки игры, ничего не удаляется. Существующие настройки L4mp сохраняются.\n\nИспользование сети модами: Win Rate отправляет идентификаторы аккаунтов из списка участников боя в открытый API Wargaming, чтобы получить проценты побед. Battle Ratings отправляет идентификатор вашего аккаунта в открытый API Wargaming для статистики ангара и загружает таблицы ожидаемых значений с XVM (WN8) и Tomato.gg (WNX); в этих загрузках нет идентификаторов игроков. Сам установщик сеть не использует.",
		4: "1. Sulge World of Tanks.\n2. Kontrolli, et mängukaustas on WorldOfTanks.exe.\n3. Vali moodulid ja vajuta Paigalda.\n\nL4mpiga konfliktis olevad failid tõstetakse mängukausta kausta L4mp-varukoopiad, midagi ei kustutata. Olemasolevad L4mp seaded säilivad.\n\nMoodulite võrgukasutus: Win Rate saadab lahingunimekirja konto-ID-d Wargamingu avalikku API-sse võiduprotsentide pärimiseks. Battle Ratings saadab sinu konto-ID Wargamingu avalikku API-sse garaaži statistika jaoks ning laadib XVM-ist (WN8) ja Tomato.gg-st (WNX) tankipõhised võrdlustabelid; neis allalaadimistes pole mängijate konto-ID-sid. Paigaldaja ise võrku ei kasuta.",
	}[lang]
}

const licenseText = "L4mp Modpack - Personal Use License\nCopyright (c) 2026 the respective L4mp rights holders. All rights reserved.\n\nScope\nThese terms cover the original material in this release for which L4mp holds the necessary rights, including original mod code, installer code, artwork, documentation, and the compilation of the pack.\n\nPermission\nIf you receive this release through an authorized channel, you may install and use it for your own personal, non-commercial gameplay.\n\nRedistribution and other modpacks\nPrior written permission from the applicable L4mp rights holder is required to redistribute, upload, mirror, sell, sublicense, or share the pack or any covered part of it, whether as supplied or modified. This applies to public and private distribution, whether free or paid. Prior written permission is also required to include or reuse covered material in another modpack. You may share a link to an authorized download.\n\nThird-party material\nThird-party material, including OpenWG Gameface and any Wargaming code, resources, or trademarks, remains subject to its applicable terms. These terms do not restrict rights granted by third-party licenses. OpenWG Gameface is included under the MIT License, Copyright (c) 2024-2026 Andrii Andruschyshyn.\n\nStatutory rights\nNothing in these terms limits rights that cannot lawfully be restricted."

func main() {
	runtime.LockOSThread()
	pSetProcessDPIAware.Call()
	if d, _, _ := pGetDpiForSystem.Call(); d >= 96 {
		dpi = int(d)
	}
	// installer is drawn 30 % larger than the system scale, so the text is easier to read;
	// the window is kept within the screen height
	dpi = dpi * 130 / 100
	if sy, _, _ := pGetSystemMetrics.Call(SM_CYSCREEN); sy > 0 {
		for dpi > 96 && sc(600)+sc(90) > int(sy) {
			dpi -= 2
		}
	}
	pCoInitializeEx.Call(0, 2)
	h, _, _ := pGetModuleHandleW.Call(0)
	hInst = h
	registerClass()
	app.run()
}

func (a *App) run() {
	cw, ch := a.clientSize()
	w := newWin("L4mp Installer "+appVer+" | WoT EU "+gameVer, cw, ch, 0, WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX)
	a.main = w
	w.draw = a.layoutDraw
	w.click = a.onClick
	w.wheel = func(w *Win, delta, x, y int) {
		if inR(a.listR, x, y-sc(0)) || true {
			a.scroll -= delta / 120 * sc(22)
			w.redraw()
		}
	}
	w.edit = addEdit(w, defaultGameDir(), 10, 10, 100, sc(24))
	w.onClose = func(*Win) { a.saveSettings(); pPostQuitMessage.Call(0) }
	if r, _, _ := pGetUILang.Call(); r != 0 {
		switch r & 0x3ff {
		case 0x15:
			lang = 1
		case 0x07:
			lang = 2
		case 0x19:
			lang = 3
		case 0x25:
			lang = 4
		}
	}
	if ok, g := a.loadSettings(); ok {
		if g != "" {
			setText(w.edit, g)
		}
	} else {
		chooseLanguage(w)
	}
	pShowWindow.Call(w.hwnd, SW_SHOW)
	var m MSG
	for {
		r, _, _ := pGetMessageW.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
		if int32(r) <= 0 {
			break
		}
		pTranslateMessage.Call(uintptr(unsafe.Pointer(&m)))
		pDispatchMessageW.Call(uintptr(unsafe.Pointer(&m)))
	}
	os.Exit(0)
}

func defaultGameDir() string {
	for _, p := range []string{`C:\Games\World_of_Tanks_EU`, `C:\Games\World_of_Tanks`, `C:\Program Files (x86)\World_of_Tanks_EU`} {
		if _, err := os.Stat(p + `\WorldOfTanks.exe`); err == nil {
			return p
		}
	}
	return `C:\Games\World_of_Tanks_EU`
}

var _ = strings.TrimSpace
