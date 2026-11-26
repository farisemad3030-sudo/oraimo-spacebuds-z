//go:build windows

package main

import (
	"fmt"
	"math"
	"runtime"
	"strings"
	"sync"
	"syscall"
	"time"
	"unsafe"
)

// Win32 constants
const (
	wsOverlappedWindow = 0x00CF0000
	wsClipChildren     = 0x02000000
	wsVisible          = 0x10000000
	wsChild            = 0x40000000
	wsTabStop          = 0x00010000
	esAutoHScroll      = 0x0080

	csHRedraw = 0x0002
	csVRedraw = 0x0001

	wmDestroy       = 0x0002
	wmSize          = 0x0005
	wmPaint         = 0x000F
	wmEraseBkgnd    = 0x0014
	wmSetFont       = 0x0030
	wmSetIcon       = 0x0080
	wmCtlColorEdit  = 0x0133
	wmMouseMove     = 0x0200
	wmLButtonDown   = 0x0201
	wmLButtonUp     = 0x0202
	wmMouseWheel    = 0x020A
	wmDpiChanged    = 0x02E0
	wmTimer         = 0x0113
	wmAppState      = 0x8001

	swHide = 0
	swShow = 5

	idcArrow = 32512
	idcHand  = 32649

	imageIcon  = 1
	diNormal   = 0x0003
	psSolid    = 0
	psDash     = 1
	psNull     = 5
	transparentBk = 1

	dtLeft        = 0x00000000
	dtCenter      = 0x00000001
	dtRight       = 0x00000002
	dtVCenter     = 0x00000004
	dtWordBreak   = 0x00000010
	dtSingleLine  = 0x00000020
	dtNoPrefix    = 0x00000800
	dtEndEllipsis = 0x00008000

	mfString     = 0x0000
	mfChecked    = 0x0008
	tpmReturnCmd = 0x0100
	tpmLeftAlign = 0x0000

	srccopy       = 0x00CC0020
	cleartypeQual = 5
	fwNormal      = 400
	fwSemiBold    = 600
	fwBold        = 700
	defaultCharset = 1

	timerAlertHide = 1
	timerVolSend   = 2
	timerEqSend    = 3
)

func rgb(r, g, b byte) uint32 {
	return uint32(r) | (uint32(g) << 8) | (uint32(b) << 16)
}

// OLED color palette (Win32 COLORREF 0x00BBGGRR)
var (
	colBg          = rgb(10, 12, 15)    // #0A0C0F
	colSurface     = rgb(18, 22, 29)    // #12161D
	colElevated    = rgb(24, 30, 39)    // #181E27
	colHover       = rgb(30, 38, 51)    // #1E2633
	colBorder      = rgb(36, 44, 58)    // #242C3A
	colBorderStr   = rgb(52, 64, 84)    // #344054
	colText        = rgb(238, 242, 247) // #EEF2F7
	colMuted       = rgb(146, 160, 181) // #92A0B5
	colDisabled    = rgb(92, 104, 122)  // #5C687A
	colAccent      = rgb(194, 255, 46)  // #C2FF2E
	colAccentDim   = rgb(33, 45, 20)    // #212D14
	colAccentText  = rgb(10, 12, 15)    // #0A0C0F
	colAccentLine  = rgb(68, 96, 28)    // subtle accent border
	colInfo        = rgb(56, 189, 248)  // #38BDF8
	colDanger      = rgb(255, 92, 108)  // #FF5C6C
	colDangerText  = rgb(255, 164, 174) // #FFA4AE
	colDangerBg    = rgb(45, 22, 28)    // #2D161C
	colTrack       = rgb(37, 46, 60)    // #252E3C
	colDotOff      = rgb(82, 96, 116)   // #526074
	colCanvasDark  = rgb(13, 16, 22)    // #0D1016
)

// Exact Win64 ABI structs
type winPoint struct {
	x, y int32
}

type winRect struct {
	left, top, right, bottom int32
}

func (r winRect) contains(x, y int32) bool {
	return x >= r.left && x < r.right && y >= r.top && y < r.bottom
}

type wndClassExW struct {
	cbSize        uint32
	style         uint32
	lpfnWndProc   uintptr
	cbClsExtra    int32
	cbWndExtra    int32
	hInstance     uintptr
	hIcon         uintptr
	hCursor       uintptr
	hbrBackground uintptr
	lpszMenuName  *uint16
	lpszClassName *uint16
	hIconSm       uintptr
}

type winMsg struct {
	hwnd    uintptr
	message uint32
	_pad0   uint32
	wParam  uintptr
	lParam  uintptr
	time    uint32
	pt      winPoint
	_pad1   uint32
}

type paintStruct struct {
	hdc         uintptr
	fErase      int32
	rcPaint     winRect
	fRestore    int32
	fIncUpdate  int32
	rgbReserved [32]byte
}

type logFontW struct {
	lfHeight         int32
	lfWidth          int32
	lfEscapement     int32
	lfOrientation    int32
	lfWeight         int32
	lfItalic         byte
	lfUnderline      byte
	lfStrikeOut      byte
	lfCharSet        byte
	lfOutPrecision   byte
	lfClipPrecision  byte
	lfQuality        byte
	lfPitchAndFamily byte
	lfFaceName       [32]uint16
}

// Compile-time Win64 ABI struct size verification
var (
	_ [80 - unsafe.Sizeof(wndClassExW{})]byte
	_ [unsafe.Sizeof(wndClassExW{}) - 80]byte
	_ [48 - unsafe.Sizeof(winMsg{})]byte
	_ [unsafe.Sizeof(winMsg{}) - 48]byte
	_ [72 - unsafe.Sizeof(paintStruct{})]byte
	_ [unsafe.Sizeof(paintStruct{}) - 72]byte
	_ [92 - unsafe.Sizeof(logFontW{})]byte
	_ [unsafe.Sizeof(logFontW{}) - 92]byte
)

var (
	kernel32               = syscall.NewLazyDLL("kernel32.dll")
	procGetModuleHandleW   = kernel32.NewProc("GetModuleHandleW")

	user32                 = syscall.NewLazyDLL("user32.dll")
	procSetDpiAwareCtx     = user32.NewProc("SetProcessDpiAwarenessContext")
	procGetDpiForWindow    = user32.NewProc("GetDpiForWindow")
	procRegisterClassExW   = user32.NewProc("RegisterClassExW")
	procCreateWindowExW    = user32.NewProc("CreateWindowExW")
	procDefWindowProcW     = user32.NewProc("DefWindowProcW")
	procShowWindow         = user32.NewProc("ShowWindow")
	procUpdateWindow       = user32.NewProc("UpdateWindow")
	procGetMessageW        = user32.NewProc("GetMessageW")
	procTranslateMessage   = user32.NewProc("TranslateMessage")
	procDispatchMessageW   = user32.NewProc("DispatchMessageW")
	procPostQuitMessage    = user32.NewProc("PostQuitMessage")
	procPostMessageW       = user32.NewProc("PostMessageW")
	procSendMessageW       = user32.NewProc("SendMessageW")
	procInvalidateRect     = user32.NewProc("InvalidateRect")
	procBeginPaint         = user32.NewProc("BeginPaint")
	procEndPaint           = user32.NewProc("EndPaint")
	procGetClientRect      = user32.NewProc("GetClientRect")
	procAdjustWindowRectEx = user32.NewProc("AdjustWindowRectEx")
	procLoadCursorW        = user32.NewProc("LoadCursorW")
	procSetCursor          = user32.NewProc("SetCursor")
	procLoadImageW         = user32.NewProc("LoadImageW")
	procDrawIconEx         = user32.NewProc("DrawIconEx")
	procDrawTextW          = user32.NewProc("DrawTextW")
	procFillRect           = user32.NewProc("FillRect")
	procSetCapture         = user32.NewProc("SetCapture")
	procReleaseCapture     = user32.NewProc("ReleaseCapture")
	procSetTimer           = user32.NewProc("SetTimer")
	procKillTimer          = user32.NewProc("KillTimer")
	procMoveWindow         = user32.NewProc("MoveWindow")
	procGetWindowTextW     = user32.NewProc("GetWindowTextW")
	procSetWindowTextW     = user32.NewProc("SetWindowTextW")
	procGetFocus           = user32.NewProc("GetFocus")
	procSetFocus           = user32.NewProc("SetFocus")
	procCreatePopupMenu    = user32.NewProc("CreatePopupMenu")
	procAppendMenuW        = user32.NewProc("AppendMenuW")
	procTrackPopupMenu     = user32.NewProc("TrackPopupMenu")
	procDestroyMenu        = user32.NewProc("DestroyMenu")
	procClientToScreen     = user32.NewProc("ClientToScreen")
	procGetSystemMetrics   = user32.NewProc("GetSystemMetrics")

	gdi32                  = syscall.NewLazyDLL("gdi32.dll")
	procCreateCompatibleDC = gdi32.NewProc("CreateCompatibleDC")
	procDeleteDC           = gdi32.NewProc("DeleteDC")
	procCreateCompatBmp    = gdi32.NewProc("CreateCompatibleBitmap")
	procSelectObject       = gdi32.NewProc("SelectObject")
	procDeleteObject       = gdi32.NewProc("DeleteObject")
	procBitBlt             = gdi32.NewProc("BitBlt")
	procCreateSolidBrush   = gdi32.NewProc("CreateSolidBrush")
	procCreatePen          = gdi32.NewProc("CreatePen")
	procRoundRect          = gdi32.NewProc("RoundRect")
	procEllipse            = gdi32.NewProc("Ellipse")
	procMoveToEx           = gdi32.NewProc("MoveToEx")
	procLineTo             = gdi32.NewProc("LineTo")
	procSetBkMode          = gdi32.NewProc("SetBkMode")
	procSetBkColor         = gdi32.NewProc("SetBkColor")
	procSetTextColor       = gdi32.NewProc("SetTextColor")
	procCreateFontIndW     = gdi32.NewProc("CreateFontIndirectW")
	procIntersectClipRect  = gdi32.NewProc("IntersectClipRect")
	procSaveDC             = gdi32.NewProc("SaveDC")
	procRestoreDC          = gdi32.NewProc("RestoreDC")

	dwmapi                 = syscall.NewLazyDLL("dwmapi.dll")
	procDwmSetWinAttr      = dwmapi.NewProc("DwmSetWindowAttribute")
)

type hitZone struct {
	rect     winRect
	id       string
	extra    string
	disabled bool
}

var i18nStrings = map[string]map[string]string{
	"en": {
		"connect": "Connect", "disconnect": "Release",
		"connected": "Connected", "disconnected": "Disconnected",
		"tab_overview": "Controls", "tab_eq": "Equalizer", "tab_touch": "Touch", "tab_settings": "Device",
		"battery_title": "BATTERY TELEMETRY", "left": "Left", "right": "Right", "case": "Case", "charging": "Charging",
		"noise_control": "NOISE CONTROL", "anc_on": "ANC", "anc_off": "Off", "anc_trans": "Transparency",
		"earbud_vol_title": "EARBUDS INTERNAL VOLUME",
		"earbud_vol_sub":   "Controls the earbuds' built-in amplifier directly via Bluetooth SPP.",
		"vol_max":          "Max 100%",
		"game_mode": "Game Mode", "game_mode_sub": "Low-latency audio sync",
		"multipoint": "Dual Device (Multipoint)", "multipoint_sub": "Stay connected to PC and phone together",
		"find_buds": "Find My Earbuds", "find_buds_sub": "Boosts volume to 100% & restores on stop",
		"ring_l": "L", "ring_both": "Both", "ring_r": "R",
		"connected_devices": "CONNECTED DEVICES", "no_mp_devices": "Connect to earbuds to view linked devices.",
		"eq_presets": "SOUND EFFECTS (EQ)", "eq_reset": "Reset Flat", "eq_apply": "Apply Custom EQ",
		"touch_left": "LEFT EARBUD GESTURES", "touch_right": "RIGHT EARBUD GESTURES",
		"bt_device": "BLUETOOTH TARGET", "scan_paired": "Scan Paired", "select_device": "Paired Device",
		"manual_mac": "Bluetooth MAC Address",
		"spp_hint":   "Tip: SpaceBuds Z has 1 SPP channel. Click Release here before opening the phone app.",
		"rename_title": "BLUETOOTH NAME", "rename_label": "Device Name (max 31 chars)", "save": "Save",
		"hardware_info": "HARDWARE INFO", "model": "Model", "protocol": "Protocol",
		"firmware": "Firmware", "main_bud": "Primary Bud", "mac_addr": "Classic MAC",
		"ep_connected": "Active", "ep_idle": "Saved", "ep_disconnect": "Disconnect", "ep_connect": "Connect",
		"g_single": "Single Tap", "g_double": "Double Tap", "g_triple": "Triple Tap", "g_long": "Long Press",
		"fn_0": "None (Disabled)", "fn_1": "Redial Last Call", "fn_2": "Voice Assistant",
		"fn_3": "Previous Track", "fn_4": "Next Track", "fn_5": "Volume Up", "fn_6": "Volume Down",
		"fn_7": "Play / Pause", "fn_8": "Game Mode", "fn_9": "Noise Control (ANC)",
	},
	"ar": {
		"connect": "اتصال", "disconnect": "فصل التحكم",
		"connected": "متصل", "disconnected": "غير متصل",
		"tab_overview": "التحكم", "tab_eq": "المعادل EQ", "tab_touch": "اللمس", "tab_settings": "الجهاز",
		"battery_title": "حالة البطارية", "left": "اليسار", "right": "اليمين", "case": "العلبة", "charging": "جاري الشحن",
		"noise_control": "عزل الضوضاء", "anc_on": "عزل ANC", "anc_off": "إيقاف", "anc_trans": "الشفافية",
		"earbud_vol_title": "مستوى صوت السماعة الداخلي",
		"earbud_vol_sub":   "يتحكم مباشرة في مكبر الصوت الداخلي للسماعة عبر البلوتوث.",
		"vol_max":          "أقصى صوت 100%",
		"game_mode": "وضع الألعاب", "game_mode_sub": "تقليل تأخير الصوت أثناء اللعب",
		"multipoint": "ربط جهازين (Multipoint)", "multipoint_sub": "الاتصال بالكمبيوتر والموبايل في نفس الوقت",
		"find_buds": "العثور على السماعة", "find_buds_sub": "يرفع الصوت لـ 100% ويرجّعه عند الإيقاف",
		"ring_l": "يسار", "ring_both": "الاثنين", "ring_r": "يمين",
		"connected_devices": "الأجهزة المرتبطة", "no_mp_devices": "اتصل بالسماعة لعرض الأجهزة المرتبطة.",
		"eq_presets": "تأثيرات الصوت (EQ)", "eq_reset": "تصفير", "eq_apply": "تطبيق التعديل",
		"touch_left": "إيماءات السماعة اليسار", "touch_right": "إيماءات السماعة اليمين",
		"bt_device": "جهاز البلوتوث", "scan_paired": "تحديث القائمة", "select_device": "الأجهزة المقترنة",
		"manual_mac": "عنوان MAC للبلوتوث",
		"spp_hint":   "معلومة: السماعة تقبل تطبيق تحكم واحد فقط في نفس الوقت. اضغط فصل التحكم قبل تطبيق الموبايل.",
		"rename_title": "اسم البلوتوث", "rename_label": "اسم السماعة (بحد أقصى 31 حرف)", "save": "حفظ",
		"hardware_info": "معلومات الهاردوير", "model": "الموديل", "protocol": "البروتوكول",
		"firmware": "السوفتوير", "main_bud": "السماعة الأساسية", "mac_addr": "عنوان MAC",
		"ep_connected": "متصل", "ep_idle": "محفوظ", "ep_disconnect": "فصل", "ep_connect": "ربط",
		"g_single": "ضغطة واحدة", "g_double": "ضغطتان", "g_triple": "3 ضغطات", "g_long": "ضغطة مطولة",
		"fn_0": "معطل", "fn_1": "إعادة الاتصال", "fn_2": "المساعد الصوتي",
		"fn_3": "المقطع السابق", "fn_4": "المقطع التالي", "fn_5": "رفع الصوت", "fn_6": "خفض الصوت",
		"fn_7": "تشغيل / إيقاف", "fn_8": "وضع الألعاب", "fn_9": "تبديل عزل الضوضاء",
	},
}

var keyFnOrder = []int{0, 7, 4, 3, 5, 6, 9, 2, 8, 1}
var gestureDefs = [][3]string{
	{"single", "left_single", "right_single"},
	{"double", "left_double", "right_double"},
	{"triple", "left_triple", "right_triple"},
	{"long", "left_long", "right_long"},
}

type nativeWinApp struct {
	hwnd       uintptr
	hInst      uintptr
	editMac    uintptr
	editName   uintptr
	hIconBrand uintptr
	hBrushEdit uintptr
	curArrow   uintptr
	curHand    uintptr

	dpi int32
	w   int32
	h   int32

	fTitle uintptr
	fHead  uintptr
	fBody  uintptr
	fSub   uintptr
	fPct   uintptr
	fMono  uintptr
	fTiny  uintptr

	client *SpaceBudsClient

	mu             sync.Mutex
	state          DeviceState
	paired         []PairedDevice
	alertText      string
	alertSuccess   bool
	alertVisible   bool
	lang           string
	activeTab      string
	scrollY        int32
	maxScroll      int32
	contentTopY    int32
	hits           []hitZone
	hoverID        string
	hoverExtra     string
	localVol       int
	hasLocalVol    bool
	volIgnoreUntil time.Time
	localGains     [10]int
	eqIgnoreUntil  time.Time
	volTrackRect   winRect
	eqFaderRects   [10]winRect
	draggingVol    bool
	draggingEqIdx  int
}

var globalApp *nativeWinApp
var globalWndProc uintptr

func (a *nativeWinApp) s(v int32) int32 {
	return (v * a.dpi) / 96
}

func (a *nativeWinApp) t(key string) string {
	if m, ok := i18nStrings[a.lang]; ok {
		if val, ok := m[key]; ok {
			return val
		}
	}
	return i18nStrings["en"][key]
}

func (a *nativeWinApp) createFonts() {
	a.destroyFonts()
	mk := func(face string, px int32, weight int32) uintptr {
		var lf logFontW
		lf.lfHeight = -a.s(px)
		lf.lfWeight = weight
		lf.lfCharSet = defaultCharset
		lf.lfQuality = cleartypeQual
		u16, _ := syscall.UTF16FromString(face)
		copy(lf.lfFaceName[:], u16)
		h, _, _ := procCreateFontIndW.Call(uintptr(unsafe.Pointer(&lf)))
		return h
	}
	a.fTitle = mk("Segoe UI", 16, fwBold)
	a.fHead = mk("Segoe UI", 11, fwBold)
	a.fBody = mk("Segoe UI", 13, fwSemiBold)
	a.fSub = mk("Segoe UI", 11, fwNormal)
	a.fPct = mk("Consolas", 20, fwBold)
	a.fMono = mk("Consolas", 12, fwBold)
	a.fTiny = mk("Consolas", 10, fwSemiBold)
	if a.editMac != 0 {
		procSendMessageW.Call(a.editMac, wmSetFont, a.fMono, 1)
	}
	if a.editName != 0 {
		procSendMessageW.Call(a.editName, wmSetFont, a.fBody, 1)
	}
}

func (a *nativeWinApp) destroyFonts() {
	for _, f := range []*uintptr{&a.fTitle, &a.fHead, &a.fBody, &a.fSub, &a.fPct, &a.fMono, &a.fTiny} {
		if *f != 0 {
			procDeleteObject.Call(*f)
			*f = 0
		}
	}
}

func (a *nativeWinApp) postRedraw() {
	if a.hwnd != 0 {
		procPostMessageW.Call(a.hwnd, wmAppState, 0, 0)
	}
}

func (a *nativeWinApp) showAlert(msg string, success bool) {
	a.mu.Lock()
	a.alertText = msg
	a.alertSuccess = success
	a.alertVisible = true
	a.mu.Unlock()
	a.postRedraw()
	if success && a.hwnd != 0 {
		procSetTimer.Call(a.hwnd, timerAlertHide, 3200, 0)
	}
}

func (a *nativeWinApp) runCmd(fn func() (DeviceState, error), okMsg string) {
	go func() {
		st, err := fn()
		a.mu.Lock()
		a.state = st
		a.mu.Unlock()
		if err != nil {
			a.showAlert(err.Error(), false)
			return
		}
		if okMsg != "" {
			a.showAlert(okMsg, true)
		} else {
			a.postRedraw()
		}
	}()
}

// --- GDI drawing helpers ---
func fillSolidRect(hdc uintptr, r winRect, col uint32) {
	br, _, _ := procCreateSolidBrush.Call(uintptr(col))
	procFillRect.Call(hdc, uintptr(unsafe.Pointer(&r)), br)
	procDeleteObject.Call(br)
}

func fillRoundRect(hdc uintptr, r winRect, radius int32, fillCol, borderCol uint32, hasBorder bool) {
	br, _, _ := procCreateSolidBrush.Call(uintptr(fillCol))
	var pen uintptr
	if hasBorder {
		pen, _, _ = procCreatePen.Call(psSolid, 1, uintptr(borderCol))
	} else {
		pen, _, _ = procCreatePen.Call(psNull, 0, 0)
	}
	oldBr, _, _ := procSelectObject.Call(hdc, br)
	oldPen, _, _ := procSelectObject.Call(hdc, pen)
	procRoundRect.Call(hdc, uintptr(r.left), uintptr(r.top), uintptr(r.right), uintptr(r.bottom), uintptr(radius), uintptr(radius))
	procSelectObject.Call(hdc, oldBr)
	procSelectObject.Call(hdc, oldPen)
	procDeleteObject.Call(br)
	procDeleteObject.Call(pen)
}

func fillCircle(hdc uintptr, cx, cy, rad int32, fillCol, borderCol uint32, borderW int32) {
	br, _, _ := procCreateSolidBrush.Call(uintptr(fillCol))
	var pen uintptr
	if borderW > 0 {
		pen, _, _ = procCreatePen.Call(psSolid, uintptr(borderW), uintptr(borderCol))
	} else {
		pen, _, _ = procCreatePen.Call(psNull, 0, 0)
	}
	oldBr, _, _ := procSelectObject.Call(hdc, br)
	oldPen, _, _ := procSelectObject.Call(hdc, pen)
	procEllipse.Call(hdc, uintptr(cx-rad), uintptr(cy-rad), uintptr(cx+rad), uintptr(cy+rad))
	procSelectObject.Call(hdc, oldBr)
	procSelectObject.Call(hdc, oldPen)
	procDeleteObject.Call(br)
	procDeleteObject.Call(pen)
}

func drawText(hdc uintptr, text string, r winRect, col uint32, font uintptr, flags uint32) {
	if text == "" {
		return
	}
	u16, err := syscall.UTF16FromString(text)
	if err != nil || len(u16) <= 1 {
		return
	}
	oldF, _, _ := procSelectObject.Call(hdc, font)
	procSetBkMode.Call(hdc, transparentBk)
	procSetTextColor.Call(hdc, uintptr(col))
	procDrawTextW.Call(hdc, uintptr(unsafe.Pointer(&u16[0])), uintptr(len(u16)-1), uintptr(unsafe.Pointer(&r)), uintptr(flags|dtNoPrefix))
	procSelectObject.Call(hdc, oldF)
}

func (a *nativeWinApp) addHit(r winRect, id, extra string, disabled bool) {
	a.hits = append(a.hits, hitZone{rect: r, id: id, extra: extra, disabled: disabled})
}

func (a *nativeWinApp) isHover(id, extra string) bool {
	return a.hoverID == id && a.hoverExtra == extra
}

func (a *nativeWinApp) drawButton(hdc uintptr, r winRect, label, id, extra string, active, accentOutline, danger, disabled bool, font uintptr) {
	bg := colElevated
	fg := colText
	bd := colBorderStr
	if danger {
		bg = colDangerBg
		fg = colDangerText
		bd = colDanger
		if a.isHover(id, extra) && !disabled {
			bg = rgb(62, 28, 36)
		}
	} else if active {
		bg = colAccent
		fg = colAccentText
		bd = colAccent
	} else {
		if accentOutline {
			fg = colAccent
			bd = colAccentLine
		}
		if a.isHover(id, extra) && !disabled {
			bg = colHover
			bd = colAccentLine
		}
	}
	if disabled {
		bg = colSurface
		fg = colDisabled
		bd = colBorder
	}
	fillRoundRect(hdc, r, a.s(10), bg, bd, true)
	drawText(hdc, label, r, fg, font, dtCenter|dtVCenter|dtSingleLine|dtEndEllipsis)
	a.addHit(r, id, extra, disabled)
}

func (a *nativeWinApp) drawToggleSwitch(hdc uintptr, r winRect, on, disabled bool, id string) {
	bg := colTrack
	knob := colText
	if on && !disabled {
		bg = colAccent
		knob = colAccentText
	} else if disabled {
		knob = colDisabled
	}
	h := r.bottom - r.top
	fillRoundRect(hdc, r, h, bg, bg, false)
	rad := (h - a.s(6)) / 2
	cx := r.left + a.s(3) + rad
	if on {
		cx = r.right - a.s(3) - rad
	}
	cy := (r.top + r.bottom) / 2
	fillCircle(hdc, cx, cy, rad, knob, knob, 0)
	a.addHit(r, id, "", disabled)
}

func (a *nativeWinApp) paint(hdc uintptr) {
	a.hits = a.hits[:0]
	a.mu.Lock()
	st := cloneState(a.state)
	alertVis := a.alertVisible
	alertTxt := a.alertText
	alertOk := a.alertSuccess
	paired := append([]PairedDevice(nil), a.paired...)
	a.mu.Unlock()

	if time.Now().After(a.volIgnoreUntil) && st.EarbudVolume != nil {
		a.localVol = *st.EarbudVolume
		a.hasLocalVol = true
	}
	if time.Now().After(a.eqIgnoreUntil) && len(st.Eq.Gains) == 10 {
		copy(a.localGains[:], st.Eq.Gains)
	}

	full := winRect{0, 0, a.w, a.h}
	fillSolidRect(hdc, full, colBg)

	pad := a.s(16)
	y := a.s(14)

	// --- HEADER ---
	iconSz := a.s(40)
	if a.hIconBrand != 0 {
		procDrawIconEx.Call(hdc, uintptr(pad), uintptr(y), a.hIconBrand, uintptr(iconSz), uintptr(iconSz), 0, 0, diNormal)
	}
	btnH := a.s(34)
	connW := a.s(82)
	refW := a.s(34)
	langW := a.s(46)
	gap := a.s(6)
	rx := a.w - pad

	rConn := winRect{rx - connW, y + a.s(3), rx, y + a.s(3) + btnH}
	rx -= connW + gap
	rRef := winRect{rx - refW, y + a.s(3), rx, y + a.s(3) + btnH}
	rx -= refW + gap
	rLang := winRect{rx - langW, y + a.s(3), rx, y + a.s(3) + btnH}

	titleL := pad + iconSz + a.s(10)
	titleR := rLang.left - a.s(8)
	drawText(hdc, st.Name, winRect{titleL, y, titleR, y + a.s(22)}, colText, a.fTitle, dtLeft|dtVCenter|dtSingleLine|dtEndEllipsis)

	dotCol := colDotOff
	connTxt := a.t("disconnected")
	if st.Connected {
		dotCol = colAccent
		connTxt = a.t("connected")
	}
	fillCircle(hdc, titleL+a.s(4), y+a.s(31), a.s(4), dotCol, dotCol, 0)
	drawText(hdc, connTxt, winRect{titleL + a.s(13), y + a.s(22), titleR, y + a.s(40)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine)
	if st.Firmware != "" {
		fwR := winRect{titleL + a.s(88), y + a.s(23), titleL + a.s(144), y + a.s(39)}
		fillRoundRect(hdc, fwR, a.s(12), colElevated, colBorder, true)
		drawText(hdc, st.Firmware, fwR, colMuted, a.fTiny, dtCenter|dtVCenter|dtSingleLine)
	}

	langLbl := "عربي"
	if a.lang == "ar" {
		langLbl = "EN"
	}
	a.drawButton(hdc, rLang, langLbl, "lang", "", false, false, false, false, a.fSub)
	a.drawButton(hdc, rRef, "↻", "refresh", "", false, false, false, false, a.fBody)
	if st.Connected {
		a.drawButton(hdc, rConn, a.t("disconnect"), "conn", "", false, false, true, false, a.fSub)
	} else {
		a.drawButton(hdc, rConn, a.t("connect"), "conn", "", true, false, false, false, a.fSub)
	}
	y += iconSz + a.s(12)

	// --- ALERT BANNER ---
	if alertVis && alertTxt != "" {
		abH := a.s(38)
		abR := winRect{pad, y, a.w - pad, y + abH}
		bg, bd, fg := colDangerBg, colDanger, colDangerText
		if alertOk {
			bg, bd, fg = colAccentDim, colAccent, colAccent
		}
		fillRoundRect(hdc, abR, a.s(10), bg, bd, true)
		drawText(hdc, alertTxt, winRect{abR.left + a.s(10), abR.top, abR.right - a.s(30), abR.bottom}, fg, a.fSub, dtLeft|dtVCenter|dtSingleLine|dtEndEllipsis)
		closeR := winRect{abR.right - a.s(28), abR.top, abR.right, abR.bottom}
		drawText(hdc, "×", closeR, fg, a.fTitle, dtCenter|dtVCenter|dtSingleLine)
		a.addHit(closeR, "alert_close", "", false)
		y += abH + a.s(10)
	}

	// --- TAB BAR ---
	tabBarH := a.s(42)
	tbR := winRect{pad, y, a.w - pad, y + tabBarH}
	fillRoundRect(hdc, tbR, a.s(12), colSurface, colBorder, true)
	tabs := [][2]string{
		{"overview", "tab_overview"},
		{"eq", "tab_eq"},
		{"touch", "tab_touch"},
		{"settings", "tab_settings"},
	}
	tw := (tbR.right - tbR.left - a.s(8)) / 4
	for i, td := range tabs {
		tr := winRect{tbR.left + a.s(4) + int32(i)*tw, tbR.top + a.s(4), tbR.left + a.s(4) + int32(i+1)*tw - a.s(2), tbR.bottom - a.s(4)}
		if a.activeTab == td[0] {
			fillRoundRect(hdc, tr, a.s(8), colElevated, colAccentLine, true)
			drawText(hdc, a.t(td[1]), tr, colAccent, a.fSub, dtCenter|dtVCenter|dtSingleLine)
		} else {
			col := colMuted
			if a.isHover("tab", td[0]) {
				col = colText
			}
			drawText(hdc, a.t(td[1]), tr, col, a.fSub, dtCenter|dtVCenter|dtSingleLine)
		}
		a.addHit(tr, "tab", td[0], false)
	}
	y += tabBarH + a.s(12)

	// --- SCROLLABLE CONTENT VIEWPORT ---
	a.contentTopY = y
	savedDC, _, _ := procSaveDC.Call(hdc)
	procIntersectClipRect.Call(hdc, 0, uintptr(y), uintptr(a.w), uintptr(a.h))

	cy := y - a.scrollY
	contentStart := cy

	var macEditRect, nameEditRect winRect
	showEdits := false

	switch a.activeTab {
	case "overview":
		cy = a.paintOverviewTab(hdc, st, pad, cy)
	case "eq":
		cy = a.paintEqTab(hdc, st, pad, cy)
	case "touch":
		cy = a.paintTouchTab(hdc, st, pad, cy)
	case "settings":
		cy, macEditRect, nameEditRect = a.paintSettingsTab(hdc, st, paired, pad, cy)
		showEdits = true
	}

	totalH := (cy - contentStart) + a.s(16)
	viewH := a.h - a.contentTopY
	if totalH > viewH {
		a.maxScroll = totalH - viewH
	} else {
		a.maxScroll = 0
		a.scrollY = 0
	}
	if a.scrollY > a.maxScroll {
		a.scrollY = a.maxScroll
	}

	procRestoreDC.Call(hdc, savedDC)

	// Position or hide native Win32 dark EDIT controls on Device tab
	if showEdits && macEditRect.bottom > a.contentTopY && macEditRect.top < a.h {
		procMoveWindow.Call(a.editMac, uintptr(macEditRect.left), uintptr(macEditRect.top), uintptr(macEditRect.right-macEditRect.left), uintptr(macEditRect.bottom-macEditRect.top), 1)
		procShowWindow.Call(a.editMac, swShow)
	} else if a.editMac != 0 {
		procShowWindow.Call(a.editMac, swHide)
	}
	if showEdits && nameEditRect.bottom > a.contentTopY && nameEditRect.top < a.h {
		procMoveWindow.Call(a.editName, uintptr(nameEditRect.left), uintptr(nameEditRect.top), uintptr(nameEditRect.right-nameEditRect.left), uintptr(nameEditRect.bottom-nameEditRect.top), 1)
		procShowWindow.Call(a.editName, swShow)
	} else if a.editName != 0 {
		procShowWindow.Call(a.editName, swHide)
	}
}

func (a *nativeWinApp) paintOverviewTab(hdc uintptr, st DeviceState, pad, y int32) int32 {
	cardW := a.w - pad*2
	inPad := a.s(14)

	// 1. Battery Telemetry Card
	batH := a.s(134)
	c1 := winRect{pad, y, pad + cardW, y + batH}
	fillRoundRect(hdc, c1, a.s(16), colSurface, colBorder, true)
	drawText(hdc, a.t("battery_title"), winRect{c1.left + inPad, c1.top + a.s(12), c1.right - a.s(80), c1.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	twsTxt := "SINGLE"
	if st.TwsConnected {
		twsTxt = "TWS OK"
	}
	twsR := winRect{c1.right - inPad - a.s(60), c1.top + a.s(10), c1.right - inPad, c1.top + a.s(28)}
	fillRoundRect(hdc, twsR, a.s(12), colElevated, colBorder, true)
	drawText(hdc, twsTxt, twsR, colMuted, a.fTiny, dtCenter|dtVCenter|dtSingleLine)

	tileGap := a.s(8)
	tileW := (cardW - inPad*2 - tileGap*2) / 3
	tiles := []struct {
		key  string
		info BatteryInfo
	}{
		{"left", st.Battery.Left},
		{"case", st.Battery.Case},
		{"right", st.Battery.Right},
	}
	for i, ti := range tiles {
		tx := c1.left + inPad + int32(i)*(tileW+tileGap)
		tr := winRect{tx, c1.top + a.s(38), tx + tileW, c1.bottom - a.s(12)}
		fillRoundRect(hdc, tr, a.s(12), colElevated, colBorder, true)
		drawText(hdc, a.t(ti.key), winRect{tr.left, tr.top + a.s(7), tr.right, tr.top + a.s(22)}, colMuted, a.fSub, dtCenter|dtVCenter|dtSingleLine)
		pctTxt := "--%"
		frac := 0.0
		low := false
		if ti.info.Percent != nil {
			p := *ti.info.Percent
			pctTxt = fmt.Sprintf("%d%%", p)
			frac = float64(p) / 100.0
			low = p <= 20 && !ti.info.Charging
		}
		drawText(hdc, pctTxt, winRect{tr.left, tr.top + a.s(24), tr.right, tr.top + a.s(50)}, colText, a.fPct, dtCenter|dtVCenter|dtSingleLine)
		barR := winRect{tr.left + a.s(10), tr.top + a.s(56), tr.right - a.s(10), tr.top + a.s(62)}
		fillRoundRect(hdc, barR, a.s(6), colTrack, colTrack, false)
		if frac > 0 {
			fw := int32(math.Max(float64(a.s(6)), float64(barR.right-barR.left)*frac))
			col := colAccent
			if low {
				col = colDanger
			}
			fillRoundRect(hdc, winRect{barR.left, barR.top, barR.left + fw, barR.bottom}, a.s(6), col, col, false)
		}
		if ti.info.Charging {
			drawText(hdc, a.t("charging"), winRect{tr.left, tr.top + a.s(65), tr.right, tr.bottom - a.s(2)}, colInfo, a.fTiny, dtCenter|dtVCenter|dtSingleLine)
		}
	}
	y += batH + a.s(12)

	// 2. Noise Control Card
	ancH := a.s(98)
	c2 := winRect{pad, y, pad + cardW, y + ancH}
	fillRoundRect(hdc, c2, a.s(16), colSurface, colBorder, true)
	drawText(hdc, a.t("noise_control"), winRect{c2.left + inPad, c2.top + a.s(12), c2.right - a.s(100), c2.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	ancDisp := a.t("anc_off")
	if st.AncMode == "anc" {
		ancDisp = a.t("anc_on")
	} else if st.AncMode == "transparency" {
		ancDisp = a.t("anc_trans")
	}
	drawText(hdc, ancDisp, winRect{c2.right - a.s(120), c2.top + a.s(12), c2.right - inPad, c2.top + a.s(28)}, colAccent, a.fBody, dtRight|dtVCenter|dtSingleLine)

	segGap := a.s(8)
	segW := (cardW - inPad*2 - segGap*2) / 3
	ancDefs := [][2]string{{"anc", "anc_on"}, {"off", "anc_off"}, {"transparency", "anc_trans"}}
	for i, ad := range ancDefs {
		sx := c2.left + inPad + int32(i)*(segW+segGap)
		sr := winRect{sx, c2.top + a.s(40), sx + segW, c2.bottom - a.s(14)}
		a.drawButton(hdc, sr, a.t(ad[1]), "anc", ad[0], st.AncMode == ad[0], false, false, !st.Connected, a.fBody)
	}
	y += ancH + a.s(12)

	// 3. Earbuds Internal Volume Card
	volH := a.s(148)
	c3 := winRect{pad, y, pad + cardW, y + volH}
	fillRoundRect(hdc, c3, a.s(16), colSurface, colBorder, true)
	drawText(hdc, a.t("earbud_vol_title"), winRect{c3.left + inPad, c3.top + a.s(12), c3.right - a.s(64), c3.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	volTxt := "--%"
	volPct := 50
	if a.hasLocalVol {
		volPct = a.localVol
		volTxt = fmt.Sprintf("%d%%", volPct)
	}
	drawText(hdc, volTxt, winRect{c3.right - a.s(70), c3.top + a.s(12), c3.right - inPad, c3.top + a.s(28)}, colAccent, a.fMono, dtRight|dtVCenter|dtSingleLine)
	drawText(hdc, a.t("earbud_vol_sub"), winRect{c3.left + inPad, c3.top + a.s(30), c3.right - inPad, c3.top + a.s(50)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine|dtEndEllipsis)

	// Horizontal Volume Slider
	trackY := c3.top + a.s(68)
	trRect := winRect{c3.left + inPad + a.s(8), trackY - a.s(14), c3.right - inPad - a.s(8), trackY + a.s(14)}
	a.volTrackRect = trRect
	a.addHit(trRect, "vol_slider", "", !st.Connected)

	barRect := winRect{trRect.left, trackY - a.s(3), trRect.right, trackY + a.s(4)}
	fillRoundRect(hdc, barRect, a.s(6), colTrack, colTrack, false)
	fillCol := colAccent
	if !st.Connected {
		fillCol = colDisabled
	}
	thumbX := trRect.left + int32(float64(trRect.right-trRect.left)*float64(volPct)/100.0)
	if thumbX > trRect.left {
		fillRoundRect(hdc, winRect{barRect.left, barRect.top, thumbX, barRect.bottom}, a.s(6), fillCol, fillCol, false)
	}
	thumbFill := colText
	if a.draggingVol {
		thumbFill = colAccent
	} else if !st.Connected {
		thumbFill = colDisabled
	}
	fillCircle(hdc, thumbX, trackY, a.s(9), thumbFill, fillCol, a.s(2))

	// Preset chips: 25%, 50%, 75%, Max 100%
	chipGap := a.s(6)
	unitW := (cardW - inPad*2 - chipGap*3) * 10 / 45
	maxW := (cardW - inPad*2 - chipGap*3) - unitW*3
	cx := c3.left + inPad
	for _, p := range []int{25, 50, 75, 100} {
		cw := unitW
		lbl := fmt.Sprintf("%d%%", p)
		fnt := a.fMono
		if p == 100 {
			cw = maxW
			lbl = a.t("vol_max")
			fnt = a.fSub
		}
		cr := winRect{cx, c3.bottom - a.s(46), cx + cw, c3.bottom - a.s(12)}
		a.drawButton(hdc, cr, lbl, "vol_preset", fmt.Sprintf("%d", p), a.hasLocalVol && a.localVol == p, p == 100, false, !st.Connected, fnt)
		cx += cw + chipGap
	}
	y += volH + a.s(12)

	// 4. Feature Switches + Find My Earbuds Card
	swH := a.s(186)
	c4 := winRect{pad, y, pad + cardW, y + swH}
	fillRoundRect(hdc, c4, a.s(16), colSurface, colBorder, true)

	// Row 1: Game Mode
	ry := c4.top + a.s(12)
	drawText(hdc, a.t("game_mode"), winRect{c4.left + inPad, ry, c4.right - a.s(80), ry + a.s(20)}, colText, a.fBody, dtLeft|dtVCenter|dtSingleLine)
	drawText(hdc, a.t("game_mode_sub"), winRect{c4.left + inPad, ry + a.s(20), c4.right - a.s(80), ry + a.s(36)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine)
	a.drawToggleSwitch(hdc, winRect{c4.right - inPad - a.s(48), ry + a.s(6), c4.right - inPad, ry + a.s(32)}, st.GameMode, !st.Connected, "toggle_game")

	fillSolidRect(hdc, winRect{c4.left + inPad, ry + a.s(46), c4.right - inPad, ry + a.s(47)}, colBorder)

	// Row 2: Multipoint
	ry += a.s(56)
	drawText(hdc, a.t("multipoint"), winRect{c4.left + inPad, ry, c4.right - a.s(80), ry + a.s(20)}, colText, a.fBody, dtLeft|dtVCenter|dtSingleLine)
	drawText(hdc, a.t("multipoint_sub"), winRect{c4.left + inPad, ry + a.s(20), c4.right - a.s(80), ry + a.s(36)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine)
	a.drawToggleSwitch(hdc, winRect{c4.right - inPad - a.s(48), ry + a.s(6), c4.right - inPad, ry + a.s(32)}, st.MultipointEnabled, !st.Connected, "toggle_mp")

	fillSolidRect(hdc, winRect{c4.left + inPad, ry + a.s(46), c4.right - inPad, ry + a.s(47)}, colBorder)

	// Row 3: Find My Earbuds
	ry += a.s(56)
	drawText(hdc, a.t("find_buds"), winRect{c4.left + inPad, ry, c4.right - a.s(170), ry + a.s(20)}, colText, a.fBody, dtLeft|dtVCenter|dtSingleLine)
	drawText(hdc, a.t("find_buds_sub"), winRect{c4.left + inPad, ry + a.s(20), c4.right - a.s(170), ry + a.s(36)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine|dtEndEllipsis)
	activeRing := ""
	if st.FindActive && st.FindSide != nil {
		activeRing = *st.FindSide
	}
	fx := c4.right - inPad
	for _, fd := range [][2]string{{"right", "ring_r"}, {"both", "ring_both"}, {"left", "ring_l"}} {
		bw := a.s(42)
		if fd[0] == "both" {
			bw = a.s(54)
		}
		fr := winRect{fx - bw, ry + a.s(3), fx, ry + a.s(35)}
		a.drawButton(hdc, fr, a.t(fd[1]), "find", fd[0], activeRing == fd[0], false, false, false, a.fSub)
		fx -= bw + a.s(5)
	}
	y += swH + a.s(12)

	// 5. Connected Multipoint Devices Card
	mpCount := len(st.MultipointDevices)
	mpBodyH := a.s(36)
	if mpCount > 0 {
		mpBodyH = int32(mpCount) * a.s(56)
	}
	mpH := a.s(46) + mpBodyH
	c5 := winRect{pad, y, pad + cardW, y + mpH}
	fillRoundRect(hdc, c5, a.s(16), colSurface, colBorder, true)
	drawText(hdc, a.t("connected_devices"), winRect{c5.left + inPad, c5.top + a.s(12), c5.right - a.s(50), c5.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	cntR := winRect{c5.right - inPad - a.s(30), c5.top + a.s(10), c5.right - inPad, c5.top + a.s(28)}
	fillRoundRect(hdc, cntR, a.s(10), colElevated, colBorder, true)
	drawText(hdc, fmt.Sprintf("%d", mpCount), cntR, colMuted, a.fTiny, dtCenter|dtVCenter|dtSingleLine)

	if mpCount == 0 {
		drawText(hdc, a.t("no_mp_devices"), winRect{c5.left + inPad, c5.top + a.s(40), c5.right - inPad, c5.bottom - a.s(8)}, colMuted, a.fSub, dtCenter|dtVCenter|dtSingleLine)
	} else {
		iy := c5.top + a.s(38)
		for _, ep := range st.MultipointDevices {
			ir := winRect{c5.left + inPad, iy, c5.right - inPad, iy + a.s(48)}
			fillRoundRect(hdc, ir, a.s(10), colElevated, colBorder, true)
			drawText(hdc, ep.Name, winRect{ir.left + a.s(10), ir.top + a.s(6), ir.right - a.s(155), ir.top + a.s(24)}, colText, a.fBody, dtLeft|dtVCenter|dtSingleLine|dtEndEllipsis)
			drawText(hdc, ep.Mac, winRect{ir.left + a.s(10), ir.top + a.s(25), ir.right - a.s(155), ir.top + a.s(42)}, colMuted, a.fTiny, dtLeft|dtVCenter|dtSingleLine)

			actBtnR := winRect{ir.right - a.s(82), ir.top + a.s(10), ir.right - a.s(8), ir.bottom - a.s(10)}
			badgeR := winRect{actBtnR.left - a.s(56), ir.top + a.s(13), actBtnR.left - a.s(6), ir.bottom - a.s(13)}
			if ep.Connected {
				fillRoundRect(hdc, badgeR, a.s(10), colAccentDim, colAccentDim, false)
				drawText(hdc, a.t("ep_connected"), badgeR, colAccent, a.fTiny, dtCenter|dtVCenter|dtSingleLine)
				a.drawButton(hdc, actBtnR, a.t("ep_disconnect"), "mp_action", "disconnect|"+ep.Mac, false, false, false, !st.Connected, a.fTiny)
			} else {
				fillRoundRect(hdc, badgeR, a.s(10), colTrack, colTrack, false)
				drawText(hdc, a.t("ep_idle"), badgeR, colMuted, a.fTiny, dtCenter|dtVCenter|dtSingleLine)
				a.drawButton(hdc, actBtnR, a.t("ep_connect"), "mp_action", "connect|"+ep.Mac, false, false, false, !st.Connected, a.fTiny)
			}
			iy += a.s(54)
		}
	}
	return y + mpH + a.s(12)
}

func (a *nativeWinApp) paintEqTab(hdc uintptr, st DeviceState, pad, y int32) int32 {
	cardW := a.w - pad*2
	inPad := a.s(14)
	cardH := a.s(446)
	c := winRect{pad, y, pad + cardW, y + cardH}
	fillRoundRect(hdc, c, a.s(16), colSurface, colBorder, true)

	drawText(hdc, a.t("eq_presets"), winRect{c.left + inPad, c.top + a.s(12), c.right - a.s(100), c.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	presetDisp := strings.Title(st.Eq.Preset)
	if st.Eq.Preset == "havybass" {
		presetDisp = "HavyBass"
	}
	if time.Now().Before(a.eqIgnoreUntil) {
		presetDisp = "Custom"
	}
	drawText(hdc, presetDisp, winRect{c.right - a.s(120), c.top + a.s(12), c.right - inPad, c.top + a.s(28)}, colAccent, a.fBody, dtRight|dtVCenter|dtSingleLine)

	// 6 Preset Chips (2x3)
	pGap := a.s(8)
	pw := (cardW - inPad*2 - pGap*2) / 3
	presets := [][2]string{{"havybass", "HavyBass"}, {"standard", "Standard"}, {"rock", "Rock"}, {"jazz", "Jazz"}, {"vocal", "Vocal"}, {"flat", "Flat"}}
	for i, pr := range presets {
		row, col := int32(i/3), int32(i%3)
		px := c.left + inPad + col*(pw+pGap)
		py := c.top + a.s(38) + row*a.s(42)
		active := st.Eq.Preset == pr[0] && time.Now().After(a.eqIgnoreUntil)
		a.drawButton(hdc, winRect{px, py, px + pw, py + a.s(34)}, pr[1], "eq_preset", pr[0], active, false, false, !st.Connected, a.fSub)
	}

	// EQ Response Curve Box
	curveR := winRect{c.left + inPad, c.top + a.s(130), c.right - inPad, c.top + a.s(216)}
	fillRoundRect(hdc, curveR, a.s(12), colCanvasDark, colBorder, true)
	midY := (curveR.top + curveR.bottom) / 2
	dashPen, _, _ := procCreatePen.Call(psDash, 1, uintptr(colBorderStr))
	oldP, _, _ := procSelectObject.Call(hdc, dashPen)
	procMoveToEx.Call(hdc, uintptr(curveR.left+a.s(8)), uintptr(midY), 0)
	procLineTo.Call(hdc, uintptr(curveR.right-a.s(8)), uintptr(midY))
	procSelectObject.Call(hdc, oldP)
	procDeleteObject.Call(dashPen)

	linePen, _, _ := procCreatePen.Call(psSolid, uintptr(a.s(2)), uintptr(colAccent))
	oldP, _, _ = procSelectObject.Call(hdc, linePen)
	cPadX, cPadY := a.s(14), a.s(12)
	stepX := float64(curveR.right-curveR.left-cPadX*2) / 9.0
	for i := 0; i < 10; i++ {
		px := curveR.left + cPadX + int32(float64(i)*stepX)
		norm := float64(12-a.localGains[i]) / 24.0
		py := curveR.top + cPadY + int32(norm*float64(curveR.bottom-curveR.top-cPadY*2))
		if i == 0 {
			procMoveToEx.Call(hdc, uintptr(px), uintptr(py), 0)
		} else {
			procLineTo.Call(hdc, uintptr(px), uintptr(py))
		}
	}
	procSelectObject.Call(hdc, oldP)
	procDeleteObject.Call(linePen)

	// 10 Vertical Faders
	fTop := c.top + a.s(232)
	colW := (cardW - inPad*2) / 10
	for i := 0; i < 10; i++ {
		fx := c.left + inPad + int32(i)*colW
		cx := fx + colW/2
		val := a.localGains[i]
		dbTxt := fmt.Sprintf("%d", val)
		if val > 0 {
			dbTxt = fmt.Sprintf("+%d", val)
		}
		dbCol := colMuted
		if a.draggingEqIdx == i {
			dbCol = colAccent
		}
		drawText(hdc, dbTxt, winRect{fx, fTop, fx + colW, fTop + a.s(16)}, dbCol, a.fTiny, dtCenter|dtVCenter|dtSingleLine)

		trTop := fTop + a.s(22)
		trBot := fTop + a.s(132)
		fRect := winRect{fx, trTop - a.s(6), fx + colW, trBot + a.s(6)}
		a.eqFaderRects[i] = fRect
		a.addHit(fRect, "eq_fader", fmt.Sprintf("%d", i), !st.Connected)

		fillRoundRect(hdc, winRect{cx - a.s(3), trTop, cx + a.s(3), trBot}, a.s(4), colTrack, colTrack, false)
		fMid := (trTop + trBot) / 2
		fillSolidRect(hdc, winRect{cx - a.s(6), fMid, cx + a.s(6), fMid + 1}, colBorderStr)

		ty := trTop + int32(float64(12-val)/24.0*float64(trBot-trTop))
		fCol := colAccent
		if !st.Connected {
			fCol = colDisabled
		}
		if ty < fMid {
			fillRoundRect(hdc, winRect{cx - a.s(3), ty, cx + a.s(3), fMid}, a.s(4), fCol, fCol, false)
		} else if ty > fMid {
			fillRoundRect(hdc, winRect{cx - a.s(3), fMid, cx + a.s(3), ty}, a.s(4), fCol, fCol, false)
		}
		tFill := colText
		if a.draggingEqIdx == i {
			tFill = colAccent
		} else if !st.Connected {
			tFill = colDisabled
		}
		fillCircle(hdc, cx, ty, a.s(7), tFill, fCol, a.s(2))

		drawText(hdc, eqBandLabels[i], winRect{fx, trBot + a.s(10), fx + colW, trBot + a.s(26)}, colMuted, a.fTiny, dtCenter|dtVCenter|dtSingleLine)
	}

	// Footer buttons
	btnY := c.bottom - a.s(48)
	a.drawButton(hdc, winRect{c.left + inPad, btnY, c.left + inPad + a.s(110), btnY + a.s(36)}, a.t("eq_reset"), "eq_preset", "flat", false, false, false, !st.Connected, a.fSub)
	a.drawButton(hdc, winRect{c.right - inPad - a.s(146), btnY, c.right - inPad, btnY + a.s(36)}, a.t("eq_apply"), "eq_apply", "", true, false, false, !st.Connected, a.fSub)

	return y + cardH + a.s(12)
}

func (a *nativeWinApp) paintTouchTab(hdc uintptr, st DeviceState, pad, y int32) int32 {
	cardW := a.w - pad*2
	inPad := a.s(14)

	for sideIdx, titleKey := range []string{"touch_left", "touch_right"} {
		cardH := a.s(216)
		c := winRect{pad, y, pad + cardW, y + cardH}
		fillRoundRect(hdc, c, a.s(16), colSurface, colBorder, true)
		drawText(hdc, a.t(titleKey), winRect{c.left + inPad, c.top + a.s(12), c.right - inPad, c.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)

		ry := c.top + a.s(38)
		for _, gd := range gestureDefs {
			gkey := gd[1]
			if sideIdx == 1 {
				gkey = gd[2]
			}
			drawText(hdc, a.t("g_"+gd[0]), winRect{c.left + inPad, ry, c.left + a.s(165), ry + a.s(34)}, colText, a.fBody, dtLeft|dtVCenter|dtSingleLine)
			fnID := st.Keys[gkey]
			selTxt := a.t(fmt.Sprintf("fn_%d", fnID)) + "   ▾"
			selR := winRect{c.right - inPad - a.s(190), ry, c.right - inPad, ry + a.s(34)}
			a.drawButton(hdc, selR, selTxt, "key_pick", gkey, false, false, false, !st.Connected, a.fSub)
			ry += a.s(42)
		}
		y += cardH + a.s(12)
	}
	return y
}

func (a *nativeWinApp) paintSettingsTab(hdc uintptr, st DeviceState, paired []PairedDevice, pad, y int32) (int32, winRect, winRect) {
	cardW := a.w - pad*2
	inPad := a.s(14)

	// 1. Bluetooth Target Card
	btH := a.s(210)
	c1 := winRect{pad, y, pad + cardW, y + btH}
	fillRoundRect(hdc, c1, a.s(16), colSurface, colBorder, true)
	drawText(hdc, a.t("bt_device"), winRect{c1.left + inPad, c1.top + a.s(12), c1.right - a.s(110), c1.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	a.drawButton(hdc, winRect{c1.right - inPad - a.s(96), c1.top + a.s(8), c1.right - inPad, c1.top + a.s(34)}, a.t("scan_paired"), "scan_paired", "", false, true, false, false, a.fTiny)

	drawText(hdc, a.t("select_device"), winRect{c1.left + inPad, c1.top + a.s(40), c1.right - inPad, c1.top + a.s(56)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine)
	pairedLbl := st.Mac + "   ▾"
	for _, d := range paired {
		if strings.EqualFold(d.Mac, st.Mac) {
			pairedLbl = fmt.Sprintf("%s (%s)   ▾", d.Name, d.Mac)
			break
		}
	}
	a.drawButton(hdc, winRect{c1.left + inPad, c1.top + a.s(58), c1.right - inPad, c1.top + a.s(92)}, pairedLbl, "paired_pick", "", false, false, false, false, a.fSub)

	drawText(hdc, a.t("manual_mac"), winRect{c1.left + inPad, c1.top + a.s(102), c1.right - inPad, c1.top + a.s(118)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine)
	macBoxOuter := winRect{c1.left + inPad, c1.top + a.s(122), c1.right - inPad - a.s(96), c1.top + a.s(158)}
	fillRoundRect(hdc, macBoxOuter, a.s(9), colElevated, colBorderStr, true)
	macEditRect := winRect{macBoxOuter.left + a.s(8), macBoxOuter.top + a.s(7), macBoxOuter.right - a.s(8), macBoxOuter.bottom - a.s(5)}
	a.drawButton(hdc, winRect{macBoxOuter.right + a.s(8), macBoxOuter.top, c1.right - inPad, macBoxOuter.bottom}, a.t("connect"), "connect_mac", "", true, false, false, false, a.fSub)

	drawText(hdc, a.t("spp_hint"), winRect{c1.left + inPad, c1.top + a.s(166), c1.right - inPad, c1.bottom - a.s(8)}, colMuted, a.fTiny, dtLeft|dtWordBreak)
	y += btH + a.s(12)

	// 2. Rename Card
	renH := a.s(106)
	c2 := winRect{pad, y, pad + cardW, y + renH}
	fillRoundRect(hdc, c2, a.s(16), colSurface, colBorder, true)
	drawText(hdc, a.t("rename_title"), winRect{c2.left + inPad, c2.top + a.s(12), c2.right - inPad, c2.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	drawText(hdc, a.t("rename_label"), winRect{c2.left + inPad, c2.top + a.s(34), c2.right - inPad, c2.top + a.s(50)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine)
	nameOuter := winRect{c2.left + inPad, c2.top + a.s(54), c2.right - inPad - a.s(84), c2.top + a.s(90)}
	fillRoundRect(hdc, nameOuter, a.s(9), colElevated, colBorderStr, true)
	nameEditRect := winRect{nameOuter.left + a.s(8), nameOuter.top + a.s(7), nameOuter.right - a.s(8), nameOuter.bottom - a.s(5)}
	a.drawButton(hdc, winRect{nameOuter.right + a.s(8), nameOuter.top, c2.right - inPad, nameOuter.bottom}, a.t("save"), "rename_save", "", false, false, false, !st.Connected, a.fSub)
	y += renH + a.s(12)

	// 3. Hardware Info Card
	infH := a.s(166)
	c3 := winRect{pad, y, pad + cardW, y + infH}
	fillRoundRect(hdc, c3, a.s(16), colSurface, colBorder, true)
	drawText(hdc, a.t("hardware_info"), winRect{c3.left + inPad, c3.top + a.s(12), c3.right - inPad, c3.top + a.s(28)}, colMuted, a.fHead, dtLeft|dtVCenter|dtSingleLine)
	fw := st.Firmware
	if fw == "" {
		fw = "--"
	}
	infoRows := [][2]string{
		{"model", "oraimo SpaceBuds Z (OTW-625)"},
		{"protocol", "Bluetrum AB Mate (RFCOMM Ch. 1)"},
		{"firmware", fw},
		{"main_bud", strings.ToUpper(st.MainSide)},
		{"mac_addr", st.Mac},
	}
	ry := c3.top + a.s(36)
	for _, ir := range infoRows {
		drawText(hdc, a.t(ir[0]), winRect{c3.left + inPad, ry, c3.left + a.s(140), ry + a.s(22)}, colMuted, a.fSub, dtLeft|dtVCenter|dtSingleLine)
		fnt := a.fSub
		if ir[0] == "mac_addr" {
			fnt = a.fMono
		}
		drawText(hdc, ir[1], winRect{c3.left + a.s(130), ry, c3.right - inPad, ry + a.s(22)}, colText, fnt, dtRight|dtVCenter|dtSingleLine)
		ry += a.s(24)
	}
	return y + infH + a.s(12), macEditRect, nameEditRect
}

func getEditText(hwnd uintptr) string {
	var buf [256]uint16
	n, _, _ := procGetWindowTextW.Call(hwnd, uintptr(unsafe.Pointer(&buf[0])), uintptr(len(buf)))
	return strings.TrimSpace(syscall.UTF16ToString(buf[:n]))
}

func setEditText(hwnd uintptr, s string) {
	if hwnd == 0 {
		return
	}
	curFocus, _, _ := procGetFocus.Call()
	if curFocus == hwnd {
		return
	}
	u16, _ := syscall.UTF16PtrFromString(s)
	procSetWindowTextW.Call(hwnd, uintptr(unsafe.Pointer(u16)))
}

func (a *nativeWinApp) showPopupMenu(items []string, checkedIdx int, anchor winRect) int {
	menu, _, _ := procCreatePopupMenu.Call()
	if menu == 0 {
		return -1
	}
	defer procDestroyMenu.Call(menu)
	for i, txt := range items {
		u16, _ := syscall.UTF16PtrFromString(txt)
		flags := uintptr(mfString)
		if i == checkedIdx {
			flags |= mfChecked
		}
		procAppendMenuW.Call(menu, flags, uintptr(i+1), uintptr(unsafe.Pointer(u16)))
	}
	pt := winPoint{x: anchor.left, y: anchor.bottom}
	procClientToScreen.Call(a.hwnd, uintptr(unsafe.Pointer(&pt)))
	cmd, _, _ := procTrackPopupMenu.Call(menu, tpmReturnCmd|tpmLeftAlign, uintptr(pt.x), uintptr(pt.y), 0, a.hwnd, 0)
	if cmd == 0 {
		return -1
	}
	return int(cmd) - 1
}

func (a *nativeWinApp) volFromX(x int32) int {
	r := a.volTrackRect
	if r.right <= r.left {
		return 50
	}
	rel := float64(x-r.left) / float64(r.right-r.left)
	if rel < 0 {
		rel = 0
	}
	if rel > 1 {
		rel = 1
	}
	return int(math.Round(rel * 100))
}

func (a *nativeWinApp) eqFromY(idx int, y int32) int {
	r := a.eqFaderRects[idx]
	top := r.top + a.s(6)
	bot := r.bottom - a.s(6)
	if bot <= top {
		return 0
	}
	rel := float64(y-top) / float64(bot-top)
	if rel < 0 {
		rel = 0
	}
	if rel > 1 {
		rel = 1
	}
	return int(math.Round(12 - rel*24))
}

func (a *nativeWinApp) handleClick(x, y int32) {
	procSetFocus.Call(a.hwnd)
	for i := len(a.hits) - 1; i >= 0; i-- {
		hz := a.hits[i]
		if !hz.rect.contains(x, y) {
			continue
		}
		if hz.disabled {
			return
		}
		switch hz.id {
		case "alert_close":
			a.mu.Lock()
			a.alertVisible = false
			a.mu.Unlock()
			procInvalidateRect.Call(a.hwnd, 0, 0)
		case "lang":
			if a.lang == "en" {
				a.lang = "ar"
			} else {
				a.lang = "en"
			}
			procInvalidateRect.Call(a.hwnd, 0, 0)
		case "tab":
			a.activeTab = hz.extra
			a.scrollY = 0
			procInvalidateRect.Call(a.hwnd, 0, 0)
		case "conn":
			if a.client.State().Connected {
				msg := "Control channel released"
				if a.lang == "ar" {
					msg = "تم فصل قناة التحكم — تقدر تفتح تطبيق الموبايل"
				}
				a.runCmd(func() (DeviceState, error) { return a.client.Disconnect(), nil }, msg)
			} else {
				mac := getEditText(a.editMac)
				a.runCmd(func() (DeviceState, error) { return a.client.Connect(mac) }, a.t("connected"))
			}
		case "connect_mac":
			mac := getEditText(a.editMac)
			a.runCmd(func() (DeviceState, error) { return a.client.Connect(mac) }, a.t("connected"))
		case "refresh":
			if a.client.State().Connected {
				a.runCmd(func() (DeviceState, error) { return a.client.RefreshAll() }, "")
			} else {
				mac := getEditText(a.editMac)
				a.runCmd(func() (DeviceState, error) { return a.client.Connect(mac) }, a.t("connected"))
			}
		case "anc":
			mode := hz.extra
			a.runCmd(func() (DeviceState, error) { return a.client.SetAnc(mode) }, "")
		case "vol_slider":
			a.draggingVol = true
			procSetCapture.Call(a.hwnd)
			v := a.volFromX(x)
			a.localVol = v
			a.hasLocalVol = true
			a.volIgnoreUntil = time.Now().Add(1500 * time.Millisecond)
			procSetTimer.Call(a.hwnd, timerVolSend, 150, 0)
			procInvalidateRect.Call(a.hwnd, 0, 0)
		case "vol_preset":
			var pct int
			fmt.Sscanf(hz.extra, "%d", &pct)
			a.localVol = pct
			a.hasLocalVol = true
			a.volIgnoreUntil = time.Now().Add(1200 * time.Millisecond)
			msg := fmt.Sprintf("Earbuds internal volume set to %d%%", pct)
			if a.lang == "ar" {
				msg = fmt.Sprintf("تم ضبط صوت السماعة الداخلي على %d%%", pct)
			}
			a.runCmd(func() (DeviceState, error) { return a.client.SetEarbudVolume(pct) }, msg)
			procInvalidateRect.Call(a.hwnd, 0, 0)
		case "toggle_game":
			next := !a.client.State().GameMode
			a.runCmd(func() (DeviceState, error) { return a.client.SetGameMode(next) }, "")
		case "toggle_mp":
			next := !a.client.State().MultipointEnabled
			a.runCmd(func() (DeviceState, error) { return a.client.SetMultipoint(next) }, "")
		case "find":
			st := a.client.State()
			nxt := hz.extra
			if st.FindActive && st.FindSide != nil && *st.FindSide == hz.extra {
				nxt = "off"
			}
			a.runCmd(func() (DeviceState, error) { return a.client.SetFindDevice(nxt) }, "")
		case "mp_action":
			parts := strings.SplitN(hz.extra, "|", 2)
			if len(parts) == 2 {
				act, mac := parts[0], parts[1]
				a.runCmd(func() (DeviceState, error) { return a.client.MultipointAction(act, mac) }, "")
			}
		case "eq_preset":
			p := hz.extra
			a.eqIgnoreUntil = time.Time{}
			msg := "EQ preset applied"
			if a.lang == "ar" {
				msg = "تم تطبيق وضع الصوت"
			}
			a.runCmd(func() (DeviceState, error) { return a.client.SetEq(p, nil) }, msg)
		case "eq_fader":
			var idx int
			fmt.Sscanf(hz.extra, "%d", &idx)
			if idx >= 0 && idx < 10 {
				a.draggingEqIdx = idx
				procSetCapture.Call(a.hwnd)
				a.localGains[idx] = a.eqFromY(idx, y)
				a.eqIgnoreUntil = time.Now().Add(1600 * time.Millisecond)
				procSetTimer.Call(a.hwnd, timerEqSend, 240, 0)
				procInvalidateRect.Call(a.hwnd, 0, 0)
			}
		case "eq_apply":
			gains := append([]int(nil), a.localGains[:]...)
			a.eqIgnoreUntil = time.Time{}
			msg := "Custom EQ applied"
			if a.lang == "ar" {
				msg = "تم حفظ الـ EQ المخصص على السماعة"
			}
			a.runCmd(func() (DeviceState, error) { return a.client.SetEq("custom", gains) }, msg)
		case "key_pick":
			gkey := hz.extra
			curFn := a.client.State().Keys[gkey]
			items := make([]string, len(keyFnOrder))
			checked := -1
			for idx, fid := range keyFnOrder {
				items[idx] = a.t(fmt.Sprintf("fn_%d", fid))
				if fid == curFn {
					checked = idx
				}
			}
			chosen := a.showPopupMenu(items, checked, hz.rect)
			if chosen >= 0 && chosen < len(keyFnOrder) {
				fid := keyFnOrder[chosen]
				msg := "Touch control updated"
				if a.lang == "ar" {
					msg = "تم حفظ تخصيص اللمس"
				}
				a.runCmd(func() (DeviceState, error) { return a.client.SetKeyMapping(gkey, fid) }, msg)
			}
		case "scan_paired":
			go func() {
				devs := discoverPairedDevices()
				a.mu.Lock()
				a.paired = devs
				a.mu.Unlock()
				a.postRedraw()
			}()
		case "paired_pick":
			a.mu.Lock()
			devs := append([]PairedDevice(nil), a.paired...)
			a.mu.Unlock()
			if len(devs) == 0 {
				devs = discoverPairedDevices()
				a.mu.Lock()
				a.paired = devs
				a.mu.Unlock()
			}
			items := make([]string, len(devs))
			curMac := strings.ToUpper(getEditText(a.editMac))
			checked := -1
			for i, d := range devs {
				items[i] = fmt.Sprintf("%s (%s)", d.Name, d.Mac)
				if strings.EqualFold(d.Mac, curMac) {
					checked = i
				}
			}
			chosen := a.showPopupMenu(items, checked, hz.rect)
			if chosen >= 0 && chosen < len(devs) {
				u16, _ := syscall.UTF16PtrFromString(devs[chosen].Mac)
				procSetWindowTextW.Call(a.editMac, uintptr(unsafe.Pointer(u16)))
				a.mu.Lock()
				a.state.Mac = devs[chosen].Mac
				a.mu.Unlock()
				procInvalidateRect.Call(a.hwnd, 0, 0)
			}
		case "rename_save":
			newName := getEditText(a.editName)
			if newName != "" {
				msg := "Bluetooth name updated"
				if a.lang == "ar" {
					msg = "تم تغيير اسم السماعة"
				}
				a.runCmd(func() (DeviceState, error) { return a.client.Rename(newName) }, msg)
			}
		}
		return
	}
}

func wndProc(hwnd, msg, wParam, lParam uintptr) uintptr {
	a := globalApp
	if a == nil {
		r, _, _ := procDefWindowProcW.Call(hwnd, msg, wParam, lParam)
		return r
	}

	switch msg {
	case wmEraseBkgnd:
		return 1

	case wmSize:
		a.w = int32(lParam & 0xFFFF)
		a.h = int32((lParam >> 16) & 0xFFFF)
		procInvalidateRect.Call(hwnd, 0, 0)
		return 0

	case wmDpiChanged:
		newDpi := int32(wParam & 0xFFFF)
		if newDpi >= 96 {
			a.dpi = newDpi
			a.createFonts()
			procInvalidateRect.Call(hwnd, 0, 0)
		}
		return 0

	case wmCtlColorEdit:
		procSetTextColor.Call(wParam, uintptr(colText))
		procSetBkColor.Call(wParam, uintptr(colElevated))
		return a.hBrushEdit

	case wmAppState:
		a.mu.Lock()
		mac := a.state.Mac
		name := a.state.Name
		a.mu.Unlock()
		setEditText(a.editMac, mac)
		setEditText(a.editName, name)
		procInvalidateRect.Call(hwnd, 0, 0)
		return 0

	case wmTimer:
		switch wParam {
		case timerAlertHide:
			procKillTimer.Call(hwnd, timerAlertHide)
			a.mu.Lock()
			a.alertVisible = false
			a.mu.Unlock()
			procInvalidateRect.Call(hwnd, 0, 0)
		case timerVolSend:
			procKillTimer.Call(hwnd, timerVolSend)
			v := a.localVol
			a.runCmd(func() (DeviceState, error) { return a.client.SetEarbudVolume(v) }, "")
		case timerEqSend:
			procKillTimer.Call(hwnd, timerEqSend)
			gains := append([]int(nil), a.localGains[:]...)
			a.runCmd(func() (DeviceState, error) { return a.client.SetEq("custom", gains) }, "")
		}
		return 0

	case wmPaint:
		var ps paintStruct
		hdc, _, _ := procBeginPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		if a.w > 0 && a.h > 0 {
			memDC, _, _ := procCreateCompatibleDC.Call(hdc)
			memBmp, _, _ := procCreateCompatBmp.Call(hdc, uintptr(a.w), uintptr(a.h))
			oldBmp, _, _ := procSelectObject.Call(memDC, memBmp)
			a.paint(memDC)
			procBitBlt.Call(hdc, 0, 0, uintptr(a.w), uintptr(a.h), memDC, 0, 0, srccopy)
			procSelectObject.Call(memDC, oldBmp)
			procDeleteObject.Call(memBmp)
			procDeleteDC.Call(memDC)
		}
		procEndPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		return 0

	case wmMouseMove:
		x := int32(int16(lParam & 0xFFFF))
		y := int32(int16((lParam >> 16) & 0xFFFF))
		if a.draggingVol {
			v := a.volFromX(x)
			if v != a.localVol {
				a.localVol = v
				a.hasLocalVol = true
				a.volIgnoreUntil = time.Now().Add(1500 * time.Millisecond)
				procSetTimer.Call(hwnd, timerVolSend, 150, 0)
				procInvalidateRect.Call(hwnd, 0, 0)
			}
			return 0
		}
		if a.draggingEqIdx >= 0 {
			val := a.eqFromY(a.draggingEqIdx, y)
			if val != a.localGains[a.draggingEqIdx] {
				a.localGains[a.draggingEqIdx] = val
				a.eqIgnoreUntil = time.Now().Add(1600 * time.Millisecond)
				procSetTimer.Call(hwnd, timerEqSend, 240, 0)
				procInvalidateRect.Call(hwnd, 0, 0)
			}
			return 0
		}
		newID, newExtra := "", ""
		hand := false
		for i := len(a.hits) - 1; i >= 0; i-- {
			hz := a.hits[i]
			if hz.rect.contains(x, y) {
				if !hz.disabled {
					newID, newExtra = hz.id, hz.extra
					hand = true
				}
				break
			}
		}
		if hand {
			procSetCursor.Call(a.curHand)
		} else {
			procSetCursor.Call(a.curArrow)
		}
		if newID != a.hoverID || newExtra != a.hoverExtra {
			a.hoverID, a.hoverExtra = newID, newExtra
			procInvalidateRect.Call(hwnd, 0, 0)
		}
		return 0

	case wmLButtonDown:
		x := int32(int16(lParam & 0xFFFF))
		y := int32(int16((lParam >> 16) & 0xFFFF))
		a.handleClick(x, y)
		return 0

	case wmLButtonUp:
		if a.draggingVol {
			a.draggingVol = false
			procReleaseCapture.Call()
			procKillTimer.Call(hwnd, timerVolSend)
			v := a.localVol
			a.runCmd(func() (DeviceState, error) { return a.client.SetEarbudVolume(v) }, "")
			procInvalidateRect.Call(hwnd, 0, 0)
		}
		if a.draggingEqIdx >= 0 {
			a.draggingEqIdx = -1
			procReleaseCapture.Call()
			procKillTimer.Call(hwnd, timerEqSend)
			gains := append([]int(nil), a.localGains[:]...)
			a.runCmd(func() (DeviceState, error) { return a.client.SetEq("custom", gains) }, "")
			procInvalidateRect.Call(hwnd, 0, 0)
		}
		return 0

	case wmMouseWheel:
		delta := int16((wParam >> 16) & 0xFFFF)
		if a.maxScroll > 0 {
			step := a.s(42)
			if delta > 0 {
				a.scrollY -= step
			} else {
				a.scrollY += step
			}
			if a.scrollY < 0 {
				a.scrollY = 0
			}
			if a.scrollY > a.maxScroll {
				a.scrollY = a.maxScroll
			}
			procInvalidateRect.Call(hwnd, 0, 0)
		}
		return 0

	case wmDestroy:
		a.client.Disconnect()
		a.destroyFonts()
		if a.hBrushEdit != 0 {
			procDeleteObject.Call(a.hBrushEdit)
		}
		procPostQuitMessage.Call(0)
		return 0
	}

	r, _, _ := procDefWindowProcW.Call(hwnd, msg, wParam, lParam)
	return r
}

func runNativeGUI() {
	runtime.LockOSThread()

	// Enable Per-Monitor V2 HiDPI scaling
	procSetDpiAwareCtx.Call(^uintptr(3)) // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 (-4)

	hInst, _, _ := procGetModuleHandleW.Call(0)
	curArrow, _, _ := procLoadCursorW.Call(0, idcArrow)
	curHand, _, _ := procLoadCursorW.Call(0, idcHand)
	hIconBig, _, _ := procLoadImageW.Call(hInst, 1, imageIcon, 32, 32, 0)
	hIconSm, _, _ := procLoadImageW.Call(hInst, 1, imageIcon, 16, 16, 0)
	hIconBrand, _, _ := procLoadImageW.Call(hInst, 1, imageIcon, 40, 40, 0)
	hBrushEdit, _, _ := procCreateSolidBrush.Call(uintptr(colElevated))

	app := &nativeWinApp{
		hInst:         hInst,
		hIconBrand:    hIconBrand,
		hBrushEdit:    hBrushEdit,
		curArrow:      curArrow,
		curHand:       curHand,
		dpi:           96,
		lang:          "en",
		activeTab:     "overview",
		draggingEqIdx: -1,
	}
	app.client = newSpaceBudsClient(func(st DeviceState) {
		app.mu.Lock()
		app.state = st
		app.mu.Unlock()
		app.postRedraw()
	})
	app.state = app.client.State()
	copy(app.localGains[:], app.state.Eq.Gains)
	globalApp = app
	globalWndProc = syscall.NewCallback(wndProc)

	clsName, _ := syscall.UTF16PtrFromString("SpaceBudsZOledClass")
	winTitle, _ := syscall.UTF16PtrFromString("oraimo SpaceBuds Z")

	wc := wndClassExW{
		cbSize:        uint32(unsafe.Sizeof(wndClassExW{})),
		style:         csHRedraw | csVRedraw,
		lpfnWndProc:   globalWndProc,
		hInstance:     hInst,
		hIcon:         hIconBig,
		hCursor:       curArrow,
		lpszClassName: clsName,
		hIconSm:       hIconSm,
	}
	procRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))

	// Center 480x840 window on primary monitor
	rc := winRect{0, 0, 480, 840}
	procAdjustWindowRectEx.Call(uintptr(unsafe.Pointer(&rc)), wsOverlappedWindow|wsClipChildren, 0, 0)
	winW := rc.right - rc.left
	winH := rc.bottom - rc.top
	scrW, _, _ := procGetSystemMetrics.Call(0)
	scrH, _, _ := procGetSystemMetrics.Call(1)
	posX := (int32(scrW) - winW) / 2
	posY := (int32(scrH) - winH) / 2
	if posX < 20 {
		posX = 20
	}
	if posY < 20 {
		posY = 20
	}

	hwnd, _, _ := procCreateWindowExW.Call(
		0,
		uintptr(unsafe.Pointer(clsName)),
		uintptr(unsafe.Pointer(winTitle)),
		wsOverlappedWindow|wsClipChildren|wsVisible,
		uintptr(posX), uintptr(posY), uintptr(winW), uintptr(winH),
		0, 0, hInst, 0,
	)
	if hwnd == 0 {
		return
	}
	app.hwnd = hwnd

	// Native Windows 10/11 Dark Titlebar
	dark := int32(1)
	procDwmSetWinAttr.Call(hwnd, 20, uintptr(unsafe.Pointer(&dark)), 4)
	procDwmSetWinAttr.Call(hwnd, 19, uintptr(unsafe.Pointer(&dark)), 4)

	if hIconBig != 0 {
		procSendMessageW.Call(hwnd, wmSetIcon, 1, hIconBig)
	}
	if hIconSm != 0 {
		procSendMessageW.Call(hwnd, wmSetIcon, 0, hIconSm)
	}

	if d, _, _ := procGetDpiForWindow.Call(hwnd); d >= 96 {
		app.dpi = int32(d)
	}
	app.createFonts()

	// Create dark native Win32 EDIT child controls for MAC & Rename (shown on Device tab)
	editCls, _ := syscall.UTF16PtrFromString("EDIT")
	macInit, _ := syscall.UTF16PtrFromString(app.state.Mac)
	nameInit, _ := syscall.UTF16PtrFromString(app.state.Name)
	app.editMac, _, _ = procCreateWindowExW.Call(
		0, uintptr(unsafe.Pointer(editCls)), uintptr(unsafe.Pointer(macInit)),
		wsChild|wsTabStop|esAutoHScroll, 0, 0, 100, 24, hwnd, 101, hInst, 0,
	)
	app.editName, _, _ = procCreateWindowExW.Call(
		0, uintptr(unsafe.Pointer(editCls)), uintptr(unsafe.Pointer(nameInit)),
		wsChild|wsTabStop|esAutoHScroll, 0, 0, 100, 24, hwnd, 102, hInst, 0,
	)
	procSendMessageW.Call(app.editMac, wmSetFont, app.fMono, 1)
	procSendMessageW.Call(app.editName, wmSetFont, app.fBody, 1)

	var cr winRect
	procGetClientRect.Call(hwnd, uintptr(unsafe.Pointer(&cr)))
	app.w = cr.right - cr.left
	app.h = cr.bottom - cr.top

	procShowWindow.Call(hwnd, swShow)
	procUpdateWindow.Call(hwnd)

	// Background paired-device discovery + auto-connect
	go func() {
		devs := discoverPairedDevices()
		app.mu.Lock()
		app.paired = devs
		app.mu.Unlock()
		app.postRedraw()
	}()
	go func() {
		if st, err := app.client.Connect(""); err == nil {
			app.mu.Lock()
			app.state = st
			app.mu.Unlock()
			app.postRedraw()
		}
	}()

	var m winMsg
	for {
		ret, _, _ := procGetMessageW.Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
		if int32(ret) <= 0 {
			break
		}
		procTranslateMessage.Call(uintptr(unsafe.Pointer(&m)))
		procDispatchMessageW.Call(uintptr(unsafe.Pointer(&m)))
	}
}
