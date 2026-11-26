package main

import (
	"bytes"
	"encoding/hex"
	"testing"
)

func TestRealDeviceInfoAndMultipointParse(t *testing.T) {
	raw, _ := hex.DecodeString(
		"0127020029" +
			"0103285a00" +
			"020405020000" +
			"03126f7261696d6f20537061636542756473205a" +
			"0801000c0100fe020d00",
	)
	p := newFrameStreamParser()
	frames := p.feed(raw)
	if len(frames) != 1 {
		t.Fatalf("expected 1 frame, got %d", len(frames))
	}
	st := newDefaultState("")
	applyTLVsToState(&st, parseTLVs(frames[0].Payload))
	if st.Battery.Left.Percent == nil || *st.Battery.Left.Percent != 40 {
		t.Fatalf("expected left=40, got %+v", st.Battery.Left)
	}
	if st.Battery.Right.Percent == nil || *st.Battery.Right.Percent != 90 {
		t.Fatalf("expected right=90, got %+v", st.Battery.Right)
	}
	if st.Firmware != "v0.2.5" {
		t.Fatalf("expected v0.2.5, got %s", st.Firmware)
	}
	if st.Name != "oraimo SpaceBuds Z" {
		t.Fatalf("unexpected name: %s", st.Name)
	}
}

func TestVolumePayload3ByteTLV(t *testing.T) {
	pkt := encodeFrame(0, cmdMusicControl, buildVolumePayload(100), frameTypeRequest)
	want, _ := hex.DecodeString("0021010003010164")
	if !bytes.Equal(pkt, want) {
		t.Fatalf("got %x, want %x", pkt, want)
	}
	if !bytes.Equal(buildVolumePayload(-10), []byte{0x01, 0x01, 0x00}) {
		t.Fatalf("negative clamp failed")
	}
	if !bytes.Equal(buildVolumePayload(200), []byte{0x01, 0x01, 0x64}) {
		t.Fatalf("upper clamp failed")
	}
}

func TestChimeWavGeneration(t *testing.T) {
	wav := generateChimeWav("left")
	if len(wav) < 44 || string(wav[0:4]) != "RIFF" || string(wav[8:12]) != "WAVE" {
		t.Fatalf("invalid WAV header")
	}
}
