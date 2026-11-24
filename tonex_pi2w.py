#!/usr/bin/env python3
import os, json, socket, subprocess, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MIDI_PORT = "hw:2,0,0"  # valeur par défaut (surchargée par midi_port())
import time as _t
_MIDI = {"port": None, "ts": 0}
def midi_port():
    """Auto-détection du port MIDI de la pédale (le numéro change au rebranchement)."""
    now = _t.time()
    if _MIDI["port"] and (now - _MIDI["ts"]) < 60:
        return _MIDI["port"]
    try:
        out = subprocess.run(["amidi", "-l"], capture_output=True, text=True, timeout=3).stdout
        for line in out.splitlines():
            low = line.lower()
            if "tonex" in low or "ton" in low:
                m = re.search(r"hw:\d+,\d+,\d+", line)
                if m:
                    _MIDI.update(port=m.group(0), ts=now)
                    return m.group(0)
    except Exception:
        pass
    _MIDI["ts"] = now
    return _MIDI["port"] or "hw:2,0,0"


def midi_send(b):
    try:
        h = " ".join("%02X" % x for x in b)
        r = subprocess.run(["amidi", "-p", midi_port(), "-S", h], capture_output=True, text=True, timeout=3)
        return (r.stdout + r.stderr).strip() or "ok"
    except Exception as e: return f"ERR {e}"

def pc(n): return midi_send([0xC0, max(0, min(99, int(n) - 1))])
def cc_on(c, v): return midi_send([0xB0, c, max(0, min(127, int(v)))])

def modcmd(line):
    try:
        with socket.create_connection(("127.0.0.1", 6600), timeout=3) as s:
            s.sendall((line + "\n").encode()); s.settimeout(3)
            return s.recv(2048).decode(errors="replace").strip()
    except Exception as e: return f"ERR {e}"

def ir_list():
    base = os.path.expanduser("~/nam_models")
    irs = []
    for f in sorted(os.listdir(base)):
        if f.endswith(".wav"): irs.append({"p": os.path.join(base, f), "n": f[:50]})
    tj = os.path.join(base, "tj_ir")
    if os.path.isdir(tj):
        for f in sorted(os.listdir(tj)):
            if f.endswith(".wav"): irs.append({"p": os.path.join(tj, f), "n": "TJ " + f[:-4][:40]})
    return irs

def ir_load(pp):
    if not pp: return "no path"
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
        modcmd(f"param_set 7 port_fhash_0 {p0}")
        modcmd(f"param_set 7 port_fhash_1 {p1}")
        modcmd(f"param_set 7 port_fhash_2 {p2}")
    except Exception as e:
        return f"ERR {e}"
    return "ir set"

def harmonic_on():
    import time
    sf = os.path.join(os.path.expanduser("~/.openclaw/workspace/guitar-pedal"), "harmony.state")
    if not os.path.exists(sf):
        open(sf, "w").write("1")
        modcmd("param_set 8 bypass 0"); modcmd("param_set 8 crispness 1"); modcmd("param_set 8 semitones 4")
        modcmd("bypass 11 0"); modcmd("param_set 11 crispness 1"); modcmd("param_set 11 semitones 12")
        modcmd("bypass 12 0"); modcmd("param_set 12 crispness 1"); modcmd("param_set 12 semitones 7")
    return "HARM ON"

def harmonic_off():
    sf = os.path.join(os.path.expanduser("~/.openclaw/workspace/guitar-pedal"), "harmony.state")
    if os.path.exists(sf):
        os.remove(sf)
    modcmd("bypass 8 1"); modcmd("bypass 11 1"); modcmd("bypass 12 1")
    return "HARM OFF"

PAGE_PATH = os.path.expanduser("~/.openclaw/workspace/guitar-pedal/tonex_page_pi2w.html")
NAMES_CACHE = os.path.expanduser("~/.openclaw/workspace/guitar-pedal/tonex_names.json")

def ped_names(refresh=False):
    """Lecture des 150 noms de presets de la pédale (serial CDC), avec cache disque."""
    try:
        import serial  # pyserial
    except Exception:
        serial = None
    names = {}
    if os.path.exists(NAMES_CACHE):
        try:
            names = json.load(open(NAMES_CACHE))
        except Exception:
            names = {}
    if refresh or serial is None:
        if serial is None:
            return {"ok": any(str(k).strip() for k in names), "names": {str(i): n for i, n in names.items()}, "src": "cache"}
        try:
            import tonex_serial
            ser = tonex_serial.open_port()
            got = tonex_serial.read_names(ser)
            if got and len(got) >= 10:
                names = {str(k): v for k, v in got.items()}
                json.dump(names, open(NAMES_CACHE, "w"), ensure_ascii=False)
            try: ser.close()
            except Exception: pass
        except Exception:
            pass
    return {"ok": bool(names), "names": {str(i): n for i, n in names.items()}, "src": "ped" if refresh else ("cache" if names else "none")}

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

class H(BaseHTTPRequestHandler):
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
            if u.path == "/api/irlist":
                return self.send(200, json.dumps(ir_list(), ensure_ascii=False))
            if u.path == "/api/irload":
                return self.send(200, ir_load(q.get("path", [""])[0]))
            if u.path == "/api/harmon":
                return self.send(200, harmonic_on())
            if u.path == "/api/harmoff":
                return self.send(200, harmonic_off())
            if u.path == "/api/cabpi":
                # 0 = activer le cab Pi (IR), 1 = bypass (cab Tonex CAB IN)
                v = int(q.get("v", ["0"])[0])
                try:
                    modcmd(f"bypass 7 {1 if v else 0}")
                    return self.send(200, "cabpi "+("bypass" if v else "on"))
                except Exception as e:
                    return self.send(500, str(e)[:80])
            if u.path == "/api/ped_names":
                return self.send(200, json.dumps(ped_names(refresh=(q.get("refresh", ["0"])[0] == "1")), ensure_ascii=False))
            self.send(404, "nope", "text/plain")
        except Exception as e:
            self.send(500, str(e)[:80], "text/plain")

    def log_message(self, *a): pass

if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8073), H).serve_forever()
