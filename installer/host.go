package main

import (
	"fmt"
	"image"
	"image/color"
	"image/draw"
	"syscall"
	"unsafe"
)

var dpi = 96

func sc(n int) int { return n * dpi / 96 }

// palette
var (
	cBg     = rgb(10, 22, 33)
	cPanel  = rgb(14, 32, 46)
	cBorder = rgb(28, 54, 72)
	cText   = rgb(214, 224, 232)
	cMuted  = rgb(138, 160, 176)
	cGreen  = rgb(139, 198, 63)
	cBtn    = rgb(18, 42, 60)
	cBtnHot = rgb(28, 64, 90)
	cGreenD = rgb(18, 30, 8)
	cSel    = rgb(22, 52, 72)
)

type Hit struct {
	R  RECT
	ID int
}

type Win struct {
	hwnd    uintptr
	w, h    int // client px
	hits    []Hit
	hover   int
	tracked bool
	closed  bool
	draw    func(w *Win, d *DC)
	click   func(w *Win, id int)
	wheel   func(w *Win, delta int, x, y int)
	cursorH bool
	edit    uintptr
	onClose func(w *Win)
	drag    func(w *Win, id, x, y int)
	capID   int
	noClose func() bool
}

var wins = map[uintptr]*Win{}
var fonts = map[string]uintptr{}
var brushes = map[uint32]uintptr{}

func font(size int, bold bool) uintptr {
	k := fmt.Sprintf("%d/%v/%d", size, bold, dpi)
	if f, ok := fonts[k]; ok {
		return f
	}
	wgt := 400
	if bold {
		wgt = 700
	}
	h := -(size * dpi / 72)
	f, _, _ := pCreateFontW.Call(uintptr(int64(h)), 0, 0, 0, uintptr(wgt), 0, 0, 0, 1, 0, 0, 5, 0, uintptr(unsafe.Pointer(u16("Segoe UI"))))
	fonts[k] = f
	return f
}

func brush(c uint32) uintptr {
	if b, ok := brushes[c]; ok {
		return b
	}
	b, _, _ := pCreateSolidBrush.Call(uintptr(c))
	brushes[c] = b
	return b
}

type DC struct {
	hdc uintptr
	w   *Win
}

func (d *DC) rect(r RECT, c uint32) { pFillRect.Call(d.hdc, uintptr(unsafe.Pointer(&r)), brush(c)) }
func (d *DC) box(r RECT, fill, border uint32, rad int) {
	pen, _, _ := pCreatePen.Call(PS_SOLID, 1, uintptr(border))
	op, _, _ := pSelectObject.Call(d.hdc, pen)
	ob, _, _ := pSelectObject.Call(d.hdc, brush(fill))
	pRoundRect.Call(d.hdc, uintptr(r.Left), uintptr(r.Top), uintptr(r.Right), uintptr(r.Bottom), uintptr(rad), uintptr(rad))
	pSelectObject.Call(d.hdc, op)
	pSelectObject.Call(d.hdc, ob)
	pDeleteObject.Call(pen)
}
func (d *DC) text(r RECT, s string, c uint32, size int, bold bool, flags uintptr) {
	pSetBkMode.Call(d.hdc, TRANSPARENT)
	pSetTextColor.Call(d.hdc, uintptr(c))
	of, _, _ := pSelectObject.Call(d.hdc, font(size, bold))
	ws := syscall.StringToUTF16(s)
	pDrawTextW.Call(d.hdc, uintptr(unsafe.Pointer(&ws[0])), uintptr(len(ws)-1), uintptr(unsafe.Pointer(&r)), flags|DT_NOPREFIX)
	pSelectObject.Call(d.hdc, of)
}
func (d *DC) measure(width int, s string, size int, bold bool) int {
	r := RECT{0, 0, int32(width), 0}
	pSetBkMode.Call(d.hdc, TRANSPARENT)
	of, _, _ := pSelectObject.Call(d.hdc, font(size, bold))
	ws := syscall.StringToUTF16(s)
	pDrawTextW.Call(d.hdc, uintptr(unsafe.Pointer(&ws[0])), uintptr(len(ws)-1), uintptr(unsafe.Pointer(&r)), DT_CALCRECT|DT_WORDBREAK|DT_NOPREFIX)
	pSelectObject.Call(d.hdc, of)
	return int(r.Bottom)
}
func (d *DC) ellipse(r RECT, fill, border uint32) {
	pen, _, _ := pCreatePen.Call(PS_SOLID, 1, uintptr(border))
	op, _, _ := pSelectObject.Call(d.hdc, pen)
	ob, _, _ := pSelectObject.Call(d.hdc, brush(fill))
	pEllipse.Call(d.hdc, uintptr(r.Left), uintptr(r.Top), uintptr(r.Right), uintptr(r.Bottom))
	pSelectObject.Call(d.hdc, op)
	pSelectObject.Call(d.hdc, ob)
	pDeleteObject.Call(pen)
}
func (d *DC) line(x1, y1, x2, y2 int, c uint32, wd int) {
	pen, _, _ := pCreatePen.Call(PS_SOLID, uintptr(wd), uintptr(c))
	op, _, _ := pSelectObject.Call(d.hdc, pen)
	pMoveToEx.Call(d.hdc, uintptr(x1), uintptr(y1), 0)
	pLineTo.Call(d.hdc, uintptr(x2), uintptr(y2))
	pSelectObject.Call(d.hdc, op)
	pDeleteObject.Call(pen)
}
func (d *DC) bitmap(b *Bmp, x, y int) {
	mem, _, _ := pCreateCompatibleDC.Call(d.hdc)
	old, _, _ := pSelectObject.Call(mem, b.h)
	pBitBlt.Call(d.hdc, uintptr(x), uintptr(y), uintptr(b.w), uintptr(b.h2), mem, 0, 0, SRCCOPY)
	pSelectObject.Call(mem, old)
	pDeleteDC.Call(mem)
}

func R(x, y, w, h int) RECT { return RECT{int32(x), int32(y), int32(x + w), int32(y + h)} }
func inR(r RECT, x, y int) bool {
	return x >= int(r.Left) && x < int(r.Right) && y >= int(r.Top) && y < int(r.Bottom)
}

// button: registers hit and draws
func (d *DC) button(r RECT, label string, id int, primary bool, size int) {
	hot := d.w.hover == id
	fill, txt, bd := cBtn, cText, cBorder
	if hot {
		fill = cBtnHot
	}
	if primary {
		fill, txt, bd = cGreen, cGreenD, cGreen
		if hot {
			fill = rgb(160, 220, 80)
		}
	}
	d.box(r, fill, bd, 4)
	d.text(r, label, txt, size, primary, DT_CENTER|DT_VCENTER|DT_SINGLELINE|DT_END_ELLIPSIS)
	d.w.hits = append(d.w.hits, Hit{r, id})
}

// ---------- bitmaps -----------
type Bmp struct {
	h     uintptr
	w, h2 int
}

func toRGBA(img image.Image) *image.RGBA {
	b := img.Bounds()
	r := image.NewRGBA(image.Rect(0, 0, b.Dx(), b.Dy()))
	draw.Draw(r, r.Bounds(), img, b.Min, draw.Src)
	return r
}

// area-average downscale, composited over bg
func scaleOver(src image.Image, dw, dh int, bg color.RGBA) *image.RGBA {
	s := toRGBA(src)
	sw, sh := s.Bounds().Dx(), s.Bounds().Dy()
	out := image.NewRGBA(image.Rect(0, 0, dw, dh))
	for y := 0; y < dh; y++ {
		y0, y1 := y*sh/dh, (y+1)*sh/dh
		if y1 <= y0 {
			y1 = y0 + 1
		}
		for x := 0; x < dw; x++ {
			x0, x1 := x*sw/dw, (x+1)*sw/dw
			if x1 <= x0 {
				x1 = x0 + 1
			}
			var r, g, b, a, n int
			for yy := y0; yy < y1 && yy < sh; yy++ {
				i := yy*s.Stride + x0*4
				for xx := x0; xx < x1 && xx < sw; xx++ {
					r += int(s.Pix[i])
					g += int(s.Pix[i+1])
					b += int(s.Pix[i+2])
					a += int(s.Pix[i+3])
					n++
					i += 4
				}
			}
			if n == 0 {
				n = 1
			}
			r, g, b, a = r/n, g/n, b/n, a/n
			inv := 255 - a
			o := out.PixOffset(x, y)
			out.Pix[o] = uint8(r + int(bg.R)*inv/255)
			out.Pix[o+1] = uint8(g + int(bg.G)*inv/255)
			out.Pix[o+2] = uint8(b + int(bg.B)*inv/255)
			out.Pix[o+3] = 255
		}
	}
	return out
}

func makeBmp(img *image.RGBA) *Bmp {
	w, h := img.Bounds().Dx(), img.Bounds().Dy()
	bi := BITMAPINFOHEADER{Size: 40, Width: int32(w), Height: int32(-h), Planes: 1, Bits: 32}
	var bits uintptr
	hb, _, _ := pCreateDIBSection.Call(0, uintptr(unsafe.Pointer(&bi)), 0, uintptr(unsafe.Pointer(&bits)), 0, 0)
	if hb == 0 || bits == 0 {
		return &Bmp{0, w, h}
	}
	dst := unsafe.Slice((*byte)(unsafe.Pointer(bits)), w*h*4)
	for i := 0; i < w*h; i++ {
		dst[i*4] = img.Pix[i*4+2]
		dst[i*4+1] = img.Pix[i*4+1]
		dst[i*4+2] = img.Pix[i*4]
		dst[i*4+3] = 255
	}
	return &Bmp{hb, w, h}
}

// ---------- window plumbing ----------
var hInst uintptr

const clsName = "L4mpInstWnd"

func wndProc(hwnd, msg, w, l uintptr) uintptr {
	win := wins[hwnd]
	if win == nil {
		r, _, _ := pDefWindowProcW.Call(hwnd, msg, w, l)
		return r
	}
	switch msg {
	case WM_ERASEBKGND:
		return 1
	case WM_PAINT:
		var ps PAINTSTRUCT
		hdc, _, _ := pBeginPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		var rc RECT
		pGetClientRect.Call(hwnd, uintptr(unsafe.Pointer(&rc)))
		win.w, win.h = int(rc.Right), int(rc.Bottom)
		mem, _, _ := pCreateCompatibleDC.Call(hdc)
		bm, _, _ := pCreateCompatibleBmp.Call(hdc, uintptr(win.w), uintptr(win.h))
		ob, _, _ := pSelectObject.Call(mem, bm)
		d := &DC{hdc: mem, w: win}
		win.hits = win.hits[:0]
		d.rect(rc, cBg)
		if win.draw != nil {
			win.draw(win, d)
		}
		pBitBlt.Call(hdc, 0, 0, uintptr(win.w), uintptr(win.h), mem, 0, 0, SRCCOPY)
		pSelectObject.Call(mem, ob)
		pDeleteObject.Call(bm)
		pDeleteDC.Call(mem)
		pEndPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		return 0
	case WM_MOUSEMOVE:
		x, y := lo(l), hi(l)
		id := win.hitAt(x, y)
		if win.capID != 0 && win.drag != nil {
			win.drag(win, win.capID, x, y)
		}
		if !win.tracked {
			t := TRACKMOUSEEVENT{Flags: TME_LEAVE, Hwnd: hwnd}
			t.Size = uint32(unsafe.Sizeof(t))
			pTrackMouseEvent.Call(uintptr(unsafe.Pointer(&t)))
			win.tracked = true
		}
		if id != win.hover {
			win.hover = id
			pInvalidateRect.Call(hwnd, 0, 0)
		}
		return 0
	case WM_MOUSELEAVE:
		win.tracked = false
		if win.hover != 0 {
			win.hover = 0
			pInvalidateRect.Call(hwnd, 0, 0)
		}
		return 0
	case WM_SETCURSOR:
		cur := uintptr(IDC_ARROW)
		if win.hover != 0 {
			cur = IDC_HAND
		}
		c, _, _ := pLoadCursorW.Call(0, cur)
		pSetCursor.Call(c)
		return 1
	case WM_LBUTTONDOWN:
		id := win.hitAt(lo(l), hi(l))
		if id != 0 && win.click != nil {
			win.click(win, id)
		}
		if id != 0 && win.drag != nil {
			win.capID = id
			pSetCapture.Call(hwnd)
			win.drag(win, id, lo(l), hi(l))
		}
		return 0
	case WM_LBUTTONUP:
		if win.capID != 0 {
			win.capID = 0
			pReleaseCapture.Call()
		}
		return 0
	case WM_MOUSEWHEEL:
		if win.wheel != nil {
			var pt POINT
			pt.X, pt.Y = int32(lo(l)), int32(hi(l))
			var rc RECT
			pGetWindowRect.Call(hwnd, uintptr(unsafe.Pointer(&rc)))
			win.wheel(win, hi(w), int(pt.X)-int(rc.Left), int(pt.Y)-int(rc.Top))
		}
		return 0
	case WM_CTLCOLOREDIT:
		pSetTextColor.Call(w, uintptr(cText))
		pSetBkColor.Call(w, uintptr(cPanel))
		return brush(cPanel)
	case WM_CLOSE:
		if win.noClose != nil && win.noClose() {
			return 0
		}
		win.closed = true
		if win.onClose != nil {
			win.onClose(win)
		}
		pDestroyWindow.Call(hwnd)
		return 0
	case WM_DESTROY:
		win.closed = true
		delete(wins, hwnd)
		return 0
	}
	r, _, _ := pDefWindowProcW.Call(hwnd, msg, w, l)
	return r
}

func (w *Win) hitAt(x, y int) int {
	for i := len(w.hits) - 1; i >= 0; i-- {
		if inR(w.hits[i].R, x, y) {
			return w.hits[i].ID
		}
	}
	return 0
}
func (w *Win) redraw() { pInvalidateRect.Call(w.hwnd, 0, 0) }

func registerClass() {
	cb := syscall.NewCallback(wndProc)
	cur, _, _ := pLoadCursorW.Call(0, IDC_ARROW)
	wc := WNDCLASSEX{Size: uint32(unsafe.Sizeof(WNDCLASSEX{})), Style: CS_HREDRAW | CS_VREDRAW, WndProc: cb, Instance: hInst, Cursor: cur, ClassName: u16(clsName)}
	pRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))
}

// create a window with the given client size (px); parent may be 0
func newWin(title string, cw, ch int, parent uintptr, style uintptr) *Win {
	rc := RECT{0, 0, int32(cw), int32(ch)}
	pAdjustWindowRectEx.Call(uintptr(unsafe.Pointer(&rc)), style, 0, 0)
	ww, wh := int(rc.Right-rc.Left), int(rc.Bottom-rc.Top)
	sx, _, _ := pGetSystemMetrics.Call(SM_CXSCREEN)
	sy, _, _ := pGetSystemMetrics.Call(SM_CYSCREEN)
	x, y := (int(sx)-ww)/2, (int(sy)-wh)/2
	if y < 0 {
		y = 0
	}
	if parent != 0 {
		var pr RECT
		pGetWindowRect.Call(parent, uintptr(unsafe.Pointer(&pr)))
		x = int(pr.Left) + (int(pr.Right-pr.Left)-ww)/2
		y = int(pr.Top) + (int(pr.Bottom-pr.Top)-wh)/2
		if y < 0 {
			y = 0
		}
	}
	h, _, _ := pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(u16(clsName))), uintptr(unsafe.Pointer(u16(title))), style|WS_CLIPCHILDREN,
		uintptr(x), uintptr(y), uintptr(ww), uintptr(wh), parent, 0, hInst, 0)
	w := &Win{hwnd: h, w: cw, h: ch}
	wins[h] = w
	dark := uint32(1)
	pDwmSetWindowAttribute.Call(h, 20, uintptr(unsafe.Pointer(&dark)), 4)
	return w
}

func addEdit(parent *Win, text string, x, y, w, h int) uintptr {
	e, _, _ := pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(u16("EDIT"))), uintptr(unsafe.Pointer(u16(text))),
		WS_CHILD|WS_VISIBLE|ES_AUTOHSCROLL, uintptr(x), uintptr(y), uintptr(w), uintptr(h), parent.hwnd, 0, hInst, 0)
	pSendMessageW.Call(e, WM_SETFONT, font(9, false), 1)
	return e
}

// modal: run nested loop until d closed
func runModal(parent, d *Win) {
	if parent != nil {
		pEnableWindow.Call(parent.hwnd, 0)
	}
	pShowWindow.Call(d.hwnd, SW_SHOW)
	var m MSG
	for !d.closed {
		r, _, _ := pGetMessageW.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
		if int32(r) <= 0 {
			pPostQuitMessage.Call(0)
			break
		}
		pTranslateMessage.Call(uintptr(unsafe.Pointer(&m)))
		pDispatchMessageW.Call(uintptr(unsafe.Pointer(&m)))
	}
	if parent != nil {
		pEnableWindow.Call(parent.hwnd, 1)
		pSetForegroundWnd.Call(parent.hwnd)
	}
}

func openURL(u string) {
	pShellExecuteW.Call(0, uintptr(unsafe.Pointer(u16("open"))), uintptr(unsafe.Pointer(u16(u))), 0, 0, SW_SHOW)
}
