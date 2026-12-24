"""Machines: wprobe on this Mac and, over ssh, on every worker (plus battery). parse() and sample() come from wdash."""
import os
import subprocess
import threading
import time

from .. import config
from . import tool_path

PROBE = os.path.join(config.BIN_DIR, "wprobe")
KEEP = 180  # samples: 6 minutes at one every 2 s

BATTERY_SNIPPET = r"""
for d in /sys/class/power_supply/BAT*; do
  [ -r "$d/capacity" ] || continue
  echo "battery percent=$(cat "$d/capacity" 2>/dev/null) status=$(tr ' ' _ < "$d/status" 2>/dev/null)"
  break
done
for a in /sys/class/power_supply/AC*/online /sys/class/power_supply/ADP*/online; do
  [ -r "$a" ] && echo "ac online=$(cat "$a" 2>/dev/null)"
done
true
"""


def parse(line):
    out = {}
    for part in line.split():
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


def sample(proc, stdin_text=None):
    """Read one probe's output. Returns (facts, battery) or (None, None); battery is None without one."""
    try:
        text, _ = proc.communicate(stdin_text, timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.communicate(timeout=2)
        except Exception:
            pass
        return None, None
    if proc.returncode != 0 or "host=" not in text:
        return None, None
    lines = text.strip().splitlines()
    kv = [ln for ln in lines if "host=" in ln and not ln.startswith(("battery ", "ac "))]
    if not kv:
        return None, None
    d = parse(kv[-1])
    try:
        total = float(d["ram_total_mb"])
        avail = float(d["ram_available_mb"])
        d["ram_used_pct"] = round(100 * (total - avail) / total, 1)
        d["cpu_pct"] = float(d["cpu_pct"])
    except (KeyError, ValueError, ZeroDivisionError):
        return None, None
    if "battery_pct" in d:
        try:
            pct = int(d["battery_pct"])
        except ValueError:
            return d, None
        status = d.get("battery_status", "").replace("_", " ")
        if status.lower() in ("", "none"):
            status = "Unknown"
        on = d.get("on_charger")
        return d, {"percent": pct, "status": status,
                   "on_charger": on == "yes" if on in ("yes", "no") else status in ("Charging", "Full")}
    battery = None
    ac = None
    for ln in lines:
        if ln.startswith("battery "):
            b = parse(ln)
            try:
                pct = int(b["percent"])
            except (KeyError, ValueError):
                continue
            battery = {"percent": pct, "status": b.get("status", "").replace("_", " ") or "Unknown"}
        elif ln.startswith("ac ") and parse(ln).get("online") in ("0", "1"):
            ac = ac or parse(ln)["online"] == "1"
    if battery is not None:
        battery["on_charger"] = ac if ac is not None else battery["status"] in ("Charging", "Full")
    return d, battery


def start_probes(hosts):
    """Start the probe here and over ssh on every worker at the same time; returns (local_proc, [(name, proc)], script)."""
    loc = subprocess.Popen(["bash", PROBE], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True)
    with open(PROBE) as f:
        script = f.read() + "\n" + BATTERY_SNIPPET
    rems = []
    for host in hosts:
        try:
            rem = subprocess.Popen([tool_path("COMMAND_CENTRE_SSH", "ssh"), "-o", "BatchMode=yes", "-o", "ConnectTimeout=3",
                                    host, "bash", "-s"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, universal_newlines=True)
        except OSError:
            rem = subprocess.Popen(["false"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   universal_newlines=True)
        rems.append((host, rem))
    return loc, rems, script


def poll_once(hosts):
    """One round: returns (t_ms, local_facts, [(name, facts, battery)]); a worker that did not answer has facts None."""
    if isinstance(hosts, str):
        hosts = [hosts]
    start = time.time()
    loc, rems, script = start_probes(hosts)
    results = [None] * len(rems)

    def one(i):
        results[i] = sample(rems[i][1], script)
    threads = [threading.Thread(target=one, args=(i,), daemon=True) for i in range(len(rems))]
    for t in threads:
        t.start()
    l, _ = sample(loc)
    for t in threads:
        t.join()
    return int(start * 1000), l, [(rems[i][0],) + tuple(results[i] or (None, None)) for i in range(len(rems))]


def to_view(d, battery=None, with_battery=False):
    """Contract shape of one machine from raw probe facts."""
    def num(k):
        try:
            return int(float(d[k]))
        except (KeyError, ValueError):
            return 0
    def opt(k):
        try:
            return int(float(d[k]))
        except (KeyError, ValueError):
            return None
    swap_total, swap_used = num("swap_total_mb"), num("swap_used_mb")
    v = {"status": "ok", "host": d.get("host", ""), "os": d.get("os", ""), "cores": num("cores"),
         "pcores": num("pcores"), "cpu_pct": d.get("cpu_pct", 0), "load": d.get("load", ""),
         "ram_total_mb": num("ram_total_mb"), "ram_available_mb": num("ram_available_mb"),
         "ram_used_pct": d.get("ram_used_pct", 0), "swap_total_mb": swap_total, "swap_used_mb": swap_used,
         "swap_used_pct": round(100.0 * swap_used / swap_total, 1) if swap_total > 0 else 0.0,
         "mem_pressure": d.get("mem_pressure", ""), "disk_free": d.get("disk_free", ""),
         "disk_total_gb": opt("disk_total_gb"), "disk_free_gb": opt("disk_free_gb"), "disk_free_pct": opt("disk_free_pct")}
    if with_battery:
        v["battery"] = battery
    return v
