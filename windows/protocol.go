package main

import (
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
)

const (
	xorKey            = 0xAD
	defaultMac        = "78:15:2D:61:55:B0"
	frameTypeRequest  = 1
	frameTypeResponse = 2
	frameTypeNotify   = 3

	cmdEq           = 0x20
	cmdMusicControl = 0x21
	cmdKey          = 0x22
	cmdWorkMode     = 0x25
	cmdDeviceInfo   = 0x27
	cmdNotify       = 0x28
	cmdAncMode      = 0x2C
	cmdBtName       = 0x2D
	cmdMultipoint   = 0x33

	infoPower            = 0x01
	infoFirmware         = 0x02
	infoBtName           = 0x03
	infoEq               = 0x04
	infoKey              = 0x05
	infoVolume           = 0x06
	infoWorkMode         = 0x08
	infoAncMode          = 0x0C
	infoTwsConnected     = 0x0E
	infoMainSide         = 0x16
	infoMultipointStatus = 0x19
	infoMultipointInfo   = 0x1A
	infoCapabilities     = 0xFE
	infoMaxPacketSize    = 0xFF

	mpStatus     = 0x01
	mpConnect    = 0x02
	mpDisconnect = 0x03
	mpUnpair     = 0x04
)

type eqPreset struct {
	Mode  int
	Gains [10]int
}

var eqPresets = map[string]eqPreset{
	"flat":     {0, [10]int{0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
	"standard": {1, [10]int{-2, 0, 5, 4, -2, -2, 0, 0, 4, 4}},
	"havybass": {2, [10]int{3, 1, 0, -2, -4, -4, -2, 0, 1, 2}},
	"rock":     {3, [10]int{0, 8, 8, 4, 0, 0, 0, 0, 5, 5}},
	"jazz":     {4, [10]int{0, 0, 0, 4, 4, 4, 0, 5, 3, 4}},
	"vocal":    {5, [10]int{-2, 0, 0, 2, 2, 0, 0, 0, 4, 4}},
	"custom":   {6, [10]int{0, 0, 0, 0, 0, 0, 0, 0, 0, 0}},
}

var eqModeToName = map[int]string{
	0: "flat", 1: "standard", 2: "havybass", 3: "rock", 4: "jazz", 5: "vocal", 6: "custom",
}

var eqBandLabels = []string{"31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"}

var keyTypeByName = map[string]byte{
	"left_single":  0x01,
	"right_single": 0x02,
	"left_double":  0x03,
	"right_double": 0x04,
	"left_triple":  0x05,
	"right_triple": 0x06,
	"left_long":    0x07,
	"right_long":   0x08,
}

var keyNameByType = map[byte]string{
	0x01: "left_single",
	0x02: "right_single",
	0x03: "left_double",
	0x04: "right_double",
	0x05: "left_triple",
	0x06: "right_triple",
	0x07: "left_long",
	0x08: "right_long",
}

type BatteryInfo struct {
	Percent  *int
	Charging bool
}

type MultipointEndpoint struct {
	Mac       string
	Name      string
	Connected bool
}

type PairedDevice struct {
	Mac       string
	Name      string
	Connected bool
}

type EqState struct {
	Mode   int
	Preset string
	Gains  []int
}

type BatteryDeck struct {
	Left  BatteryInfo
	Right BatteryInfo
	Case  BatteryInfo
}

type DeviceState struct {
	Mac               string
	Connected         bool
	Name              string
	Firmware          string
	MaxPacketSize     int
	Battery           BatteryDeck
	AncMode           string
	AncModeCode       int
	GameMode          bool
	MultipointEnabled bool
	MultipointDevices []MultipointEndpoint
	Eq                EqState
	Keys              map[string]int
	TwsConnected      bool
	MainSide          string
	FindActive        bool
	FindSide          *string
	EarbudVolume      *int
}

func newDefaultState(mac string) DeviceState {
	if mac == "" {
		mac = defaultMac
	}
	return DeviceState{
		Mac:               strings.ToUpper(mac),
		Name:              "oraimo SpaceBuds Z",
		MaxPacketSize:     255,
		AncMode:           "off",
		MultipointDevices: []MultipointEndpoint{},
		Eq: EqState{
			Mode:   2,
			Preset: "havybass",
			Gains:  []int{3, 1, 0, -2, -4, -4, -2, 0, 1, 2},
		},
		Keys:         map[string]int{},
		TwsConnected: true,
		MainSide:     "right",
	}
}

func cloneState(s DeviceState) DeviceState {
	out := s
	out.MultipointDevices = append([]MultipointEndpoint(nil), s.MultipointDevices...)
	out.Eq.Gains = append([]int(nil), s.Eq.Gains...)
	out.Keys = make(map[string]int, len(s.Keys))
	for k, v := range s.Keys {
		out.Keys[k] = v
	}
	if s.FindSide != nil {
		v := *s.FindSide
		out.FindSide = &v
	}
	if s.EarbudVolume != nil {
		v := *s.EarbudVolume
		out.EarbudVolume = &v
	}
	return out
}

type Frame struct {
	Seq       byte
	Cmd       byte
	FrameType byte
	Frag      byte
	Payload   []byte
}

func (f Frame) totalFragments() int { return int((f.Frag>>4)&0x0F) + 1 }
func (f Frame) fragmentIndex() int  { return int(f.Frag & 0x0F) }

type TLV struct {
	ID    byte
	Value []byte
}

func encodeFrame(seq byte, cmd byte, payload []byte, frameType byte) []byte {
	out := make([]byte, 5+len(payload))
	out[0] = seq & 0x0F
	out[1] = cmd
	out[2] = frameType
	out[3] = 0
	out[4] = byte(len(payload))
	copy(out[5:], payload)
	return out
}

func encodeTLV(id byte, val []byte) []byte {
	out := make([]byte, 2+len(val))
	out[0] = id
	out[1] = byte(len(val))
	copy(out[2:], val)
	return out
}

func parseTLVs(payload []byte) []TLV {
	var out []TLV
	for i := 0; i+2 <= len(payload); {
		tid := payload[i]
		tlen := int(payload[i+1])
		if i+2+tlen > len(payload) {
			break
		}
		v := make([]byte, tlen)
		copy(v, payload[i+2:i+2+tlen])
		out = append(out, TLV{ID: tid, Value: v})
		i += 2 + tlen
	}
	return out
}

func buildDeviceInfoQuery(ids ...byte) []byte {
	out := make([]byte, len(ids)*2)
	for i, id := range ids {
		out[i*2] = id
		out[i*2+1] = 0
	}
	return out
}

// Verified 3-byte TLV [0x01, 0x01, 0..100] for SpaceBuds Z v0.2.5 internal amplifier volume.
func buildVolumePayload(percent int) []byte {
	if percent < 0 {
		percent = 0
	}
	if percent > 100 {
		percent = 100
	}
	return encodeTLV(0x01, []byte{byte(percent)})
}

func buildEqPayload(mode int, gains []int) ([]byte, error) {
	if len(gains) != 10 {
		return nil, errors.New("EQ requires exactly 10 bands")
	}
	out := make([]byte, 12)
	out[0] = 10
	out[1] = byte(mode)
	for i, g := range gains {
		if g < -12 {
			g = -12
		}
		if g > 12 {
			g = 12
		}
		out[2+i] = byte(int8(g))
	}
	return out, nil
}

func xorMacBytes(raw []byte) ([]byte, error) {
	if len(raw) != 6 {
		return nil, fmt.Errorf("expected 6 MAC bytes, got %d", len(raw))
	}
	out := make([]byte, 6)
	for i := 0; i < 6; i++ {
		out[i] = raw[i] ^ xorKey
	}
	return out, nil
}

func macStrToBytes(mac string) ([]byte, error) {
	clean := strings.ReplaceAll(strings.ReplaceAll(strings.TrimSpace(mac), ":", ""), "-", "")
	if len(clean) != 12 {
		return nil, fmt.Errorf("invalid MAC: %q", mac)
	}
	return hex.DecodeString(clean)
}

func macBytesToStr(raw []byte) string {
	return fmt.Sprintf("%02X:%02X:%02X:%02X:%02X:%02X", raw[0], raw[1], raw[2], raw[3], raw[4], raw[5])
}

func decodeBatteryByte(b byte) BatteryInfo {
	pct := int(b & 0x7F)
	chg := (b & 0x80) != 0
	if pct == 0 || pct > 100 {
		if pct == 0 && chg {
			z := 0
			return BatteryInfo{Percent: &z, Charging: true}
		}
		return BatteryInfo{Percent: nil, Charging: chg}
	}
	return BatteryInfo{Percent: &pct, Charging: chg}
}

func parseMultipointEndpoints(val []byte) []MultipointEndpoint {
	out := []MultipointEndpoint{}
	if len(val) < 2 {
		return out
	}
	for i := 1; i < len(val); {
		entryLen := int(val[i])
		i++
		if entryLen < 7 || i+entryLen > len(val) {
			break
		}
		macBytes, err := xorMacBytes(val[i : i+6])
		if err != nil {
			break
		}
		conn := val[i+6] != 0
		name := strings.TrimSpace(string(val[i+7 : i+entryLen]))
		mac := macBytesToStr(macBytes)
		if name == "" {
			name = mac
		}
		out = append(out, MultipointEndpoint{Mac: mac, Name: name, Connected: conn})
		i += entryLen
	}
	return out
}

func applyTLVsToState(st *DeviceState, tlvs []TLV) {
	for _, tlv := range tlvs {
		v := tlv.Value
		switch tlv.ID {
		case infoPower:
			if len(v) >= 3 {
				st.Battery.Left = decodeBatteryByte(v[0])
				st.Battery.Right = decodeBatteryByte(v[1])
				st.Battery.Case = decodeBatteryByte(v[2])
			}
		case infoFirmware:
			if len(v) == 4 {
				ver := binary.LittleEndian.Uint32(v)
				st.Firmware = fmt.Sprintf("v%d.%d.%d", (ver>>16)&0xFF, (ver>>8)&0xFF, ver&0xFF)
			}
		case infoBtName:
			if len(v) > 0 {
				st.Name = strings.TrimSpace(string(v))
			}
		case infoEq:
			if len(v) >= 2 {
				cnt := int(v[0])
				st.Eq.Mode = int(v[1])
				if name, ok := eqModeToName[st.Eq.Mode]; ok {
					st.Eq.Preset = name
				} else {
					st.Eq.Preset = "custom"
				}
				gains := make([]int, 10)
				lim := cnt
				if lim > 10 {
					lim = 10
				}
				if lim > len(v)-2 {
					lim = len(v) - 2
				}
				for i := 0; i < lim; i++ {
					gains[i] = int(int8(v[2+i]))
				}
				st.Eq.Gains = gains
			}
		case infoKey:
			if len(v) > 0 {
				km := map[string]int{}
				for _, kt := range parseTLVs(v) {
					if len(kt.Value) > 0 {
						kname, ok := keyNameByType[kt.ID]
						if !ok {
							kname = fmt.Sprintf("key_%d", kt.ID)
						}
						km[kname] = int(kt.Value[0])
					}
				}
				if len(km) > 0 {
					st.Keys = km
				}
			}
		case infoVolume:
			if len(v) >= 1 {
				vol := int(v[0])
				if vol > 100 {
					vol = 100
				}
				st.EarbudVolume = &vol
			}
		case infoWorkMode:
			if len(v) >= 1 {
				st.GameMode = v[0] != 0
			}
		case infoAncMode:
			if len(v) >= 1 {
				st.AncModeCode = int(v[0])
				switch st.AncModeCode {
				case 1:
					st.AncMode = "anc"
				case 2:
					st.AncMode = "transparency"
				default:
					st.AncMode = "off"
				}
			}
		case infoTwsConnected:
			if len(v) >= 1 {
				st.TwsConnected = v[0] != 0
			}
		case infoMainSide:
			if len(v) >= 1 {
				if v[0] == 1 {
					st.MainSide = "right"
				} else {
					st.MainSide = "left"
				}
			}
		case infoMultipointStatus:
			if len(v) >= 1 {
				st.MultipointEnabled = v[0] != 0
			}
		case infoMultipointInfo:
			st.MultipointDevices = parseMultipointEndpoints(v)
		case infoMaxPacketSize:
			if len(v) >= 1 {
				st.MaxPacketSize = int(v[0])
			}
		}
	}
}

type FrameStreamParser struct {
	buf     []byte
	fragBuf map[uint16]map[int][]byte
}

func newFrameStreamParser() *FrameStreamParser {
	return &FrameStreamParser{fragBuf: map[uint16]map[int][]byte{}}
}

func (p *FrameStreamParser) feed(chunk []byte) []Frame {
	p.buf = append(p.buf, chunk...)
	var out []Frame
	for len(p.buf) >= 5 {
		seq := p.buf[0] & 0x0F
		cmd := p.buf[1]
		ftype := p.buf[2]
		frag := p.buf[3]
		plen := int(p.buf[4])
		if ftype != 1 && ftype != 2 && ftype != 3 {
			p.buf = p.buf[1:]
			continue
		}
		if len(p.buf) < 5+plen {
			break
		}
		payload := make([]byte, plen)
		copy(payload, p.buf[5:5+plen])
		p.buf = p.buf[5+plen:]
		f := Frame{Seq: seq, Cmd: cmd, FrameType: ftype, Frag: frag, Payload: payload}
		if f.totalFragments() == 1 {
			out = append(out, f)
		} else {
			key := (uint16(cmd) << 8) | uint16(ftype)
			parts, ok := p.fragBuf[key]
			if !ok {
				parts = map[int][]byte{}
				p.fragBuf[key] = parts
			}
			parts[f.fragmentIndex()] = payload
			if len(parts) == f.totalFragments() {
				var merged []byte
				for idx := 0; idx < f.totalFragments(); idx++ {
					merged = append(merged, parts[idx]...)
				}
				delete(p.fragBuf, key)
				out = append(out, Frame{Seq: seq, Cmd: cmd, FrameType: ftype, Frag: 0, Payload: merged})
			}
		}
	}
	return out
}
