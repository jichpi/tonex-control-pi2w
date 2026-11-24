#!/usr/bin/env python3
"""ToneX CDC serial protocol driver (mirrors tonexpedal JS)."""
import os, time

PORT = "/dev/ttyACM0"
HELLO_CMD = [0xb9,0x03,0x00,0x82,0x04,0x00,0x80,0x10,0x01,0xb9,0x02,0x02,0x10]
NAME_MARKER = [0xB9,0x04,0xB9,0x02,0xBC,0x21]
PARAM_MARKER = [0xBA,0x03,0xBA,0x6D]

def crc_ccitt(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0x8408
            else:
                crc = crc >> 1
    return (~crc) & 0xFFFF

def stuff_byte(out, b):
    if b == 0x7E: out.extend([0x7D, 0x5E])
    elif b == 0x7D: out.extend([0x7D, 0x5D])
    else: out.append(b)

def build_frame(payload):
    out = [0x7E]
    for b in payload: stuff_byte(out, b)
    crc = crc_ccitt(payload)
    stuff_byte(out, crc & 0xFF)
    stuff_byte(out, (crc >> 8) & 0xFF)
    out.append(0x7E)
    return bytes(out)

def deframe(frame_bytes):
    if len(frame_bytes) < 4 or frame_bytes[0] != 0x7E or frame_bytes[-1] != 0x7E:
        return None
    unstuffed = []
    i = 1
    while i < len(frame_bytes) - 1:
        b = frame_bytes[i]
        if b == 0x7D:
            unstuffed.append(frame_bytes[i+1] ^ 0x20); i += 1
        elif b == 0x7E:
            break
        else:
            unstuffed.append(b)
        i += 1
    if len(unstuffed) < 2: return None
    payload = unstuffed[:-2]
    recv_crc = unstuffed[-2] | (unstuffed[-1] << 8)
    if recv_crc != crc_ccitt(payload): return None
    return bytes(payload)

def open_port(baud=115200):
    import serial as pyserial
    try:
        ser = pyserial.Serial(PORT, baud, timeout=0.3)
        ser.reset_input_buffer()
        return ser
    except Exception as e:
        print("open_port ERR:", e)
        return None

def write_and_read(ser, payload_cmd, timeout_ms=2500):
    ser.write(build_frame(payload_cmd))
    ser.flush()
    buf = bytearray()
    t_end = time.time() + (timeout_ms / 1000.0)
    while time.time() < t_end:
        b = ser.read(1)
        if not b:
            continue
        buf.extend(b)
        if buf[-1] == 0x7E:
            frame = deframe(bytes(buf))
            if frame is not None:
                return frame
    return None

def extract_after_marker(data, marker):
    for i in range(len(data) - len(marker)):
        if list(data[i:i+len(marker)]) == marker:
            return data[i+len(marker):]
    return None

def decode_preset_name(data):
    s = ""
    for b in data:
        if 32 <= b < 127:
            s += chr(b)
        elif b == 0:
            break
    return s

def read_names(ser, total=150, fast=True):
    names = {}
    ser.reset_input_buffer()
    write_and_read(ser, HELLO_CMD, 1500)
    time.sleep(0.15)
    for i in range(total):
        req = [0xb9,0x03,0x81,0x00,0x02,0x82,0x06,0x00,0x80,0x10,0x03,0xb9,0x04,0x10,0x01,0x80,i,0x00]
        try:
            resp = write_and_read(ser, req, 300 if fast else 800)
        except Exception:
            continue
        if not resp:
            continue
        after = extract_after_marker(resp, NAME_MARKER)
        if after is None or len(after) < 4:
            continue
        n = decode_preset_name(after[:32])
        if n:
            names[i] = n
    return names

def hello(ser):
    return write_and_read(ser, HELLO_CMD, 2000)
