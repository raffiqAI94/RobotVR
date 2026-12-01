#!/usr/bin/env python3
"""The Mac's connect command on a pretend Mac (stub programs, own ports): connects, loses its network, gets a new address, comes
back by itself; password logins and 'stop'.   test_connect_keep.py <out dir>"""
import http.server, os, re, signal, socket, subprocess, sys, threading, time
from pathlib import Path
out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True); SRC = Path(__file__).resolve().parents[1] / "scripts/controlroom-mac.sh"; PORT, TLS, SITE = 8817, 8818, 8819; checks, relays = [], []
for p in (PORT, TLS, SITE):
    with socket.socket() as k:
        if k.connect_ex(("127.0.0.1", p)) == 0: sys.exit("port %d is in use by another program: nothing started" % p)
def check(n, ok, d=""): checks.append(bool(ok)); print("%-4s %-84s %s" % ("ok" if ok else "FAIL", n, d))
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith("/api/relay"): relays.append(self.path)
        b = b'{"robot": true}'; self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", SITE), H).serve_forever, daemon=True).start()
bin_, home = out / "bin", out / "home"; bin_.mkdir(exist_ok=True); home.mkdir(exist_ok=True); net, ip, log = out / "net", out / "ip", out / "calls"; net.write_text("up"); ip.write_text("10.1.1.5"); log.write_text("")
(out / "fwd.py").write_text("import socket,threading,signal,time\nfz=[0]\nsignal.signal(signal.SIGUSR1,lambda *a: fz.__setitem__(0,1)); signal.signal(signal.SIGUSR2,lambda *a: fz.__setitem__(0,0))\ndef pipe(a,b):\n  try:\n    while True:\n      d=a.recv(65536)\n      while fz[0]: time.sleep(0.05)\n      if not d: break\n      b.sendall(d)\n  except OSError: pass\n  finally:\n    a.close(); b.close()\ns=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(('127.0.0.1',%d)); s.listen(20)\nwhile True:\n  c,_=s.accept(); r=socket.create_connection(('127.0.0.1',%d)); threading.Thread(target=pipe,args=(c,r),daemon=True).start(); threading.Thread(target=pipe,args=(r,c),daemon=True).start()\n" % (PORT, SITE))
def stub(name, body): f = bin_ / name; f.write_text("#!/bin/bash\n" + body); f.chmod(0o755)
stub("ssh", 'echo "ssh $*" >> "%s"\nif [ "$(cat "%s")" = down ]; then echo "ssh: connect to host: Network is unreachable" >&2; exit 255; fi\nif [ "$(cat "%s")" = password ]; then case "$*" in *BatchMode=yes*) echo "raffiq@host: Permission denied (publickey,password)." >&2; exit 255;; esac; fi\ncase "$*" in *"-L "*) ;; *) exit 0;; esac\n( exec -a "ssh $*" python3 "%s" ) > /dev/null 2>&1 < /dev/null &\nsleep 0.6; exit 0\n' % (log, net, net, out / "fwd.py"))
stub("nc", 'case "$*" in *127.0.0.1*) exit 1;; esac\n[ "$(cat "%s")" != down ]\n' % net); stub("ipconfig", 'cat "%s"\n' % ip); stub("route", "echo '  interface: en0'\n"); stub("scutil", "echo Pretend-Mac\n"); stub("osascript", 'echo "notify $*" >> "%s"\n' % log); stub("open", "exit 0\n"); stub("adb", "exit 1\n")
(bin_ / "adb").unlink()
script = SRC.read_text().replace("__HOST__", "100.64.0.9").replace("__PORT__", str(PORT)).replace("__USER__", "raffiq").replace("__TLS__", str(TLS)); env = dict(os.environ, PATH="%s:/usr/bin:/bin" % bin_, HOME=str(home))
def run(*a): return subprocess.run(["bash", "-s", *a], input=script, text=True, capture_output=True, env=env, timeout=60)
def up():
    try: import urllib.request; return b"robot" in urllib.request.urlopen("http://127.0.0.1:%d/api/status" % PORT, timeout=1).read()
    except Exception: return False
def drop(state): net.write_text(state); subprocess.run(["pkill", "-f", "^ssh .*%d:127.0.0.1:%d" % (PORT, PORT)])
def wait(f, s):
    t = time.time()
    while time.time() - t < s:
        if f(): return time.time() - t
        time.sleep(0.2)
    return None
calls = lambda: log.read_text(); keeper = lambda: (home / ".tatweer-liveops/keep.pid").read_text().strip() if (home / ".tatweer-liveops/keep.pid").exists() else ""
alive = lambda p: bool(p) and Path("/proc/%s" % p).exists()
try:
    r = run(); check("connects like before", r.returncode == 0 and up() and "tunnel open" in r.stdout and "10.1.1.5" in r.stdout, r.stdout.strip().splitlines()[-1][:60] if r.stdout else r.stderr[:80]); check("the watcher runs, and offers the address that stays the same", alive(keeper()) and "Pretend-Mac.local" in r.stdout)
    time.sleep(5); check("no needless reconnects while all is well", calls().count("ssh -f") == 1, "%d" % calls().count("ssh -f"))
    n = len(relays); drop("down"); time.sleep(12); check("network gone: keeps trying, says so once", not up() and calls().count("trying again") == 1, "%d tries" % (calls().count("ssh -f") - 1)); ip.write_text("172.20.10.3"); net.write_text("up"); s = wait(up, 30); check("another network: connected again by itself", s is not None, "after %s s" % (s and round(s, 1)))
    s = wait(lambda: any("172.20.10.3" in x for x in relays[n:]), 20); check("the site is told the new address for the headset", s is not None); check("and you are told it", "172.20.10.3" in calls().split("trying again")[-1])
    for k in range(3): drop("up"); s = wait(up, 25); check("tunnel lost, network still there (%d): back by itself" % (k + 1), s is not None, "after %s s" % (s and round(s, 1)))
    drop("password"); s = wait(lambda: "asks for your password" in calls(), 25); check("login with a password: it says the command has to be run again", s is not None); r = run(); check("running it again connects", r.returncode == 0 and up()); check("never more than one watcher", len(subprocess.run(["pgrep", "-f", "keep.sh 100.64.0.9"], capture_output=True, text=True).stdout.split()) == 1)
    sp = lambda: subprocess.run(["pgrep", "-f", "^ssh .*%d:127.0.0.1:%d" % (PORT, PORT)], capture_output=True, text=True).stdout.split()
    def stall(sec, cmd=True):
        o = sp(); [os.kill(int(x), signal.SIGUSR1) for x in o]; time.sleep(sec); n = calls().count("BatchMode"); cont = [x for x in sp() if x in o]; [os.kill(int(x), signal.SIGUSR2) for x in cont]; return o, n
    n0 = calls().count("BatchMode"); o, _ = stall(20); check("password login, network stuck 20 s: the tunnel is kept and carries on", wait(up, 10) is not None and sp() == o, "%d login tries" % (calls().count("BatchMode") - n0)); check("no hammering with logins that cannot work", calls().count("BatchMode") - n0 <= 2)
    o = sp(); [os.kill(int(x), signal.SIGUSR1) for x in o]; r = run(); check("running it again while the old tunnel is stuck connects", r.returncode == 0 and up() and not set(o) & set(sp()), (r.stdout + r.stderr).strip().splitlines()[0][:50])
    net.write_text("up"); o = sp(); [os.kill(int(x), signal.SIGUSR1) for x in o]; s = wait(lambda: up() and not set(o) & set(sp()), 30); check("key login, network stuck: a fresh tunnel replaces it", s is not None, "after %s s" % (s and round(s, 1)))
    p = keeper(); r = run("stop"); time.sleep(1); check("stop: watcher and tunnel gone, and they stay gone", not alive(p) and not up() and not keeper()); time.sleep(8); check("still gone", not up())
    (home / ".tatweer-liveops").rename(home / "gone"); (home / ".tatweer-liveops").write_text("in the way"); net.write_text("up"); r = run(); check("if the watcher cannot be written, connecting still works as before", r.returncode == 0 and up())
finally:
    subprocess.run(["pkill", "-f", "^ssh .*%d:127.0.0.1:%d" % (PORT, PORT)]); subprocess.run(["pkill", "-9", "-f", "^ssh .*%d:127.0.0.1:%d" % (PORT, PORT)]); subprocess.run(["pkill", "-f", "keep.sh 100.64.0.9"])
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
