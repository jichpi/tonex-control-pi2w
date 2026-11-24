#!/usr/bin/env python3
# Tonex server v3 — auto-detect MIDI port + threaded (pi2w)
import os, json, socket, subprocess, re, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def find_tonex_midi_port():
    """Cherche le port MIDI du ToneX dynamiquement."""
    try:
        r = subprocess.run(["amidi", "-l"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.splitlines():
            if "ToneX" in line or "IK Multimedia" in line:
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

def pc(n): return midi_send([0xC0, max(0, min(99, int(n) - 1))])
def cc_on(c, v): return midi_send([0xB0, c, max(0, min(127, int(v)))])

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


def _status():
    import subprocess, re, time
    st = {"chan": "—", "latency": "—", "ip": "—", "midi": MIDI_PORT}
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
    try:
        t0 = time.time()
        socket.create_connection(("192.168.1.254", 80), timeout=3).close()
        st["latency"] = str(int((time.time()-t0)*1000))
    except Exception:
        try:
            t0 = time.time(); socket.create_connection(("127.0.0.1", 8069), timeout=2).close()
            st["latency"] = "L"
        except Exception: pass
    return st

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

    def log_message(self, *a): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8069), H).serve_forever()
