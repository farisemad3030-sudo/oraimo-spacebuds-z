//go:build windows

package main

import (
	"encoding/binary"
	"errors"
	"fmt"
	"regexp"
	"sort"
	"strings"
	"sync"
	"syscall"
	"unsafe"
)

const (
	afBth          = 32
	sockStream     = 1
	bthProtoRfcomm = 3
	solSocket      = 0xFFFF
	soRcvTimeo     = 0x1006
	soSndTimeo     = 0x1005
	invalidSocket  = ^uintptr(0)
	socketError    = -1
	sndAsync       = 0x0001
	sndMemory      = 0x0004
	sndLoop        = 0x0008
	hkeyLocalMach  = syscall.Handle(0x80000002)
	keyRead        = 0x20019
	errNoMoreItems = 259
)

var (
	ws2          = syscall.NewLazyDLL("ws2_32.dll")
	procWSAStart = ws2.NewProc("WSAStartup")
	procSocket   = ws2.NewProc("socket")
	procConnect  = ws2.NewProc("connect")
	procSend     = ws2.NewProc("send")
	procRecv     = ws2.NewProc("recv")
	procSetOpt   = ws2.NewProc("setsockopt")
	procShutdown = ws2.NewProc("shutdown")
	procClose    = ws2.NewProc("closesocket")
	procLastErr  = ws2.NewProc("WSAGetLastError")

	winmm         = syscall.NewLazyDLL("winmm.dll")
	procPlaySound = winmm.NewProc("PlaySoundW")

	advapi32       = syscall.NewLazyDLL("advapi32.dll")
	procRegEnumKey = advapi32.NewProc("RegEnumKeyExW")

	wsaOnce sync.Once
	wsaErr  error
)

func initWinsock() error {
	wsaOnce.Do(func() {
		var data [512]byte
		r, _, _ := procWSAStart.Call(0x0202, uintptr(unsafe.Pointer(&data[0])))
		if r != 0 {
			wsaErr = fmt.Errorf("WSAStartup failed: %d", r)
		}
	})
	return wsaErr
}

type btConn struct {
	fd uintptr
	mu sync.Mutex
}

func dialBluetoothRFCOMM(mac string, channel uint32) (*btConn, error) {
	if err := initWinsock(); err != nil {
		return nil, err
	}
	rawMac, err := macStrToBytes(mac)
	if err != nil {
		return nil, err
	}
	var btAddr uint64
	for _, b := range rawMac {
		btAddr = (btAddr << 8) | uint64(b)
	}

	fd, _, _ := procSocket.Call(afBth, sockStream, bthProtoRfcomm)
	if fd == invalidSocket {
		code, _, _ := procLastErr.Call()
		return nil, fmt.Errorf("Bluetooth socket creation failed (WSA %d)", code)
	}

	t5 := uint32(5000)
	procSetOpt.Call(fd, solSocket, soSndTimeo, uintptr(unsafe.Pointer(&t5)), 4)
	procSetOpt.Call(fd, solSocket, soRcvTimeo, uintptr(unsafe.Pointer(&t5)), 4)

	var sa [30]byte
	binary.LittleEndian.PutUint16(sa[0:2], afBth)
	binary.LittleEndian.PutUint64(sa[2:10], btAddr)
	binary.LittleEndian.PutUint32(sa[26:30], channel)

	r, _, _ := procConnect.Call(fd, uintptr(unsafe.Pointer(&sa[0])), uintptr(len(sa)))
	if int32(r) == socketError {
		code, _, _ := procLastErr.Call()
		procClose.Call(fd)
		return nil, fmt.Errorf(
			"Could not connect RFCOMM Ch.1 on %s (WSA %d). Connect earbuds in Windows Bluetooth settings and close phone 'oraimo sound'.",
			mac, code,
		)
	}

	t500 := uint32(500)
	procSetOpt.Call(fd, solSocket, soRcvTimeo, uintptr(unsafe.Pointer(&t500)), 4)
	return &btConn{fd: fd}, nil
}

func (c *btConn) Write(p []byte) (int, error) {
	if len(p) == 0 {
		return 0, nil
	}
	r, _, _ := procSend.Call(c.fd, uintptr(unsafe.Pointer(&p[0])), uintptr(len(p)), 0)
	n := int32(r)
	if n == socketError {
		code, _, _ := procLastErr.Call()
		return 0, fmt.Errorf("Bluetooth send error %d", code)
	}
	return int(n), nil
}

func (c *btConn) Read(p []byte) (int, bool, error) {
	if len(p) == 0 {
		return 0, false, nil
	}
	r, _, _ := procRecv.Call(c.fd, uintptr(unsafe.Pointer(&p[0])), uintptr(len(p)), 0)
	n := int32(r)
	if n == socketError {
		code, _, _ := procLastErr.Call()
		if code == 10060 {
			return 0, true, nil
		}
		return 0, false, fmt.Errorf("Bluetooth recv error %d", code)
	}
	return int(n), false, nil
}

func (c *btConn) Close() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.fd == invalidSocket {
		return nil
	}
	procShutdown.Call(c.fd, 2)
	procClose.Call(c.fd)
	c.fd = invalidSocket
	return nil
}

var hex12Re = regexp.MustCompile(`^[0-9a-fA-F]{12}$`)

func discoverPairedDevices() []PairedDevice {
	var devs []PairedDevice
	rootPath, err := syscall.UTF16PtrFromString(`SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices`)
	if err != nil {
		return devs
	}
	var hRoot syscall.Handle
	if err := syscall.RegOpenKeyEx(hkeyLocalMach, rootPath, 0, keyRead, &hRoot); err != nil {
		return devs
	}
	defer syscall.RegCloseKey(hRoot)

	for idx := uint32(0); ; idx++ {
		var nameBuf [256]uint16
		nameLen := uint32(len(nameBuf))
		r, _, _ := procRegEnumKey.Call(
			uintptr(hRoot), uintptr(idx),
			uintptr(unsafe.Pointer(&nameBuf[0])), uintptr(unsafe.Pointer(&nameLen)),
			0, 0, 0, 0,
		)
		if r == errNoMoreItems || r != 0 {
			break
		}
		sub := syscall.UTF16ToString(nameBuf[:nameLen])
		if !hex12Re.MatchString(sub) {
			continue
		}
		mac := strings.ToUpper(fmt.Sprintf("%s:%s:%s:%s:%s:%s", sub[0:2], sub[2:4], sub[4:6], sub[6:8], sub[8:10], sub[10:12]))
		devName := mac

		if subPtr, err := syscall.UTF16PtrFromString(sub); err == nil {
			var hDev syscall.Handle
			if err := syscall.RegOpenKeyEx(hRoot, subPtr, 0, keyRead, &hDev); err == nil {
				if valName, err := syscall.UTF16PtrFromString("Name"); err == nil {
					var valType uint32
					var data [256]byte
					dataLen := uint32(len(data))
					if err := syscall.RegQueryValueEx(hDev, valName, nil, &valType, &data[0], &dataLen); err == nil && dataLen > 0 {
						raw := data[:dataLen]
						if z := strings.IndexByte(string(raw), 0); z >= 0 {
							raw = raw[:z]
						}
						if s := strings.TrimSpace(string(raw)); s != "" {
							devName = s
						}
					}
				}
				syscall.RegCloseKey(hDev)
			}
		}
		devs = append(devs, PairedDevice{Mac: mac, Name: devName})
	}

	sort.Slice(devs, func(i, j int) bool {
		score := func(n string) int {
			ln := strings.ToLower(n)
			if strings.Contains(ln, "spacebuds") {
				return 0
			}
			if strings.Contains(ln, "oraimo") {
				return 1
			}
			return 2
		}
		si, sj := score(devs[i].Name), score(devs[j].Name)
		if si != sj {
			return si < sj
		}
		return strings.ToLower(devs[i].Name) < strings.ToLower(devs[j].Name)
	})
	return devs
}

type platformChime struct {
	mu  sync.Mutex
	buf []byte
}

func (p *platformChime) Start(side string) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	procPlaySound.Call(0, 0, 0)
	wav := generateChimeWav(side)
	p.buf = wav
	r, _, _ := procPlaySound.Call(uintptr(unsafe.Pointer(&p.buf[0])), 0, sndMemory|sndAsync|sndLoop)
	if r == 0 {
		return errors.New("Windows PlaySoundW failed")
	}
	return nil
}

func (p *platformChime) Stop() {
	p.mu.Lock()
	defer p.mu.Unlock()
	procPlaySound.Call(0, 0, 0)
	p.buf = nil
}
