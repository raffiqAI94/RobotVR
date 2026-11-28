#!/usr/bin/env python3
"""Production watchdog for staging work (read-only on production).

  prodwatch.py <csv_out> <pid_to_stop> [--min-fps 50] [--every 2]

Every interval it reads http://127.0.0.1:8600/api/status (the PRODUCTION gateway; GET only) and records the
MEASURED delivered stream rate (stats.fps), bitrate, configured rate and headset count, plus whole-GPU utilisation
and memory. If production's measured rate stays below --min-fps for 3 consecutive samples, or its gateway stops
answering for 3 samples, or it steps its configured rate down, the staging process <pid> is stopped (SIGTERM) and the
reason is written to <csv_out>.status. Exits when <pid> ends."""
import json, os, signal, subprocess, sys, time, urllib.request

out, pid = sys.argv[1], int(sys.argv[2])
min_fps = float(sys.argv[sys.argv.index("--min-fps") + 1]) if "--min-fps" in sys.argv else 50.0
every = float(sys.argv[sys.argv.index("--every") + 1]) if "--every" in sys.argv else 2.0


def alive(p):
    try:
        os.kill(p, 0); return True
    except OSError:
        return False


def gpu():
    try:
        line = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=5).stdout.strip().splitlines()[0]
        util, mem = [x.strip() for x in line.split(",")]
        apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=5).stdout
        own = next((l.split(",")[1].strip() for l in apps.splitlines() if l.split(",")[0].strip() == str(pid)), "0")
        return util, mem, own
    except Exception:
        return "", "", ""


status, bad_fps, bad_link = "finished", 0, 0
with open(out, "w") as f:
    f.write("time,prod_measured_fps,prod_configured_fps,prod_kbps,prod_headsets,gpu_util,gpu_mem_used_mib,staging_mib\n")
    while alive(pid):
        measured = configured = kbps = heads = ""
        try:
            d = json.load(urllib.request.urlopen("http://127.0.0.1:8600/api/status", timeout=2))
            measured, configured, kbps = d["stats"].get("fps", ""), d["video"].get("fps", ""), d["stats"].get("kbps", "")
            heads = sum(1 for c in d.get("clients", []) if c.get("view") == "headset")
            bad_link = 0
            bad_fps = bad_fps + 1 if (isinstance(measured, (int, float)) and measured < min_fps) else 0
            if configured == 30:
                status = "aborted_production_stepped_down"
        except Exception:
            bad_link += 1
        util, mem, own = gpu()
        f.write(f"{time.strftime('%H:%M:%S')},{measured},{configured},{kbps},{heads},{util},{mem},{own}\n"); f.flush()
        if bad_fps >= 3:
            status = f"aborted_production_below_{min_fps:g}fps"
        if bad_link >= 3:
            status = "aborted_production_unreachable"
        if status != "finished":
            os.kill(pid, signal.SIGTERM)
            break
        time.sleep(every)
open(out + ".status", "w").write(status + "\n")
print("prodwatch:", status)
