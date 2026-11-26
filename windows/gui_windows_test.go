//go:build windows

package main

import (
	"testing"
	"unsafe"
)

func TestWin64StructSizes(t *testing.T) {
	if got := unsafe.Sizeof(wndClassExW{}); got != 80 {
		t.Fatalf("WNDCLASSEXW size=%d, want 80", got)
	}
	if got := unsafe.Sizeof(winMsg{}); got != 48 {
		t.Fatalf("MSG size=%d, want 48", got)
	}
	if got := unsafe.Sizeof(paintStruct{}); got != 72 {
		t.Fatalf("PAINTSTRUCT size=%d, want 72", got)
	}
	if got := unsafe.Sizeof(logFontW{}); got != 92 {
		t.Fatalf("LOGFONTW size=%d, want 92", got)
	}
	if got := rgb(0xC2, 0xFF, 0x2E); got != 0x002EFFC2 {
		t.Fatalf("rgb()=0x%08X, want 0x002EFFC2", got)
	}
}
