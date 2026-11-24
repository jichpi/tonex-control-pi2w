#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NAMPHONIC - ampli vintage UI (mobile-first). Backend mod-host 6600."""
import socket, subprocess, os, json, html
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

MODELS_DIR = "/home/jich/nam_models"
IR_DIR = os.path.join(MODELS_DIR, "tj_ir")
WORKDIR = os.path.expanduser("~/.openclaw/workspace/guitar-pedal")

def cmd(line, timeout=8):
    try:
        with socket.create_connection(("127.0.0.1", 6600), timeout=timeout) as s:
            s.sendall((line + "\n").encode()); s.settimeout(timeout)
            data = b""
            while True:
                try: ch = s.recv(4096)
                except socket.timeout: break
                if not ch: break
                data += ch
                if b"resp " in data: break
            return data.decode(errors="replace").strip()
    except Exception as e: return f"ERR {e}"

def sh(c, timeout=14):
    try:
        r = subprocess.run(["bash","-c",c],capture_output=True,text=True,timeout=timeout)
        return (r.stdout+r.stderr).strip()
    except Exception as e: return f"ERR {e}"

def fhash(path):
    h = 5381
    for ch in path:
        c = ord(ch)-256 if ord(ch)>127 else ord(ch)
        h = (((h<<5)+h)+c) & 0xFFFFFFFFFFFFFFFF
    return h

def merge_ir_db(path):
    irp = os.path.expanduser("~/.ir_save")
    dic = {}
    if os.path.exists(irp):
        for l in open(irp):
            if "=" in l and not l.startswith("["):
                k,v = l.strip().split("=",1); dic[k]=v
    dic[f"{fhash(path):016x}"] = path
    open(irp,"w").write("[file-hashes]\n" + "\n".join(f"{k}={v}" for k,v in dic.items()) + "\n")

def is_running():
    j = "J" in sh("pgrep -x jackd >/dev/null && echo J")
    m = "M" in sh("pgrep -x mod-host >/dev/null && echo M")
    return j and m

PAGE = "/tmp/vin_page.html"

def amps_list():
    return [(os.path.join(MODELS_DIR,f), f.replace("AMP_","").replace(".nam","")) for f in sorted(os.listdir(MODELS_DIR)) if f.endswith(".nam")]

def irs_list():
    out = []
    for f in sorted(os.listdir(MODELS_DIR)):
        if f.endswith(".wav"): out.append((os.path.join(MODELS_DIR,f), "# "+f))
    if os.path.isdir(IR_DIR):
        for f in sorted(os.listdir(IR_DIR)):
            if f.endswith(".wav"): out.append((os.path.join(IR_DIR,f), f.split("__")[-1].replace(".wav","")))
    return out
class H(BaseHTTPRequestHandler):
    def send(self, code, body, ct="text/html; charset=utf-8"):
        d = body.encode(); self.send_response(code)
        self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(d)))
        self.end_headers(); self.wfile.write(d)

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        out = "ok"
        if u.path == "/":
            amps = [[a, html.escape(n)] for a, n in amps_list()]
            irs = [[a, html.escape(n)] for a, n in irs_list()]
            ao = "".join('<option value="%s">%s</option>' % (a, n) for a, n in amps)
            io = "".join('<option value="%s">%s</option>' % (a, n) for a, n in irs)
            pg = open(PAGE).read().replace("_AMPOPTS_", ao).replace("_IROPTS_", io)
            pg = pg.replace("_AMPSJS_", json.dumps(amps, ensure_ascii=False)).replace("_IRSJS_", json.dumps(irs, ensure_ascii=False))
            return self.send(200, pg)

        if u.path == "/api/loadrig":
            import time as _t
            amp = q.get("amp", [""])[0]
            ir = q.get("ir", [""])[0]
            if ir:
                merge_ir_db(ir)
            sh("pkill -9 mod-host; sleep 1", timeout=10)
            sh("(LV2_PATH=/usr/lib/lv2:/home/jich/.lv2 setsid %s/mod-host/mod-host -n -p 6600 > /tmp/modhost.log 2>&1 < /dev/null &) && sleep 4 && true" % WORKDIR, timeout=25)
            _t.sleep(3)  # let LV2 world scan finish
            out = ""
            if amp:
                out += cmd("add http://github.com/mikeoliphant/neural-amp-modeler-lv2 0")
                if ir:
                    h = fhash(ir); p0=(h>>48)&0xffff; p1=(h>>24)&0xffffff; p2=h&0xffffff
                    out += cmd("add https://nonol.dev/cabfilter 7")
                    out += cmd("param_set 6 port_fhash_0 %d" % p0) + cmd("param_set 6 port_fhash_1 %d" % p1) + cmd("param_set 6 port_fhash_2 %d" % p2)
                out += cmd('patch_set 0 http://github.com/mikeoliphant/neural-amp-modeler-lv2#model "%s"' % amp)
                out += cmd("param_set 0 quality_scale 0.25")
                out += cmd("param_set 0 input_level 0")
                out += cmd("param_set 0 output_level 0")
                out += cmd("param_set 7 lowp 10")
                out += cmd("param_set 7 pres 6")
                out += cmd("param_set 7 level 1.5")
                out += " | " + os.path.basename(amp) + (" + " + os.path.basename(ir)[:22] if ir else "")
            sh("jack_connect system:capture_2 effect_0:input; jack_connect effect_0:output effect_7:in; jack_connect effect_7:out system:playback_1; jack_connect effect_7:out system:playback_2", timeout=10)

        elif u.path == "/api/gain":
            out = cmd("param_set 0 input_level %s" % q.get("v", ["3"])[0])
        elif u.path == "/api/quality":
            out = cmd("param_set 0 quality_scale %s" % q.get("v", ["0.25"])[0])
        elif u.path == "/api/bass":
            out = cmd("param_set 7 lowp %s" % q.get("v", ["10"])[0])
        elif u.path == "/api/mid":
            out = cmd("param_set 7 pres %s" % q.get("v", ["6"])[0])
        elif u.path == "/api/treble":
            out = cmd("param_set 7 level %s" % q.get("v", ["1.5"])[0])
        elif u.path == "/api/presence":
            out = cmd("param_set 7 pres %s" % q.get("v", ["6"])[0])
        elif u.path == "/api/master":
            out = cmd("param_set 7 level %s" % q.get("v", ["1.5"])[0])
        elif u.path == "/api/power":
            if is_running():
                sh("rm -f " + WORKDIR + "/harmony.state; pkill -9 mod-host; pkill -x jackd; sleep 2", timeout=20)
                out = "power OFF"
            else:
                sh("cd " + WORKDIR + " && PERIOD=960 NPERIODS=2 setsid nohup ./start-nam.sh >/tmp/relance.log 2>&1 < /dev/null & sleep 6; true", timeout=30)
                import time as _t
                _t.sleep(3)
                out = "power ON (" + ("ok" if is_running() else "echec") + ")"
        elif u.path == "/api/restart":
            sh("cd " + WORKDIR + " && pkill -9 mod-host; sleep 2; PERIOD=256 NPERIODS=2 setsid nohup ./start-nam.sh >/tmp/relance.log 2>&1 < /dev/null & sleep 8; true", timeout=30)
            out = "relance"
        elif u.path == "/api/status2":
            x = sh("grep -cE 'Process error|XRun' " + WORKDIR + "/jack/jackd.log 2>/dev/null | tail -1 | awk '{print $1}' ").strip() or "0"
            conns = sh("jack_lsp -c 2>/dev/null")
            chain = ("effect_0:input" in conns) and ("effect_7:in" in conns or "effect_6" in conns) and ("effect_7:out" in conns or "system:playback_1" in conns)
            out = json.dumps({"xruns": x, "chain": chain, "running": is_running()})
        elif u.path == "/api/h1":
            v = q.get("v", ["0"])[0]
            out = cmd("param_set 8 semitones %s" % v) + cmd("bypass 8 %s" % ("1" if v == "0" else "0"))
            if v != "0":
                out += cmd("connect system:capture_2 effect_8:input") + cmd("connect effect_8:output system:playback_1") + cmd("connect effect_8:output system:playback_2")
        elif u.path == "/api/h2":
            v = q.get("v", ["0"])[0]
            out = cmd("param_set 11 semitones %s" % v) + cmd("bypass 11 %s" % ("1" if v == "0" else "0"))
            if v != "0":
                out += cmd("connect system:capture_2 effect_11:input") + cmd("connect effect_11:output system:playback_1") + cmd("connect effect_11:output system:playback_2")
        elif u.path == "/api/h3":
            v = q.get("v", ["0"])[0]
            out = cmd("param_set 12 semitones %s" % v) + cmd("bypass 12 %s" % ("1" if v == "0" else "0"))
            if v != "0":
                out += cmd("connect system:capture_2 effect_12:input") + cmd("connect effect_12:output system:playback_1") + cmd("connect effect_12:output system:playback_2")

        elif u.path == "/api/lowp":
            out = cmd("param_set 7 lowp %s" % q.get("v", ["10"])[0])
        elif u.path == "/api/presence2":
            out = cmd("param_set 7 pres %s" % q.get("v", ["6"])[0])
        elif u.path == "/api/level2":
            out = cmd("param_set 7 level %s" % q.get("v", ["1.5"])[0])
        elif u.path == "/api/fx":
            fx = q.get("fx", ["chorus"])[0]
            on = q.get("on", [None])[0]
            setk = q.get("set", [None])[0]
            v = q.get("v", [None])[0]
            inst = 13 if fx == "chorus" else 14
            r = ""
            if on is not None:
                if fx == "chorus":
                    r += cmd("bypass %d %s" % (inst, 0 if on == "1" else 1))
                else:  # flanger off = detune 0
                    if on == "1":
                        r += cmd("param_set %d detune 2.5" % inst)
                    else:
                        r += cmd("param_set %d detune 0" % inst)
            if setk and v is not None:
                r += cmd("param_set %d %s %s" % (inst, setk, v))
            out = r or "set"

        elif u.path == "/api/harmmix":
            p = q.get("p", ["dry"])[0]
            v = q.get("v", ["0"])[0]
            out = cmd("param_set 15 %s %s" % (p, v))
        elif u.path == "/api/presetsdump":
            pres_file = os.path.join(WORKDIR, "presets.json")
            try:
                out = open(pres_file).read()
            except Exception:
                out = "{}"

        elif u.path == "/api/aw":
            setk = q.get("set", [None])[0]
            v = q.get("v", [None])[0]
            out = cmd("param_set 16 %s %s" % (setk, v)) if setk else "ok"
        elif u.path == "/api/ps":
            setk = q.get("set", [None])[0]
            v = q.get("v", [None])[0]
            if setk == "shift":
                try:
                    ratio = 2.0 ** (float(v) / 12.0)
                    out = cmd("param_set 17 pitch %.4f" % ratio)
                except Exception:
                    out = "ERR ratio"
            elif setk == "mix":
                # amPitchshift has no dry/wet. Approximate via its own level? skip; use 0 for now
                out = "ok mix via harmmix"
            else:
                out = cmd("param_set 17 %s %s" % (setk, v)) if setk else "ok"

        elif u.path == "/api/awon":
            on = q.get("on", ["0"])[0]
            out = cmd("param_set 16 mix %s" % ("1.0" if on == "1" else "0.0"))
        elif u.path == "/api/pson":
            on = q.get("on", ["0"])[0]
            out = cmd("bypass 17 %s" % ("1" if on != "1" else "0"))
        elif u.path == "/api/vu":
            lvl = 0
            try:
                with open("/tmp/vupeaks.txt") as f:
                    lines = f.read().split()
                    if lines:
                        lvl = min(1.0, float(lines[-1]) * 1.2)
                open("/tmp/vupeaks.txt", "w").write("")
            except Exception:
                pass
            out = json.dumps({"l": lvl, "r": lvl})
        elif u.path == "/api/preset":
            i = q.get("i", ["0"])[0]
            pres_file = os.path.join(WORKDIR, "presets.json")
            P = {}
            if os.path.exists(pres_file):
                try:
                    P = json.load(open(pres_file))
                except Exception:
                    P = {}
            if i == "save":
                k = None
                # auto slot: find first empty slot
                for n in "0123":
                    if ("slot"+n) not in P: k = "slot"+n; break
                    if P["slot"+n].get("name") == q.get("name",[""])[0]: k = "slot"+n; break
                if not k: k = "slot0"
                try:
                    h1 = cmd("param_get 8 semitones") or "0 0"
                    vo1 = h1.split()[2] if len(h1.split())>2 else "0"
                except Exception:
                    vo1 = "0"
                try:
                    h2 = cmd("param_get 11 semitones") or "0 0"
                    vo2 = h2.split()[2] if len(h2.split())>2 else "0"
                except Exception:
                    vo2 = "0"
                try:
                    h3 = cmd("param_get 12 semitones") or "0 0"
                    vo3 = h3.split()[2] if len(h3.split())>2 else "0"
                except Exception:
                    vo3 = "0"
                try:
                    c15 = cmd("param_get 15 dry") or "0 0 0"
                    dr = c15.split()[2] if len(c15.split())>2 else "0"
                except Exception: dr = "0"
                try:
                    c15b = cmd("param_get 15 harm") or "0 0 0"
                    hm = c15b.split()[2] if len(c15b.split())>2 else "-6"
                except Exception: hm = "-6"
                try:
                    c15c = cmd("param_get 15 width") or "0 0 0"
                    wd = c15c.split()[2] if len(c15c.split())>2 else "15"
                except Exception: wd = "15"
                try:
                    c15d = cmd("param_get 15 comp") or "0 0 0"
                    cp = c15d.split()[2] if len(c15d.split())>2 else "24"
                except Exception: cp = "24"
                hb_on = "1" if os.path.exists(os.path.join(WORKDIR,"harmony.state")) else "0"
                try:
                    ch13 = cmd("param_get 13 delay_base")
                    ch_db = ch13.split()[2] if len(ch13.split())>2 else "12"
                    ch13b = cmd("param_get 13 detune")
                    ch_dt = ch13b.split()[2] if len(ch13b.split())>2 else "1.5"
                    ch13c = cmd("param_get 13 law_freq")
                    ch_fq = ch13c.split()[2] if len(ch13c.split())>2 else "0.6"
                except Exception: ch_db, ch_dt, ch_fq = "12","1.5","0.6"
                try:
                    fl14 = cmd("param_get 14 detune")
                    fl_dt = fl14.split()[2] if len(fl14.split())>2 else "0"
                    fl14b = cmd("param_get 14 law_freq")
                    fl_fq = fl14b.split()[2] if len(fl14b.split())>2 else "0.2"
                    fl14c = cmd("param_get 14 feedback")
                    fl_fb = fl14c.split()[2] if len(fl14c.split())>2 else "0"
                except Exception: fl_dt, fl_fq, fl_fb = "0","0.2","0"
                ch_byp = "0" if sh("jack_lsp -c 2>/dev/null | grep -A1 'system:capture_2' | grep -A1 'effect_13:input' | grep -q effect_13:output && jack_lsp -c 2>/dev/null | grep -q 'effect_7:out => effect_13:input'") else "1"
                P[k] = {"amp": q.get("amp", [""])[0], "ir": q.get("ir", [""])[0], "name": q.get("name", ["preset"])[0],
                        "voice1": vo1, "voice2": vo2, "voice3": vo3, "harm": hb_on,
                        "dry": dr, "harm": hm, "width": wd, "comp": cp,
                        "ch_db": ch_db, "ch_dt": ch_dt, "ch_fq": ch_fq, "ch_on": "1",
                        "fl_dt": fl_dt, "fl_fq": fl_fq, "fl_fb": fl_fb, "fl_on": "1" if fl_dt not in ("0","") else "0"}
                open(pres_file, "w").write(json.dumps(P, indent=1))
                out = json.dumps({"msg": "preset %s sauvé (%s)" % (k[-1].upper(), P[k]["name"]), "slot": k[-1]})

            elif i.isdigit():
                k = "slot" + i
                if k in P:
                    d = P[k]
                    if d.get("amp"):
                        cmd('patch_set 0 http://github.com/mikeoliphant/neural-amp-modeler-lv2#model "%s"' % d["amp"])
                    if d.get("ir"):
                        merge_ir_db(d["ir"])
                        h = fhash(d["ir"])
                        p0 = (h >> 48) & 0xffff
                        p1 = (h >> 24) & 0xffffff
                        p2 = h & 0xffffff
                        cmd("param_set 6 port_fhash_0 %d" % p0)
                        cmd("param_set 6 port_fhash_1 %d" % p1)
                        cmd("param_set 6 port_fhash_2 %d" % p2)
                    # restore harmony voices
                    v1 = str(d.get("voice1","4")).replace("\x00","").strip() or "4"; v2 = str(d.get("voice2","0")).replace("\x00","").strip(); v3 = str(d.get("voice3","0")).replace("\x00","").strip()
                    conns = sh("jack_lsp 2>/dev/null")
                    for inst, st in ((8, v1), (11, v2), (12, v3)):
                        key = "effect_%d:input" % inst
                        if key not in conns and (st not in ("0", "")):
                            uri = "http://breakfastquay.com/rdf/lv2-rubberband#mono"
                            cmd("add %s %d" % (uri, inst))
                        if st not in ("0", ""):
                            cmd("param_set %d semitones %s" % (inst, st))
                            cmd("param_set %d crispness 1" % inst)
                    dr = str(d.get("dry","0")).strip() or "0"
                    hm = str(d.get("harm","-6")).strip() or "-6"
                    wd = str(d.get("width","15")).strip() or "15"
                    cp = str(d.get("comp","0")).strip() or "0"
                    if "effect_15" in conns or "effect_15:input" not in conns:
                        if "effect_15" not in conns:
                            cmd("add http://nonol.dev/harmmix 15")
                        cmd("param_set 15 dry %s" % dr)
                        cmd("param_set 15 harm %s" % hm)
                        cmd("param_set 15 width %s" % wd)
                        cmd("param_set 15 comp %s" % cp)
                        sh("jack_connect effect_14:output effect_15:in1; jack_connect effect_8:output effect_15:in2; jack_connect effect_15:outL system:playback_1; jack_connect effect_15:outR system:playback_2", timeout=10)
                    ch_db = str(d.get("ch_db","12")).strip() or "12"
                    ch_dt = str(d.get("ch_dt","1.5")).strip() or "1.5"
                    ch_fq = str(d.get("ch_fq","0.6")).strip() or "0.6"
                    fl_dt = str(d.get("fl_dt","0")).strip() or "0"
                    fl_fq = str(d.get("fl_fq","0.2")).strip() or "0.2"
                    fl_fb = str(d.get("fl_fb","0")).strip() or "0"
                    if "effect_13" not in conns:
                        cmd("add http://plugin.org.uk/swh-plugins/multivoiceChorus 13")
                        cmd("param_set 13 voices 2")
                    if "effect_14" not in conns:
                        cmd("add http://plugin.org.uk/swh-plugins/flanger 14")
                    cmd("param_set 13 delay_base %s" % ch_db)
                    cmd("param_set 13 detune %s" % ch_dt)
                    cmd("param_set 13 law_freq %s" % ch_fq)
                    cmd("param_set 14 delay_base 6.3")
                    cmd("param_set 14 detune %s" % fl_dt)
                    cmd("param_set 14 law_freq %s" % fl_fq)
                    cmd("param_set 14 feedback %s" % fl_fb)
                    sh("jack_connect system:capture_2 effect_0:input; jack_connect effect_0:output effect_7:in; jack_connect effect_7:out effect_13:input; jack_connect effect_13:output effect_14:input; jack_connect effect_14:output effect_15:in1; jack_connect effect_15:outL system:playback_1; jack_connect effect_15:outR system:playback_2", timeout=10)
                    h_on = d.get("harm","0")
                    if h_on == "1":
                        open(os.path.join(WORKDIR,"harmony.state"),"w").write("1")
                        sh("jack_connect system:capture_2 effect_8:input; jack_connect effect_8:output system:playback_1; jack_connect effect_8:output system:playback_2; jack_connect system:capture_2 effect_11:input; jack_connect effect_11:output system:playback_1; jack_connect effect_11:output system:playback_2; jack_connect system:capture_2 effect_12:input; jack_connect effect_12:output system:playback_1; jack_connect effect_12:output system:playback_2", timeout=10)
                    else:
                        if os.path.exists(os.path.join(WORKDIR,"harmony.state")):
                            os.remove(os.path.join(WORKDIR,"harmony.state"))
                    n = d.get("name", "preset")
                    out = json.dumps({"name": n, "msg": "preset %s: %s" % (i.upper(), n), "amp": d.get("amp",""), "ir": d.get("ir","")})
                else:
                    out = json.dumps({"name": "vide", "msg": "preset %s vide" % i.upper()})
        elif u.path == "/api/onoff":
            state_file = os.path.join(WORKDIR, "harmony.state")
            cur = os.path.exists(state_file)
            if cur:
                os.path.exists(state_file) and os.remove(state_file)
                sh("jack_disconnect system:capture_2 effect_8:input; jack_disconnect effect_8:output system:playback_1; jack_disconnect effect_8:output system:playback_2; jack_disconnect system:capture_2 effect_11:input; jack_disconnect system:capture_2 effect_12:input; jack_disconnect effect_12:output system:playback_1; jack_disconnect effect_12:output system:playback_2", timeout=10)
                out = json.dumps({"state": "harmony OFF"})
            else:
                open(state_file, "w").write("1")
                # create rubberband instances if they don't exist (fresh mod-host)
                lsp = sh("jack_lsp 2>/dev/null")
                if "effect_8:input" not in lsp:
                    cmd("add http://breakfastquay.com/rdf/lv2-rubberband#mono 8")
                    cmd("param_set 8 semitones 4")
                    cmd("param_set 8 crispness 3")
                if "effect_11:input" not in lsp:
                    cmd("add http://breakfastquay.com/rdf/lv2-rubberband#mono 11")
                    cmd("param_set 11 semitones 12")
                if "effect_12:input" not in lsp:
                    cmd("add http://breakfastquay.com/rdf/lv2-rubberband#mono 12")
                    cmd("param_set 12 semitones 7")
                cmd("bypass 8 0")
                sh("jack_connect system:capture_2 effect_8:input; jack_connect effect_8:output system:playback_1; jack_connect effect_8:output system:playback_2; jack_connect system:capture_2 effect_11:input; jack_connect effect_11:output system:playback_1; jack_connect effect_11:output system:playback_2; jack_connect system:capture_2 effect_12:input; jack_connect effect_12:output system:playback_1; jack_connect effect_12:output system:playback_2", timeout=10)
                out = json.dumps({"state": "harmony ON"})
        elif u.path == "/api/logs2":
            j = sh("grep -iE 'xrun|error|alsa' " + WORKDIR + "/jack/jackd.log 2>/dev/null | tail -6")
            m = sh("tail -n 8 /tmp/modhost.log 2>/dev/null | grep -v Acquire")
            out = json.dumps({"log": (j + "\n" + m).strip()})
        else:
            return self.send(404, "nope", "text/plain")
        self.send(200, out, "text/plain; charset=utf-8")


    def do_POST(self):
        u = urlparse(self.path)
        try:
            cl = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(cl).decode()
        except Exception:
            body = ""
        out = "ok"
        if u.path == "/api/presetsload":
            try:
                data = json.loads(body)
                open(os.path.join(WORKDIR, "presets.json"), "w").write(json.dumps(data, indent=1))
                out = "presets importés ✓"
            except Exception as e:
                out = "ERR " + str(e)
        self.send(200, out, "text/plain")

    def log_message(self, *a): pass

if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8066), H).serve_forever()
