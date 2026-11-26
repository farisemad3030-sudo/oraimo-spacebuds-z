package main

import (
	"encoding/binary"
	"math"
	"strings"
)

func generateChimeWav(side string) []byte {
	const sampleRate = 48000
	const durationSec = 1.6
	totalFrames := int(sampleRate * durationSec)
	s := strings.ToLower(strings.TrimSpace(side))
	lGain, rGain := 1.0, 1.0
	if s == "left" {
		rGain = 0.0
	} else if s == "right" {
		lGain = 0.0
	}

	type pulse struct{ start, dur, f1, f2 float64 }
	pulses := []pulse{
		{0.00, 0.16, 2650, 3300},
		{0.22, 0.16, 3150, 3850},
		{0.44, 0.16, 2650, 3300},
		{0.66, 0.24, 3400, 4100},
	}

	dataSize := totalFrames * 4
	buf := make([]byte, 44+dataSize)
	copy(buf[0:4], "RIFF")
	binary.LittleEndian.PutUint32(buf[4:8], uint32(36+dataSize))
	copy(buf[8:12], "WAVE")
	copy(buf[12:16], "fmt ")
	binary.LittleEndian.PutUint32(buf[16:20], 16)
	binary.LittleEndian.PutUint16(buf[20:22], 1)
	binary.LittleEndian.PutUint16(buf[22:24], 2)
	binary.LittleEndian.PutUint32(buf[24:28], sampleRate)
	binary.LittleEndian.PutUint32(buf[28:32], sampleRate*4)
	binary.LittleEndian.PutUint16(buf[32:34], 4)
	binary.LittleEndian.PutUint16(buf[34:36], 16)
	copy(buf[36:40], "data")
	binary.LittleEndian.PutUint32(buf[40:44], uint32(dataSize))

	off := 44
	for i := 0; i < totalFrames; i++ {
		t := float64(i) / sampleRate
		val := 0.0
		for _, p := range pulses {
			if t >= p.start && t < p.start+p.dur {
				local := t - p.start
				env := 1.0
				if local < 0.012 {
					env = local / 0.012
				} else if local > p.dur-0.025 {
					env = math.Max(0, (p.dur-local)/0.025)
				}
				val = (0.65*math.Sin(2*math.Pi*p.f1*t) + 0.35*math.Sin(2*math.Pi*p.f2*t)) * env
				break
			}
		}
		l := int16(math.Max(-32767, math.Min(32767, val*29000*lGain)))
		r := int16(math.Max(-32767, math.Min(32767, val*29000*rGain)))
		binary.LittleEndian.PutUint16(buf[off:off+2], uint16(l))
		binary.LittleEndian.PutUint16(buf[off+2:off+4], uint16(r))
		off += 4
	}
	return buf
}
