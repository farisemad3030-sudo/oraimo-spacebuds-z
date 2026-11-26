package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"time"
)

var macPattern = regexp.MustCompile(`^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$`)

type SpaceBudsClient struct {
	mu       sync.RWMutex
	cmdMu    sync.Mutex
	state    DeviceState
	conn     *btConn
	seq      byte
	pending  map[byte]chan Frame
	onChange func(DeviceState)
	stopCh   chan struct{}
	chime    platformChime
	savedVol *int
}

func newSpaceBudsClient(onChange func(DeviceState)) *SpaceBudsClient {
	return &SpaceBudsClient{
		state:    newDefaultState(detectDefaultMac()),
		pending:  map[byte]chan Frame{},
		onChange: onChange,
	}
}

func configPath() string {
	base := os.Getenv("APPDATA")
	if base == "" {
		base, _ = os.UserHomeDir()
	}
	return filepath.Join(base, "spacebuds-z", "config.json")
}

func loadSavedMac() string {
	data, err := os.ReadFile(configPath())
	if err == nil {
		var cfg struct {
			Mac string `json:"mac"`
		}
		if json.Unmarshal(data, &cfg) == nil && macPattern.MatchString(strings.TrimSpace(cfg.Mac)) {
			return strings.ToUpper(strings.TrimSpace(cfg.Mac))
		}
	}
	return defaultMac
}

func saveMac(mac string) {
	p := configPath()
	_ = os.MkdirAll(filepath.Dir(p), 0o755)
	b, _ := json.MarshalIndent(map[string]string{"mac": strings.ToUpper(mac)}, "", "  ")
	_ = os.WriteFile(p, b, 0o644)
}

func detectDefaultMac() string {
	for _, d := range discoverPairedDevices() {
		ln := strings.ToLower(d.Name)
		if strings.Contains(ln, "spacebuds") || strings.Contains(ln, "oraimo") {
			return strings.ToUpper(d.Mac)
		}
	}
	return loadSavedMac()
}

func (c *SpaceBudsClient) State() DeviceState {
	c.mu.RLock()
	defer c.mu.RUnlock()
	return cloneState(c.state)
}

func (c *SpaceBudsClient) emitState() {
	if c.onChange != nil {
		c.onChange(c.State())
	}
}

func (c *SpaceBudsClient) Connect(macOverride string) (DeviceState, error) {
	if strings.TrimSpace(macOverride) != "" {
		m := strings.ToUpper(strings.TrimSpace(macOverride))
		c.mu.Lock()
		c.state.Mac = m
		c.mu.Unlock()
		saveMac(m)
	}
	c.Disconnect()

	targetMac := c.State().Mac
	conn, err := dialBluetoothRFCOMM(targetMac, 1)
	if err != nil {
		return c.State(), err
	}

	stopCh := make(chan struct{})
	c.mu.Lock()
	c.conn = conn
	c.seq = 0
	c.state.Connected = true
	c.stopCh = stopCh
	c.mu.Unlock()

	go c.readerLoop(conn, stopCh)
	time.Sleep(250 * time.Millisecond)
	_, _ = c.RefreshAll()
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) Disconnect() DeviceState {
	c.chime.Stop()
	c.mu.Lock()
	conn := c.conn
	stopCh := c.stopCh
	c.conn = nil
	c.stopCh = nil
	c.state.Connected = false
	c.state.FindActive = false
	c.state.FindSide = nil
	c.mu.Unlock()

	if stopCh != nil {
		close(stopCh)
	}
	if conn != nil {
		_ = conn.Close()
	}
	c.emitState()
	return c.State()
}

func (c *SpaceBudsClient) readerLoop(conn *btConn, stopCh chan struct{}) {
	parser := newFrameStreamParser()
	buf := make([]byte, 1024)
	for {
		select {
		case <-stopCh:
			return
		default:
		}
		n, timedOut, err := conn.Read(buf)
		if timedOut {
			continue
		}
		if err != nil || n <= 0 {
			break
		}
		for _, f := range parser.feed(buf[:n]) {
			c.handleFrame(f)
		}
	}
	c.mu.Lock()
	wasConn := c.conn == conn && c.state.Connected
	if c.conn == conn {
		_ = conn.Close()
		c.conn = nil
		c.state.Connected = false
	}
	c.mu.Unlock()
	if wasConn {
		c.emitState()
	}
}

func (c *SpaceBudsClient) handleFrame(f Frame) {
	if f.FrameType == frameTypeNotify || f.Cmd == cmdNotify {
		tlvs := parseTLVs(f.Payload)
		if len(tlvs) > 0 {
			c.mu.Lock()
			applyTLVsToState(&c.state, tlvs)
			c.mu.Unlock()
			c.emitState()
		}
		return
	}
	if f.FrameType == frameTypeResponse {
		if f.Cmd == cmdDeviceInfo && len(f.Payload) > 0 {
			tlvs := parseTLVs(f.Payload)
			if len(tlvs) > 0 {
				c.mu.Lock()
				applyTLVsToState(&c.state, tlvs)
				c.mu.Unlock()
			}
		}
		c.mu.RLock()
		ch := c.pending[f.Cmd]
		c.mu.RUnlock()
		if ch != nil {
			select {
			case ch <- f:
			default:
			}
		}
	}
}

func (c *SpaceBudsClient) sendCommand(cmd byte, payload []byte, timeout time.Duration) (Frame, error) {
	c.cmdMu.Lock()
	defer c.cmdMu.Unlock()

	c.mu.Lock()
	conn := c.conn
	if conn == nil || !c.state.Connected {
		c.mu.Unlock()
		return Frame{}, errors.New("Not connected to SpaceBuds Z.")
	}
	seq := c.seq
	c.seq = (c.seq + 1) & 0x0F
	ch := make(chan Frame, 2)
	c.pending[cmd] = ch
	c.mu.Unlock()

	defer func() {
		c.mu.Lock()
		delete(c.pending, cmd)
		c.mu.Unlock()
	}()

	raw := encodeFrame(seq, cmd, payload, frameTypeRequest)
	if _, err := conn.Write(raw); err != nil {
		c.Disconnect()
		return Frame{}, fmt.Errorf("Bluetooth connection lost: %w", err)
	}
	select {
	case resp := <-ch:
		return resp, nil
	case <-time.After(timeout):
		return Frame{}, fmt.Errorf("No reply to 0x%02X. Close phone 'oraimo sound' if open.", cmd)
	}
}

func (c *SpaceBudsClient) RefreshAll() (DeviceState, error) {
	if _, err := c.sendCommand(cmdDeviceInfo, buildDeviceInfoQuery(infoMaxPacketSize), 2*time.Second); err != nil {
		return c.State(), err
	}
	batches := [][]byte{
		{infoPower, infoFirmware, infoBtName, infoWorkMode, infoAncMode, infoCapabilities},
		{infoEq},
		{infoKey},
		{infoTwsConnected, infoMainSide, infoMultipointStatus, infoMultipointInfo},
	}
	for _, b := range batches {
		_, _ = c.sendCommand(cmdDeviceInfo, buildDeviceInfoQuery(b...), 1500*time.Millisecond)
	}
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) SetAnc(mode string) (DeviceState, error) {
	var code byte
	var name string
	switch strings.ToLower(strings.TrimSpace(mode)) {
	case "anc", "on":
		code, name = 1, "anc"
	case "transparency":
		code, name = 2, "transparency"
	default:
		code, name = 0, "off"
	}
	resp, err := c.sendCommand(cmdAncMode, []byte{code}, 2*time.Second)
	if err != nil {
		return c.State(), err
	}
	if len(resp.Payload) > 0 && resp.Payload[0] != 0 {
		return c.State(), fmt.Errorf("Earbuds rejected ANC mode (0x%02X)", resp.Payload[0])
	}
	c.mu.Lock()
	c.state.AncMode = name
	c.state.AncModeCode = int(code)
	c.mu.Unlock()
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) SetEarbudVolume(percent int) (DeviceState, error) {
	if percent < 0 {
		percent = 0
	}
	if percent > 100 {
		percent = 100
	}
	resp, err := c.sendCommand(cmdMusicControl, buildVolumePayload(percent), 2*time.Second)
	if err != nil {
		return c.State(), err
	}
	tlvs := parseTLVs(resp.Payload)
	if len(tlvs) > 0 && len(tlvs[0].Value) > 0 && tlvs[0].Value[0] != 0 {
		return c.State(), fmt.Errorf("Earbuds rejected volume update (0x%02X)", tlvs[0].Value[0])
	}
	c.mu.Lock()
	v := percent
	c.state.EarbudVolume = &v
	c.mu.Unlock()
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) SetGameMode(enabled bool) (DeviceState, error) {
	b := byte(0)
	if enabled {
		b = 1
	}
	resp, err := c.sendCommand(cmdWorkMode, []byte{b}, 2*time.Second)
	if err != nil {
		return c.State(), err
	}
	if len(resp.Payload) > 0 && resp.Payload[0] != 0 {
		return c.State(), errors.New("Earbuds rejected Game Mode")
	}
	c.mu.Lock()
	c.state.GameMode = enabled
	c.mu.Unlock()
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) SetMultipoint(enabled bool) (DeviceState, error) {
	b := byte(0)
	if enabled {
		b = 1
	}
	_, err := c.sendCommand(cmdMultipoint, encodeTLV(mpStatus, []byte{b}), 2*time.Second)
	if err != nil {
		return c.State(), err
	}
	c.mu.Lock()
	c.state.MultipointEnabled = enabled
	c.mu.Unlock()
	_, _ = c.sendCommand(cmdDeviceInfo, buildDeviceInfoQuery(infoMultipointStatus, infoMultipointInfo), 1500*time.Millisecond)
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) MultipointAction(action, mac string) (DeviceState, error) {
	var tlv byte
	switch strings.ToLower(strings.TrimSpace(action)) {
	case "connect":
		tlv = mpConnect
	case "disconnect":
		tlv = mpDisconnect
	case "unpair":
		tlv = mpUnpair
	default:
		return c.State(), fmt.Errorf("Unknown multipoint action: %s", action)
	}
	raw, err := macStrToBytes(mac)
	if err != nil {
		return c.State(), err
	}
	obf, _ := xorMacBytes(raw)
	if _, err := c.sendCommand(cmdMultipoint, encodeTLV(tlv, obf), 2*time.Second); err != nil {
		return c.State(), err
	}
	time.Sleep(400 * time.Millisecond)
	_, _ = c.sendCommand(cmdDeviceInfo, buildDeviceInfoQuery(infoMultipointInfo), 1500*time.Millisecond)
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) SetEq(preset string, customGains []int) (DeviceState, error) {
	mode := 6
	var gains []int
	key := strings.ToLower(strings.TrimSpace(preset))
	if p, ok := eqPresets[key]; ok && key != "custom" {
		mode = p.Mode
		gains = append([]int(nil), p.Gains[:]...)
	} else {
		if len(customGains) != 10 {
			return c.State(), errors.New("Custom EQ requires 10 band values")
		}
		gains = append([]int(nil), customGains...)
	}
	pl, err := buildEqPayload(mode, gains)
	if err != nil {
		return c.State(), err
	}
	resp, err := c.sendCommand(cmdEq, pl, 2*time.Second)
	if err != nil {
		return c.State(), err
	}
	if len(resp.Payload) > 0 && resp.Payload[0] != 0 {
		return c.State(), errors.New("Earbuds rejected EQ update")
	}
	c.mu.Lock()
	c.state.Eq.Mode = mode
	c.state.Eq.Preset = eqModeToName[mode]
	c.state.Eq.Gains = gains
	c.mu.Unlock()
	_, _ = c.sendCommand(cmdDeviceInfo, buildDeviceInfoQuery(infoEq), 1200*time.Millisecond)
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) SetKeyMapping(gesture string, funcID int) (DeviceState, error) {
	k := strings.ToLower(strings.TrimSpace(gesture))
	kt, ok := keyTypeByName[k]
	if !ok {
		return c.State(), fmt.Errorf("Unknown gesture: %s", gesture)
	}
	if _, err := c.sendCommand(cmdKey, encodeTLV(kt, []byte{byte(funcID)}), 2*time.Second); err != nil {
		return c.State(), err
	}
	c.mu.Lock()
	c.state.Keys[k] = funcID
	c.mu.Unlock()
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) SetFindDevice(side string) (DeviceState, error) {
	s := strings.ToLower(strings.TrimSpace(side))
	if s == "" || s == "off" || s == "false" || s == "stop" {
		c.chime.Stop()
		if c.savedVol != nil && c.State().Connected {
			_, _ = c.SetEarbudVolume(*c.savedVol)
			c.savedVol = nil
		}
		c.mu.Lock()
		c.state.FindActive = false
		c.state.FindSide = nil
		c.mu.Unlock()
	} else {
		if s != "left" && s != "right" && s != "both" {
			s = "both"
		}
		st := c.State()
		if st.Connected {
			c.savedVol = st.EarbudVolume
			_, _ = c.SetEarbudVolume(100)
		}
		if err := c.chime.Start(s); err != nil {
			return c.State(), err
		}
		c.mu.Lock()
		c.state.FindActive = true
		ss := s
		c.state.FindSide = &ss
		c.mu.Unlock()
	}
	c.emitState()
	return c.State(), nil
}

func (c *SpaceBudsClient) Rename(name string) (DeviceState, error) {
	trimmed := strings.TrimSpace(name)
	raw := []byte(trimmed)
	if len(raw) == 0 || len(raw) > 31 {
		return c.State(), errors.New("Bluetooth name must be 1..31 UTF-8 bytes")
	}
	resp, err := c.sendCommand(cmdBtName, raw, 2*time.Second)
	if err != nil {
		return c.State(), err
	}
	if len(resp.Payload) > 0 && resp.Payload[0] != 0 {
		return c.State(), errors.New("Earbuds rejected rename")
	}
	c.mu.Lock()
	c.state.Name = trimmed
	c.mu.Unlock()
	c.emitState()
	return c.State(), nil
}
