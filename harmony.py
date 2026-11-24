#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HarmonyPedal — pédale d'harmonie multi-modes pour GuitarPedal NAM.
Modes: intelligent (gamme), fixed shift, chorus/doubling, unison, detune.
Web UI sur :8067 — contrôle effect_8 (rubberband mono) via mod-host 6600.
"""
import socket, subprocess, os, json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

MODHOST = ("127.0.0.1", 6600)
EFFECT = 8  # rubberband mono instance

# Règles harmonie par mode + intervalles (semitones) et gammes
MODES = {
    "off":      {"desc": "Bypass", "voices": []},
    "unison":   {"desc": "Doubler épaississant (0 st, ±5c)", "voices": [0, 0], "cents": [0, 7]},
    "octave_low": {"desc": "Octave basse", "voices": [-12]},
    "octave_high": {"desc": "Octave haute", "voices": [12]},
    "third":    {"desc": "Tierce majeure au-dessus", "voices": [4]},
    "third_min": {"desc": "Tierce mineure au-dessus", "voices": [3]},
    "fifth":    {"desc": "Quinte au-dessus", "voices": [7]},
    "power":    {"desc": "Power chord auto (0 +7 +12)", "voices": [0, 7, 12]},
    "fourth":   {"desc": "Quarte (harmonie grunge)", "voices": [5]},
    "sixth":    {"desc": "Sixte (jazz)", "voices": [9]},
    "parthird": {"desc": "Harmonie tierces parallèles (gamme)", "scale": [0, 2, 3, 5, 7, 8, 10], "intervals": [4], "root": -12},
    "parfourth": {"desc": "Harmonies quartes (gamme pentatonique)", "scale": [0, 3, 5, 7, 10], "intervals": [5], "root": 0},
    "chorus":   {"desc": "Chorus léger (±12 cents)", "voices": [0], "cents": [12]},
    "fifth_below": {"desc": "Quinte dessous", "voices": [-5]},
    "dumbledo": {"desc": "Dumble — 2 voix tierces (gamme maj) au-dessus", "scale": [0, 2, 4, 5, 7, 9, 11], "intervals": [3, 7], "root": 0},
    "harmonizer": {"desc": "Harmonizer diatonique 2-voix (gamme mineure) sur tierce et quinte", "scale": [0, 2, 3, 5, 7, 8, 10], "intervals": [3, 7], "root": 0},
}
# NOTE: un seul effet rubberband = 1 seule voix décalée (1 instance). Pour 2 voix, utiliser 2 instances (effet 8 + 9 via r3mono).
VOICES_MAX = 1

# gammes utiles pour le mode intelligent
SCALES = {
    "Am minpent": [0, 3, 5, 7, 10],
    "C majdiat": [0, 2, 4, 5, 7, 9, 11],
    "E blues": [0, 3, 5, 6, 7, 10],
    "A hMinor": [0, 2, 3, 5, 7, 8, 10],
}

def cmd(line, timeout=8):
    try:
        with socket.create_connection(MODHOST, timeout=timeout) as s:
            s.sendall((line + "\n").encode())
            s.settimeout(timeout)
            data = b""
            while True:
                try:
                    ch = s.recv(4096)
                except socket.timeout:
                    break
                if not ch: break
                data += ch
                if b"resp " in data: break
            return data.decode(errors="replace").strip()
    except Exception as e:
        return f"ERR {e}"

def set_voices(mode, base_note=0, scale_k="Am minpent"):
    """Applique le mode: règle rubberband instance 8 sur la 1ère voix.
    Pour multi-voix, on peut instancier d'autres instances (not implémenté ici)."""
    m = MODES.get(mode, MODES["off"])
    voices = m.get("voices", None)
    if not voices:
        # intelligent: shift = intervalle dans la gamme? simplifié 1 voix = intervalle fixe
        voices = m.get("intervals", [])
    if not voices:
        # off: neutralize
        cmd(f"param_set {EFFECT} semitones 0")
        cmd(f"param_set {EFFECT} cents 0")
        cmd(f"bypass {EFFECT} 1")
        return "harmony off"
    s = voices[0]
    cmd(f"param_set {EFFECT} semitones {s}")
    c = m.get("cents", [0])
    cmd(f"param_set {EFFECT} cents {c[0] if c else 0}")
    cmd(f"bypass {EFFECT} 0")
    cmd(f"connect system:capture_2 effect_{EFFECT}:input")
    cmd(f"connect effect_{EFFECT}:output system:playback_1")
    cmd(f"connect effect_{EFFECT}:output system:playback_2")
    return f"harmony {mode} ({s} st, cents {c[0] if c else 0})"

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HarmonyPedal</title><style>
:root{--bg:#123;--pedal:#1c3a3a;--acc:#e64b34;--txt:#e8eaf0}
body{background:linear-gradient(160deg,#0c131b,#12303a);color:var(--txt);font-family:sans-serif;padding:16px;text-align:center}
.box{max-width:420px;margin:10px auto;background:linear-gradient(150deg,#1e3d3f,#142a2c);border-radius:22px;padding:22px;box-shadow:0 18px 44px rgba(0,0,0,.6);border:4px solid #265052}
h1{font-size:1.25rem;color:#ffd180;letter-spacing:2px}
.mode{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:16px 0}
button{background:#294e50;border:1px solid #376265;color:var(--txt);padding:12px;border-radius:12px;cursor:pointer;font-size:.85rem}
button.sel{background:var(--acc);border-color:#ff7f6a;font-weight:700}
.small{font-size:.68rem;opacity:.75;display:block;margin-top:3px}
select,input{width:100%;padding:10px;border-radius:10px;border:1px solid #376265;background:#152c2e;color:var(--txt);font-size:.9rem;margin-top:6px}
#status{margin-top:12px;font-family:monospace;font-size:.78rem;color:#9fd6c5;white-space:pre-wrap;text-align:left;background:#0b1c1e;border-radius:10px;padding:10px;min-height:60px}
.foot{margin-top:14px;color:#7ba39e;font-size:.72rem}
</style></head><body>
<div class="box">
<h1>🎹 HARMONY PEDAL</h1>
<div class="mode" id="modes"></div>
<label>Mode actif</label><input id="info" readonly value="off">
<label style="display:block;margin-top:12px">Gamme (mode intelligent)</label>
<select id="scale"><option>Am minpent</option><option>C majdiat</option><option>E blues</option><option>A hMinor</option></select>
<div id="status">—</div>
<div class="foot">Rubberband instance 8 · effet NAM chain</div>
</div>
<script>
const MODES=__MODES__;
const box=document.getElementById('modes');
box.innerHTML=Object.keys(MODES).map(k=>`<button onclick="apply('${k}')" id="m_${k}">${k}<span class="small">${MODES[k].desc||''}</span></button>`).join('');
async function api(p){const r=await fetch(p);return r.text();}
async function apply(k){
  document.querySelectorAll('.mode button').forEach(b=>b.classList.remove('sel'));
  document.getElementById('m_'+k).classList.add('sel');
  document.getElementById('info').value=k;
  const r=await api('/api/apply?mode='+k+'&scale='+encodeURIComponent(document.getElementById('scale').value));
  document.getElementById('status').textContent=r;
}
document.getElementById('scale').addEventListener('change',()=>{
  const cur=document.querySelector('.mode button.sel');
  if(cur) apply(cur.id.slice(2));
});
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def send(self, code, body, ct="text/html; charset=utf-8"):
        d = body.encode(); self.send_response(code)
        self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(d)))
        self.end_headers(); self.wfile.write(d)

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        if u.path == "/":
            return self.send(200, PAGE.replace("__MODES__", json.dumps(MODES, ensure_ascii=False)))
        if u.path == "/api/apply":
            mode = q.get("mode", ["off"])[0]
            out = set_voices(mode)
            return self.send(200, out, "text/plain")
        self.send(404, "nope", "text/plain")

    def log_message(self, *a): pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8067), H).serve_forever()
