//go:build !windows

package main

import "errors"

type btConn struct{}

func dialBluetoothRFCOMM(_ string, _ uint32) (*btConn, error) {
	return nil, errors.New("Windows Bluetooth transport is only built on Windows")
}

func (c *btConn) Write(_ []byte) (int, error)      { return 0, errors.New("unsupported") }
func (c *btConn) Read(_ []byte) (int, bool, error) { return 0, false, errors.New("unsupported") }
func (c *btConn) Close() error                     { return nil }
func discoverPairedDevices() []PairedDevice        { return nil }

type platformChime struct{}

func (p *platformChime) Start(_ string) error { return nil }
func (p *platformChime) Stop()                {}
