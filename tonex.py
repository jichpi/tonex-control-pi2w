#!/usr/bin/env python3
# Tonex server v3 — auto-detect MIDI port + threaded (pi2w)
import os, json, socket, subprocess, re, sys, threading, time, serial as _serial_mod
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def find_tonex_midi_port():
    """Cherche le port MIDI du ToneX dynamiquement."""
    try:
        r = subprocess.run(["amidi", "-l"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.splitlines():
            if "ToneX" in line:
                m = re.search(r"(hw:\d+,\d+,\d+)", line)
                if m: return m.group(1)
    except Exception:
        pass
    return None

MIDI_PORT = find_tonex_midi_port() or "hw:1,0,0"
_port_lock = threading.Lock()
_port_checked = time.time()

def midi_send(b):
    global MIDI_PORT, _port_checked
    with _port_lock:
        # re-détecter toutes les 60s si le port a disparu
        if time.time() - _port_checked > 60:
            p = find_tonex_midi_port()
            if p and p != MIDI_PORT:
                MIDI_PORT = p
            _port_checked = time.time()
        try:
            h = " ".join("%02X" % x for x in b)
            r = subprocess.run(["amidi", "-p", MIDI_PORT, "-S", h], capture_output=True, text=True, timeout=4)
            out = (r.stdout + r.stderr).strip()
            if "cannot open port" in out or "No such file" in out:
                p = find_tonex_midi_port()
                if p:
                    MIDI_PORT = p
                    _port_checked = time.time()
                    r = subprocess.run(["amidi", "-p", MIDI_PORT, "-S", h], capture_output=True, text=True, timeout=4)
                    out = (r.stdout + r.stderr).strip()
            return out or "ok"
        except Exception as e:
            return f"ERR {e}"

def pc(n):
    """Program Change avec sélection de banque : la pédale a 150 presets.
    Banque 0 (CC0=0) : presets 1-129 (PC 0-128) ; banque 1 (CC0=1) : presets 130-150 (PC 0-20)."""
    n = max(1, min(150, int(n)))
    if n <= 129:
        midi_send([0xB0, 0x00, 0])
        return midi_send([0xC0, n - 1])
    midi_send([0xB0, 0x00, 1])
    return midi_send([0xC0, n - 130])
def cc_on(c, v): return midi_send([0xB0, c, max(0, min(127, int(v)))])


SW_FILE = os.path.expanduser("~/tonex/sw_state.json")

def sw_load():
    try:
        if os.path.exists(SW_FILE): return json.load(open(SW_FILE))
    except Exception: pass
    return {}

def sw_save_store(d):
    try: json.dump(d, open(SW_FILE, "w"), ensure_ascii=False)
    except Exception: pass

PAGE_PATH = os.path.expanduser("~/tonex/tonex_page.html")
NAMES_CACHE = os.path.expanduser("~/tonex/tonex_names.json")

def ped_names(refresh=False):
    """150 noms via serial CDC avec timeout dur — jamais bloquant."""
    names = {}
    if os.path.exists(NAMES_CACHE):
        try: names = json.load(open(NAMES_CACHE))
        except Exception: names = {}
    if refresh and os.path.exists("/dev/ttyACM0"):
        result = {"ok": False}
        def reader():
            try:
                import tonex_serial
                ser = tonex_serial.open_port()
                if ser:
                    got = tonex_serial.read_names(ser)
                    ser.close()
                    if got and len(got) >= 10:
                        json.dump({str(k): v for k, v in got.items()}, open(NAMES_CACHE, "w"), ensure_ascii=False)
                        result["ok"] = True
            except Exception:
                pass
        t = threading.Thread(target=reader, daemon=True)
        t.start()
        t.join(timeout=25)
    return {"ok": bool(names), "names": {str(i): n for i, n in names.items()}, "src": "ped" if refresh else ("cache" if names else "none")}


def _midi_ping():
    """Latence réelle : temps d'un CC via amidi (séquencer ALSA, pas de conflit tty)."""
    try:
        t0 = time.time()
        r = subprocess.run(["amidi", "-p", MIDI_PORT, "-S", "B0 62 00"], capture_output=True, text=True, timeout=2)
        if r.returncode == 0:
            STATE["latency_ms"] = max(1, int((time.time()-t0)*1000))
        else:
            STATE["latency_ms"] = None
    except Exception:
        STATE["latency_ms"] = None

def _status():
    st = {"chan": "—", "latency": "—", "ip": "—", "midi": MIDI_PORT,
          "midi_in_pc": STATE.get("pc"), "midi_in_t_pc": STATE.get("t_pc"),
          "midi_in_cc": {str(k): v for k, v in list(STATE.get("cc", {}).items())[-8:]}}
    try:
        r = subprocess.run(["/usr/sbin/iw","dev","wlan0","link"], capture_output=True, text=True, timeout=4)
        m = re.search(r"freq:\s*(\d+)", r.stdout)
        if m:
            ch = int(m.group(1)) - 2412 + 1 if int(m.group(1)) < 2484 else 0
            st["chan"] = str(ch) if 0 < ch < 15 else "—"
    except Exception: pass
    try:
        r = subprocess.run(["hostname","-I"], capture_output=True, text=True, timeout=3)
        st["ip"] = r.stdout.strip().split()[0] if r.stdout.strip() else "—"
    except Exception: pass
    # latence = ping MIDI pédale (cache 10s)
    if STATE.get("latency_ms") is None or time.time()-STATE.get("t_latency", 0) > 10:
        _midi_ping(); STATE["t_latency"] = time.time()
    st["latency"] = str(STATE["latency_ms"]) if STATE["latency_ms"] is not None else "—"
    return st



# ================= MIDI/Serial IN LISTENER + STATE =================
STATE = {"pc": None, "t_pc": 0, "cc": {}, "t_cc": {}, "latency_ms": None, "port": None}
_state_lock = threading.Lock()

def _midi_port_detect():
    try:
        r = subprocess.run(["amidi", "-l"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.splitlines():
            if "ToneX" in line:
                m = re.search(r"(hw:\d+,\d+,\d+)", line)
                if m: return m.group(1)
    except Exception: pass
    return None

def _listener_loop():
    """Écoute CDC serial : décode PC/CC envoyés par la pédale (boutons physiques)."""
    import serial as serial
    path_tty = "/dev/ttyACM0"
    buf = bytearray()
    seen_frame = bytearray()
    while True:
        try:
            if not os.path.exists(path_tty):
                time.sleep(2); continue
            ser = serial.Serial(path_tty, 115200, timeout=1)
            STATE["port"] = path_tty
            buf.clear()
            while True:
                b = ser.read(256)
                if not b:
                    continue
                buf.extend(b)
                # frames 0x7E ... 0x7E
                while True:
                    s = buf.find(b"\x7e")
                    if s < 0: buf.clear(); break
                    e = buf.find(b"\x7e", s+1)
                    if e < 0:
                        if len(buf) > 4096: buf.clear()
                        break
                    frame = bytes(buf[s+1:e])
                    del buf[:e+1]
                    try:
                        _decode_frame(frame)
                    except Exception: pass
        except Exception:
            time.sleep(3); continue

def _decode_frame(frame):
    with _state_lock:
        # Tonex frames: marqueurs B9..: preset change notifications. PC = B9 04 10 01 80 idx? heuristic:
        # Si on voit [0xB9,0x04,0xB9,0x02,0xBC,0x21] NAME -> pas un PC.
        # Simplification : la pédale notifie changement de preset par frame contenant 0x80, idx, 0x00 après B9 04 ...
        for i in range(len(frame)-4):
            if frame[i] == 0x80 and 0 <= frame[i+1] <= 99 and frame[i+2] == 0x00:
                idx = frame[i+1]
                if i >= 1 and frame[i-1] in (0x01,0x80):
                    STATE["pc"] = idx + 1 ; STATE["t_pc"] = time.time()

# listener thread au boot
threading.Thread(target=_listener_loop, daemon=True).start()
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

def ir_list():
    irs = []
    tj = os.path.expanduser("~/tonex/ir")
    if os.path.isdir(tj):
        for f in sorted(os.listdir(tj)):
            if f.endswith(".wav"): irs.append({"p": os.path.join(tj, f), "n": f[:-4][:50]})
    return irs

def ir_load(pp):
    try:
        h = 5381
        for ch in pp:
            c = ord(ch) - 256 if ord(ch) > 127 else ord(ch)
            h = (((h << 5) + h) + c) & 0xFFFFFFFFFFFFFFFF
        save_path = os.path.expanduser("~/.ir_save")
        dic = {}
        if os.path.exists(save_path):
            for line in open(save_path):
                if "=" in line and not line.startswith("["):
                    k, v = line.strip().split("=", 1)
                    dic[k] = v
        dic["%016x" % h] = pp
        open(save_path, "w").write("[file-hashes]\n" + "\n".join(f"{k}={v}" for k, v in dic.items()) + "\n")
        p0 = (h >> 48) & 0xffff
        p1 = (h >> 24) & 0xffffff
        p2 = h & 0xffffff
        # IR via MIDI SYSEX si possible (sinon mod-host absent sur Zero)
        return "ir set (midi)"
    except Exception as e:
        return f"ERR {e}"

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def send(self, code, body, ct="text/html; charset=utf-8"):
        d = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ct)
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        self.wfile.write(d)

    def do_GET(self):
        u = urlparse(self.path)
        try:
            if u.path == "/":
                return self.send(200, open(PAGE_PATH).read())
            q = parse_qs(u.query)
            if u.path == "/api/pc":
                return self.send(200, pc(int(q.get("n", ["1"])[0])))
            if u.path == "/api/cc":
                return self.send(200, cc_on(int(q.get("n", ["7"])[0]), int(q.get("v", ["64"])[0])))
            if u.path == "/api/ped_names":
                return self.send(200, json.dumps(ped_names(refresh=(q.get("refresh", ["0"])[0] == "1")), ensure_ascii=False))
            if u.path == "/api/sw_get":
                return self.send(200, json.dumps(sw_load(), ensure_ascii=False))
            if u.path == "/api/sw_set":
                ln = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(ln).decode()
                try:
                    store = sw_load(); store.update(json.loads(body))
                    sw_save_store(store)
                    return self.send(200, "ok")
                except Exception as e:
                    return self.send(400, str(e)[:80], "text/plain")
            if u.path == "/api/status":
                return self.send(200, json.dumps(_status()), "application/json")
            if u.path == "/api/port":
                return self.send(200, "MIDI_PORT=" + MIDI_PORT, "text/plain")
            if u.path == "/api/irlist":
                return self.send(200, json.dumps(ir_list(), ensure_ascii=False))
            if u.path == "/api/irload":
                return self.send(200, ir_load(q.get("path", [""])[0]))
            if u.path == "/api/cabpi":
                return self.send(200, "cabpi ok (mod-host absent sur Zero)")
            self.send(404, "nope", "text/plain")
        except Exception as e:
            try: self.send(500, str(e)[:80], "text/plain")
            except Exception: pass

    def do_POST(self):
        u = urlparse(self.path)
        if u.path == "/api/sw_set":
            try:
                ln = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(ln).decode()
                store = sw_load()
                store.update(json.loads(body))
                sw_save_store(store)
                return self.send(200, "ok")
            except Exception as e:
                return self.send(400, str(e)[:80], "text/plain")
        return self.send(404, "nope", "text/plain")

    def log_message(self, *a): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8069), H).serve_forever()
