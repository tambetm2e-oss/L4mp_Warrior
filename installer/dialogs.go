package main

import (
	"fmt"
	"image/color"
	"strings"
	"sync"
)

const dlgStyle = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU

func measureText(width int, s string, size int) int {
	mem, _, _ := pCreateCompatibleDC.Call(0)
	d := &DC{hdc: mem}
	h := d.measure(width, s, size, false)
	pDeleteDC.Call(mem)
	return h
}

func showText(parent *Win, title, body string) {
	cw := sc(480)
	pad := sc(18)
	th := measureText(cw-2*pad, body, 9)
	if th > sc(520) {
		th = sc(520)
	}
	ch := pad + th + pad + sc(32) + pad
	d := newWin(title, cw, ch, parent.hwnd, dlgStyle)
	d.draw = func(w *Win, dc *DC) {
		dc.text(R(pad, pad, cw-2*pad, th), body, cText, 9, false, DT_LEFT|DT_WORDBREAK)
		dc.button(R(cw-pad-sc(90), ch-pad-sc(30), sc(90), sc(30)), T("close"), 1, false, 9)
	}
	d.click = func(w *Win, id int) { pSendMessageW.Call(w.hwnd, WM_CLOSE, 0, 0) }
	runModal(parent, d)
}

func showImage(parent *Win, m *Module) {
	im := loadImg(m.Preview)
	if im == nil {
		return
	}
	cw := sc(520)
	pad := sc(16)
	iw := cw - 2*pad
	ih := iw * im.Bounds().Dy() / im.Bounds().Dx()
	if im.Bounds().Dx() < iw/2 { // small tall previews: keep readable size
		iw = im.Bounds().Dx()
		ih = im.Bounds().Dy()
	}
	if ih > sc(420) {
		iw = iw * sc(420) / ih
		ih = sc(420)
	}
	bmp := makeBmp(scaleOver(im, iw, ih, color.RGBA{10, 22, 33, 255}))
	desc := m.Short.t()
	th := measureText(cw-2*pad, desc, 9)
	ch := pad + th + sc(10) + ih + pad + sc(30) + pad
	d := newWin(m.Name.t(), cw, ch, parent.hwnd, dlgStyle)
	d.draw = func(w *Win, dc *DC) {
		dc.text(R(pad, pad, cw-2*pad, th), desc, cText, 9, false, DT_LEFT|DT_WORDBREAK)
		dc.bitmap(bmp, (cw-iw)/2, pad+th+sc(10))
		dc.button(R(cw-pad-sc(90), ch-pad-sc(30), sc(90), sc(30)), T("close"), 1, false, 9)
	}
	d.click = func(w *Win, id int) { pSendMessageW.Call(w.hwnd, WM_CLOSE, 0, 0) }
	runModal(parent, d)
}

func (a *App) distDialog(parent *Win) {
	cw, ch := sc(400), sc(250)
	size, col := a.distSize, a.distColor
	d := newWin(mods[a.sel].Name.t(), cw, ch, parent.hwnd, dlgStyle)
	pad := sc(18)
	d.draw = func(w *Win, dc *DC) {
		pb := R(pad, pad, cw-2*pad, sc(80))
		dc.box(pb, cPanel, cBorder, 4)
		dc.text(pb, "125 m", col, size, true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		y := pad + sc(96)
		dc.text(R(pad, y, sc(150), sc(26)), T("textSize"), cText, 9, false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		dc.button(R(cw-pad-sc(130), y, sc(30), sc(26)), "−", 1, false, 10)
		dc.text(R(cw-pad-sc(96), y, sc(34), sc(26)), fmt.Sprint(size), cText, 10, true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		dc.button(R(cw-pad-sc(60), y, sc(30), sc(26)), "+", 2, false, 10)
		y += sc(36)
		dc.text(R(pad, y, sc(150), sc(26)), T("textCol"), cText, 9, false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		dc.box(R(cw-pad-sc(130), y+sc(2), sc(22), sc(22)), col, cBorder, 3)
		dc.button(R(cw-pad-sc(100), y, sc(100), sc(26)), "…", 3, false, 10)
		y += sc(44)
		dc.text(R(pad, y+sc(4), sc(200), sc(20)), T("l4mpMod"), cMuted, 8, false, DT_LEFT|DT_SINGLELINE)
		dc.button(R(cw-pad-sc(100), y, sc(100), sc(30)), T("apply"), 4, true, 9)
	}
	d.click = func(w *Win, id int) {
		switch id {
		case 1:
			if size > 8 {
				size--
			}
		case 2:
			if size < 40 {
				size++
			}
		case 3:
			if c, ok := pickColor(w, col); ok {
				col = c
			}
		case 4:
			a.distSize, a.distColor = size, col
			pSendMessageW.Call(w.hwnd, WM_CLOSE, 0, 0)
			return
		}
		w.redraw()
	}
	runModal(parent, d)
}

func chooseLanguage(parent *Win) {
	cw := sc(380)
	pad := sc(20)
	ch := pad + sc(44) + 5*sc(34) + sc(40) + pad
	d := newWin("L4mp", cw, ch, 0, dlgStyle)
	d.draw = func(w *Win, dc *DC) {
		dc.text(R(pad, pad, cw-2*pad, sc(40)), "L4mp | Language / Keel / Język / Sprache / Язык", cText, 10, true, DT_CENTER|DT_VCENTER|DT_WORDBREAK)
		y := pad + sc(48)
		for i, n := range langNames {
			r := R(pad, y, cw-2*pad, sc(28))
			dc.button(r, n, 100+i, i == lang, 10)
			y += sc(34)
		}
		dc.button(R(cw-pad-sc(120), y+sc(6), sc(120), sc(30)), T("cont"), 1, false, 9)
	}
	d.click = func(w *Win, id int) {
		if id >= 100 {
			lang = id - 100
			w.redraw()
			return
		}
		pSendMessageW.Call(w.hwnd, WM_CLOSE, 0, 0)
	}
	runModal(nil, d)
}

func hsv(h, s, v float64) uint32 {
	c := v * s
	hh := h / 60
	x := c * (1 - abs(mod2(hh)-1))
	var r, g, b float64
	switch int(hh) {
	case 0:
		r, g, b = c, x, 0
	case 1:
		r, g, b = x, c, 0
	case 2:
		r, g, b = 0, c, x
	case 3:
		r, g, b = 0, x, c
	case 4:
		r, g, b = x, 0, c
	default:
		r, g, b = c, 0, x
	}
	m := v - c
	return rgb(int((r+m)*255+0.5), int((g+m)*255+0.5), int((b+m)*255+0.5))
}
func abs(f float64) float64 {
	if f < 0 {
		return -f
	}
	return f
}
func mod2(f float64) float64 {
	for f >= 2 {
		f -= 2
	}
	return f
}

func palette() []uint32 {
	var p []uint32
	for _, g := range []int{255, 224, 192, 160, 128, 96, 64, 0} {
		p = append(p, rgb(g, g, g))
	}
	for _, sv := range [][2]float64{{1, 1}, {1, 0.7}, {0.5, 1}, {0.6, 0.6}} {
		for _, h := range []float64{0, 30, 55, 120, 175, 210, 270, 320} {
			p = append(p, hsv(h, sv[0], sv[1]))
		}
	}
	return p
}

// own colour picker so that all labels follow the installer language
func pickColor(parent *Win, start uint32) (uint32, bool) {
	cw, ch := sc(380), sc(372)
	pad := sc(16)
	r, g, b := int(start&255), int(start>>8&255), int(start>>16&255)
	ok := false
	pal := palette()
	d := newWin(T("colTitle"), cw, ch, parent.hwnd, dlgStyle)
	sw := sc(30)
	trackX, trackW := pad+sc(70), cw-2*pad-sc(70)-sc(40)
	trackY := func(i int) int { return pad + 5*(sw+sc(4)) + sc(14) + i*sc(30) }
	d.draw = func(w *Win, dc *DC) {
		for i, c := range pal {
			x, y := pad+(i%8)*(sw+sc(4)), pad+(i/8)*(sw+sc(4))
			rc := R(x, y, sw, sw)
			dc.box(rc, c, cBorder, 3)
			w.hits = append(w.hits, Hit{rc, 100 + i})
		}
		px := pad + 8*(sw+sc(4)) + sc(4)
		dc.box(R(px, pad, cw-px-pad, 2*sw), rgb(r, g, b), cBorder, 4)
		dc.text(R(px, pad+2*sw+sc(4), cw-px-pad, sc(20)), fmt.Sprintf("#%02X%02X%02X", r, g, b), cMuted, 9, false, DT_CENTER|DT_SINGLELINE)
		names := []string{T("red"), T("green"), T("blue")}
		vals := []int{r, g, b}
		for i := 0; i < 3; i++ {
			y := trackY(i)
			dc.text(R(pad, y-sc(4), sc(66), sc(22)), names[i], cText, 9, false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
			tr := R(trackX, y, trackW, sc(14))
			dc.box(tr, cPanel, cBorder, 4)
			fillW := trackW * vals[i] / 255
			if fillW > 0 {
				dc.box(R(trackX, y, fillW, sc(14)), cGreen, cGreen, 4)
			}
			knob := R(trackX+fillW-sc(5), y-sc(3), sc(10), sc(20))
			dc.box(knob, cText, cBorder, 3)
			w.hits = append(w.hits, Hit{R(trackX-sc(6), y-sc(6), trackW+sc(12), sc(26)), 201 + i})
			dc.text(R(trackX+trackW+sc(6), y-sc(4), sc(34), sc(22)), fmt.Sprint(vals[i]), cText, 9, false, DT_RIGHT|DT_VCENTER|DT_SINGLELINE)
		}
		by := ch - pad - sc(30)
		dc.button(R(cw-pad-sc(200), by, sc(96), sc(30)), T("ok"), 1, true, 9)
		dc.button(R(cw-pad-sc(96), by, sc(96), sc(30)), T("cancel"), 2, false, 9)
	}
	d.click = func(w *Win, id int) {
		switch {
		case id >= 100 && id < 200:
			c := pal[id-100]
			r, g, b = int(c&255), int(c>>8&255), int(c>>16&255)
		case id == 1:
			ok = true
			pSendMessageW.Call(w.hwnd, WM_CLOSE, 0, 0)
			return
		case id == 2:
			pSendMessageW.Call(w.hwnd, WM_CLOSE, 0, 0)
			return
		}
		w.redraw()
	}
	d.drag = func(w *Win, id, x, y int) {
		if id < 201 || id > 203 {
			return
		}
		v := (x - trackX) * 255 / trackW
		if v < 0 {
			v = 0
		}
		if v > 255 {
			v = 255
		}
		switch id {
		case 201:
			r = v
		case 202:
			g = v
		case 203:
			b = v
		}
		w.redraw()
	}
	runModal(parent, d)
	return rgb(r, g, b), ok
}

func (a *App) runInstall(parent *Win) {
	plan := Plan{Game: strings.TrimSpace(getText(parent.edit)), On: map[string]bool{}, Reticle: a.reticle, Zoom: a.zoom, HpCb: a.hpCb, DistSize: a.distSize, DistColor: a.distColor}
	for _, m := range mods {
		plan.On[m.ID] = m.On && m.Avail
	}
	cw, ch := sc(520), sc(400)
	pad := sc(16)
	var mu sync.Mutex
	var lines []string
	done := false
	var failure string
	var backup string
	d := newWin(T("installing"), cw, ch, parent.hwnd, dlgStyle)
	d.noClose = func() bool { mu.Lock(); defer mu.Unlock(); return !done }
	inst := &Inst{Plan: plan}
	inst.log = func(s string) {
		mu.Lock()
		lines = append(lines, s)
		mu.Unlock()
		d.redraw()
	}
	d.draw = func(w *Win, dc *DC) {
		mu.Lock()
		defer mu.Unlock()
		title := T("installing")
		col := cText
		if done {
			title, col = T("doneTitle"), cGreen
			if failure != "" {
				title, col = T("failTitle"), rgb(240, 120, 100)
			}
		}
		dc.text(R(pad, pad, cw-2*pad, sc(24)), title, col, 12, true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		box := R(pad, pad+sc(32), cw-2*pad, ch-pad*2-sc(32)-sc(44))
		dc.box(box, cPanel, cBorder, 4)
		lh := sc(16)
		n := (int(box.Bottom-box.Top) - sc(12)) / lh
		start := 0
		if len(lines) > n {
			start = len(lines) - n
		}
		y := int(box.Top) + sc(6)
		for _, l := range lines[start:] {
			dc.text(R(int(box.Left)+sc(8), y, int(box.Right-box.Left)-sc(16), lh), l, cMuted, 8, false, DT_LEFT|DT_SINGLELINE|DT_END_ELLIPSIS)
			y += lh
		}
		if done {
			msg := T("doneText")
			if failure != "" {
				msg = failure
			}
			if backup != "" {
				msg += "\n" + T("backupDir") + ": " + backup
			}
			dc.text(R(pad, ch-pad-sc(36), cw-2*pad-sc(110), sc(40)), msg, cText, 8, false, DT_LEFT|DT_VCENTER|DT_WORDBREAK)
			dc.button(R(cw-pad-sc(100), ch-pad-sc(30), sc(100), sc(30)), T("finish"), 1, true, 9)
		}
	}
	d.click = func(w *Win, id int) {
		mu.Lock()
		ok := done
		mu.Unlock()
		if ok {
			pSendMessageW.Call(w.hwnd, WM_CLOSE, 0, 0)
		}
	}
	go func() {
		err := inst.Run()
		mu.Lock()
		if err != nil {
			failure = err.Error()
		}
		backup = inst.backup
		done = true
		mu.Unlock()
		d.redraw()
	}()
	runModal(parent, d)
	mu.Lock()
	fin := done && failure == ""
	mu.Unlock()
	if fin {
		pSendMessageW.Call(parent.hwnd, WM_CLOSE, 0, 0)
	}
}
