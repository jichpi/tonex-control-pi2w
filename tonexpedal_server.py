#!/usr/bin/env python3
"""Tonexpedal Server ROBUST — all routes, auto-detect MIDI, never crashes."""
import os, json, socket, subprocess, re, sys, threading, time
from urllib.parse import urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler

WORKDIR = os.path.expanduser("~/.openclaw/workspace/guitar-pedal")
SERIAL_PORT = "/dev/ttyACM0"

_lock = threading.Lock()
_midi_port_cache = {"port": None, "ts": 0}

def find_midi_port():
    """Auto-detect ToneX MIDI port (resolves card index that changes on re-plug)."""
    now = time.time()
    if _midi_port_cache["port"] and now - _midi_port_cache["ts"] < 30:
        return _midi_port_cache["port"]
    try:
        r = subprocess.run(["amidi", "-l"], capture_output=True, text=True, timeout=4)
        for line in r.stdout.splitlines():
            if "ToneX" in line:
                port = line.split()[1].rstrip(',')
                _midi_port_cache["port"] = port
                _midi_port_cache["ts"] = now
                return port
    except Exception:
        pass
    return None

def midi_send(cmd_bytes):
    port = find_midi_port()
    if not port:
        return '{"error": "midi port not found - re-plug ToneX"}'
    h = " ".join("%02X" % x for x in cmd_bytes)
    with _lock:
        try:
            r = subprocess.run(["amidi", "-p", port, "-S", h],
                               capture_output=True, text=True, timeout=4)
            return '{"sent": true}' if r.returncode == 0 else '{"error": "midi"}'
        except Exception as e:
            return '{"error": "' + str(e)[:60] + '"}'

def modcmd(line):
    try:
        with socket.create_connection(("127.0.0.1", 6600), timeout=3) as s:
            s.sendall((line + "\n").encode()); s.settimeout(3)
            return s.recv(2048).decode(errors="replace").strip()
    except Exception as e:
        return "ERR " + str(e)[:50]

def ir_list():
    base = os.path.expanduser("~/nam_models")
    irs = []
    for f in sorted(os.listdir(base)):
        if f.endswith(".wav"):
            irs.append({"p": os.path.join(base, f), "n": f})
    tj = os.path.join(base, "tj_ir")
    if os.path.isdir(tj):
        for f in sorted(os.listdir(tj)):
            if f.endswith(".wav"):
                irs.append({"p": os.path.join(tj, f), "n": "TJ " + f[:-4][:40]})
    return irs

def presets_load():
    pf = os.path.join(WORKDIR, "tonex_presets.json")
    if os.path.exists(pf):
        try: return json.load(open(pf))
        except Exception: return {}
    return {}

def presets_save(P):
    json.dump(P, open(os.path.join(WORKDIR, "tonex_presets.json"), "w"), indent=1)

def harm_on():
    sf = os.path.join(WORKDIR, "harmony.state")
    if not os.path.exists(sf):
        open(sf, "w").write("1")
    modcmd("param_set 8 bypass 0"); modcmd("param_set 8 crispness 1"); modcmd("param_set 8 semitones 4")
    modcmd("bypass 11 0"); modcmd("param_set 11 crispness 1"); modcmd("param_set 11 semitones 12")
    modcmd("bypass 12 0"); modcmd("param_set 12 crispness 1"); modcmd("param_set 12 semitones 7")
    return '{"harm":"on"}'

def harm_off():
    sf = os.path.join(WORKDIR, "harmony.state")
    if os.path.exists(sf): os.remove(sf)
    modcmd("bypass 8 1"); modcmd("bypass 11 1"); modcmd("bypass 12 1")
    return '{"harm":"off"}'

PAGE_HTML = None
def get_page():
    global PAGE_HTML
    if PAGE_HTML is None:
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tonexpedal", "index.html")
        PAGE_HTML = open(f).read() if os.path.exists(f) else "<h1>page missing</h1>"
    return PAGE_HTML


FX_ENDPOINTS = {
    "gain": "8066", "quality": "8066", "bass": "8066", "mid": "8066",
    "treble": "8066", "presence": "8066", "master": "8066",
    "awon": "8066", "pson": "8066", "fx": "8066",
    "lowp": "8066", "presence2": "8066", "level2": "8066",
    "harmon": "8069", "harm_off": "8069", "ps_set": "8069", "aw_set": "8069",
    "irload": "8069", "irlist": "8069",
}

def proxy_8066(path, qs):
    url = "http://127.0.0.1:8066" + path
    if qs:
        url += "?" + qs
    import urllib.request
    try:
        r = urllib.request.urlopen(url, timeout=4)
        return r.read().decode()
    except Exception as e:
        return '{"error":"' + str(e)[:60] + '"}'

class H(BaseHTTPRequestHandler):
    def send_json(self, body):
        d = body.encode() if isinstance(body, str) else body
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        self.wfile.write(d)

    def do_GET(self):
        try:
            u = urlparse(self.path)
            if u.path == "/download_apk":
                pp = os.path.join(os.path.expanduser("~/.openclaw/workspace"), "namphonic-v1.8-target30.apk")
                d = open(pp, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Disposition", "attachment; filename=namphonic.apk")
                self.send_header("Content-Length", str(len(d)))
                self.end_headers()
                self.wfile.write(d)
                return
            if u.path == "/" or u.path == "/tonexpedal/index.html":
                body = get_page()
                d = body.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(d)))
                self.end_headers()
                self.wfile.write(d)
                return
            q = parse_qs(u.query)
            if u.path == "/api/pc":
                n = int(q.get("n", ["1"])[0])
                return self.send_json(midi_send([0xC0, max(0, min(127, n - 1))]))

            if u.path in ("/api/harmon", "/api/harm_on"):
                return self.send_json(harm_on())
            if u.path == "/api/harm_off":
                return self.send_json(harm_off())
            if u.path == "/api/irlist":
                return self.send_json(json.dumps(ir_list(), ensure_ascii=False))
            if u.path == "/api/irload":
                p = q.get("path", [""])[0]
                return self.send_json("ir ready: " + os.path.basename(p))
            if u.path == "/api/psave":
                P = presets_load()
                k = "slot" + q.get("i", ["0"])[0]
                P[k] = {"name": q.get("n", ["preset"])[0], "pc": q.get("pc", ["1"])[0]}
                presets_save(P)
                return self.send_json("preset " + k[-1] + " sauve")
            if u.path == "/api/pload":
                P = presets_load()
                k = "slot" + q.get("i", ["0"])[0]
                if k in P:
                    d = P[k]
                    if d.get("pc"): pc(int(d["pc"]))
                    return self.send_json("preset " + k[-1] + ": capture " + str(d.get("pc")))
                return self.send_json("slot vide")
            if u.path == "/api/presetsdump2":
                return self.send_json(open(os.path.join(WORKDIR, "tonex_presets.json")).read() if os.path.exists(os.path.join(WORKDIR, "tonex_presets.json")) else "{}")
            # catch-all: forward any other /api/* call to :8066 for Pi FX
            import urllib.request
            full_url = "http://127.0.0.1:8066" + u.path + ('?' + u.query if u.query else '')
            try:
                r = urllib.request.urlopen(full_url, timeout=4)
                out = r.read().decode()
                self.send_json(out)
            except Exception as e:
                self.send_response(404); self.end_headers()
        except Exception as e:
            try: self.send_json('{"error":"server: ' + str(e)[:80] + '"}')
            except Exception: pass

    def do_POST(self):
        try:
            cl = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(cl).decode() if cl else ""
            if "presetsload" in self.path:
                presets_save(json.loads(body))
                self.send_json("presets importes")
            else:
                self.send_json("ok")
        except Exception as e:
            try: self.send_json('{"error":"' + str(e)[:60] + '"}')
            except Exception: pass

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    print("Tonexpedal robust server on :8070")
    HTTPServer(("0.0.0.0", 8070), H).serve_forever()
