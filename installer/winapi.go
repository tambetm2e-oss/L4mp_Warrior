package main

import (
	"syscall"
	"unsafe"
)

var (
	user32   = syscall.NewLazyDLL("user32.dll")
	gdi32    = syscall.NewLazyDLL("gdi32.dll")
	kernel32 = syscall.NewLazyDLL("kernel32.dll")
	comdlg32 = syscall.NewLazyDLL("comdlg32.dll")
	shell32  = syscall.NewLazyDLL("shell32.dll")
	ole32    = syscall.NewLazyDLL("ole32.dll")
	dwmapi   = syscall.NewLazyDLL("dwmapi.dll")
)

func p(d *syscall.LazyDLL, n string) *syscall.LazyProc { return d.NewProc(n) }

var (
	pRegisterClassExW   = p(user32, "RegisterClassExW")
	pCreateWindowExW    = p(user32, "CreateWindowExW")
	pDefWindowProcW     = p(user32, "DefWindowProcW")
	pGetMessageW        = p(user32, "GetMessageW")
	pTranslateMessage   = p(user32, "TranslateMessage")
	pDispatchMessageW   = p(user32, "DispatchMessageW")
	pPostQuitMessage    = p(user32, "PostQuitMessage")
	pShowWindow         = p(user32, "ShowWindow")
	pInvalidateRect     = p(user32, "InvalidateRect")
	pBeginPaint         = p(user32, "BeginPaint")
	pEndPaint           = p(user32, "EndPaint")
	pGetClientRect      = p(user32, "GetClientRect")
	pLoadCursorW        = p(user32, "LoadCursorW")
	pSetCursor          = p(user32, "SetCursor")
	pDestroyWindow      = p(user32, "DestroyWindow")
	pEnableWindow       = p(user32, "EnableWindow")
	pSetWindowTextW     = p(user32, "SetWindowTextW")
	pGetWindowTextW     = p(user32, "GetWindowTextW")
	pGetWindowTextLenW  = p(user32, "GetWindowTextLengthW")
	pMoveWindow         = p(user32, "MoveWindow")
	pSendMessageW       = p(user32, "SendMessageW")
	pTrackMouseEvent    = p(user32, "TrackMouseEvent")
	pSetProcessDPIAware = p(user32, "SetProcessDPIAware")
	pGetDpiForSystem    = p(user32, "GetDpiForSystem")
	pGetSystemMetrics   = p(user32, "GetSystemMetrics")
	pAdjustWindowRectEx = p(user32, "AdjustWindowRectEx")
	pSetFocus           = p(user32, "SetFocus")
	pDrawTextW          = p(user32, "DrawTextW")
	pFillRect           = p(user32, "FillRect")
	pMessageBoxW        = p(user32, "MessageBoxW")
	pCreatePopupMenu    = p(user32, "CreatePopupMenu")
	pAppendMenuW        = p(user32, "AppendMenuW")
	pTrackPopupMenu     = p(user32, "TrackPopupMenu")
	pDestroyMenu        = p(user32, "DestroyMenu")
	pSetForegroundWnd   = p(user32, "SetForegroundWindow")
	pClientToScreen     = p(user32, "ClientToScreen")
	pGetWindowRect      = p(user32, "GetWindowRect")
	pSetTimer           = p(user32, "SetTimer")
	pKillTimer          = p(user32, "KillTimer")
	pIsWindow           = p(user32, "IsWindow")
	pCreateIconIndirect = p(user32, "CreateIconIndirect")
	pGetUILang          = p(kernel32, "GetUserDefaultUILanguage")
	pSetCapture         = p(user32, "SetCapture")
	pReleaseCapture     = p(user32, "ReleaseCapture")
	pPeekMessageW       = p(user32, "PeekMessageW")

	pShellExecuteW         = p(shell32, "ShellExecuteW")
	pSHBrowseForFolderW    = p(shell32, "SHBrowseForFolderW")
	pSHGetPathFromIDListW  = p(shell32, "SHGetPathFromIDListW")
	pCoTaskMemFree         = p(ole32, "CoTaskMemFree")
	pCoInitializeEx        = p(ole32, "CoInitializeEx")
	pChooseColorW          = p(comdlg32, "ChooseColorW")
	pGetModuleHandleW      = p(kernel32, "GetModuleHandleW")
	pDwmSetWindowAttribute = p(dwmapi, "DwmSetWindowAttribute")

	pCreateFontW         = p(gdi32, "CreateFontW")
	pSelectObject        = p(gdi32, "SelectObject")
	pDeleteObject        = p(gdi32, "DeleteObject")
	pCreateSolidBrush    = p(gdi32, "CreateSolidBrush")
	pSetTextColor        = p(gdi32, "SetTextColor")
	pSetBkMode           = p(gdi32, "SetBkMode")
	pSetBkColor          = p(gdi32, "SetBkColor")
	pCreateCompatibleDC  = p(gdi32, "CreateCompatibleDC")
	pCreateCompatibleBmp = p(gdi32, "CreateCompatibleBitmap")
	pBitBlt              = p(gdi32, "BitBlt")
	pDeleteDC            = p(gdi32, "DeleteDC")
	pCreateDIBSection    = p(gdi32, "CreateDIBSection")
	pRoundRect           = p(gdi32, "RoundRect")
	pCreatePen           = p(gdi32, "CreatePen")
	pEllipse             = p(gdi32, "Ellipse")
	pMoveToEx            = p(gdi32, "MoveToEx")
	pLineTo              = p(gdi32, "LineTo")
	pCreateBitmap        = p(gdi32, "CreateBitmap")
	pGetStockObject      = p(gdi32, "GetStockObject")
)

type POINT struct{ X, Y int32 }
type RECT struct{ Left, Top, Right, Bottom int32 }
type MSG struct {
	Hwnd    uintptr
	Message uint32
	WParam  uintptr
	LParam  uintptr
	Time    uint32
	Pt      POINT
}
type WNDCLASSEX struct {
	Size       uint32
	Style      uint32
	WndProc    uintptr
	ClsExtra   int32
	WndExtra   int32
	Instance   uintptr
	Icon       uintptr
	Cursor     uintptr
	Background uintptr
	MenuName   *uint16
	ClassName  *uint16
	IconSm     uintptr
}
type PAINTSTRUCT struct {
	Hdc      uintptr
	Erase    int32
	Rc       RECT
	Restore  int32
	IncUpd   int32
	Reserved [32]byte
}
type TRACKMOUSEEVENT struct {
	Size    uint32
	Flags   uint32
	Hwnd    uintptr
	HoverMs uint32
}
type BITMAPINFOHEADER struct {
	Size          uint32
	Width, Height int32
	Planes, Bits  uint16
	Compression   uint32
	SizeImage     uint32
	XPels, YPels  int32
	ClrUsed       uint32
	ClrImportant  uint32
}
type CHOOSECOLOR struct {
	StructSize uint32
	Owner      uintptr
	Instance   uintptr
	RgbResult  uint32
	CustColors *uint32
	Flags      uint32
	CustData   uintptr
	Hook       uintptr
	Template   *uint16
}
type BROWSEINFO struct {
	Owner   uintptr
	Root    uintptr
	Display *uint16
	Title   *uint16
	Flags   uint32
	Fn      uintptr
	LParam  uintptr
	Image   int32
}
type ICONINFO struct {
	IsIcon int32
	XHot   uint32
	YHot   uint32
	Mask   uintptr
	Color  uintptr
}

const (
	WM_DESTROY      = 0x0002
	WM_CLOSE        = 0x0010
	WM_PAINT        = 0x000F
	WM_ERASEBKGND   = 0x0014
	WM_SETCURSOR    = 0x0020
	WM_SETFONT      = 0x0030
	WM_MOUSEMOVE    = 0x0200
	WM_LBUTTONDOWN  = 0x0201
	WM_LBUTTONUP    = 0x0202
	WM_MOUSEWHEEL   = 0x020A
	WM_MOUSELEAVE   = 0x02A3
	WM_CTLCOLOREDIT = 0x0133
	WM_TIMER        = 0x0113
	WM_KEYDOWN      = 0x0100
	WM_USER         = 0x0400

	WS_OVERLAPPED    = 0x00000000
	WS_CAPTION       = 0x00C00000
	WS_SYSMENU       = 0x00080000
	WS_MINIMIZEBOX   = 0x00020000
	WS_CHILD         = 0x40000000
	WS_VISIBLE       = 0x10000000
	WS_BORDER        = 0x00800000
	WS_CLIPCHILDREN  = 0x02000000
	ES_AUTOHSCROLL   = 0x0080
	WS_EX_CLIENTEDGE = 0x200

	SW_SHOW     = 5
	CS_HREDRAW  = 2
	CS_VREDRAW  = 1
	IDC_ARROW   = 32512
	IDC_HAND    = 32649
	TME_LEAVE   = 2
	TRANSPARENT = 1

	DT_LEFT         = 0x0
	DT_CENTER       = 0x1
	DT_RIGHT        = 0x2
	DT_VCENTER      = 0x4
	DT_WORDBREAK    = 0x10
	DT_SINGLELINE   = 0x20
	DT_NOPREFIX     = 0x800
	DT_CALCRECT     = 0x400
	DT_END_ELLIPSIS = 0x8000

	SRCCOPY              = 0x00CC0020
	PS_SOLID             = 0
	NULL_BRUSH           = 5
	NULL_PEN             = 8
	TPM_RETURNCMD        = 0x100
	TPM_LEFTALIGN        = 0
	MF_STRING            = 0
	MF_CHECKED           = 8
	MB_OK                = 0
	MB_ICONERROR         = 0x10
	MB_ICONINFORMATION   = 0x40
	MB_YESNO             = 4
	MB_ICONQUESTION      = 0x20
	IDYES                = 6
	CC_RGBINIT           = 1
	CC_FULLOPEN          = 2
	BIF_RETURNONLYFSDIRS = 1
	BIF_NEWDIALOGSTYLE   = 0x40
	SM_CXSCREEN          = 0
	SM_CYSCREEN          = 1
	WM_GETFONT           = 0x31
	EM_SETSEL            = 0xB1
)

func u16(s string) *uint16   { r, _ := syscall.UTF16PtrFromString(s); return r }
func wp(n int) uintptr       { return uintptr(n) }
func rgb(r, g, b int) uint32 { return uint32(r) | uint32(g)<<8 | uint32(b)<<16 }
func lo(l uintptr) int       { return int(int16(l & 0xFFFF)) }
func hi(l uintptr) int       { return int(int16((l >> 16) & 0xFFFF)) }

func getText(h uintptr) string {
	n, _, _ := pGetWindowTextLenW.Call(h)
	buf := make([]uint16, n+2)
	pGetWindowTextW.Call(h, uintptr(unsafe.Pointer(&buf[0])), n+1)
	return syscall.UTF16ToString(buf)
}
func setText(h uintptr, s string) { pSetWindowTextW.Call(h, uintptr(unsafe.Pointer(u16(s)))) }
