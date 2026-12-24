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


# ---- health: slower facts, one ssh call per worker about once a minute (kept out of wprobe so rstat stays fast) ----
HEALTH_SNIPPET = r"""
u=$(cut -d. -f1 /proc/uptime 2>/dev/null)
if command -v tmux >/dev/null 2>&1; then j=$(tmux ls -F '#{session_name}' 2>/dev/null | grep -c '^rrun-'); else j=0; fi
c=unknown
if command -v docker >/dev/null 2>&1; then o=$(timeout 8 docker ps -q 2>/dev/null) && c=$(printf '%s' "$o" | grep -c .); fi
m=unknown
if command -v systemctl >/dev/null 2>&1; then
  if [ -e /etc/systemd/system/mlw-maintain.timer ]; then
    if systemctl is-active -q mlw-maintain.timer 2>/dev/null; then m=active; else m=inactive; fi
  else m=missing; fi
fi
e=unknown
# a boot's kernel log is never empty: a failed, timed-out or empty read stays "unknown", never 0
if k=$(timeout 8 journalctl -k -b -q --no-pager 2>/dev/null) && [ -n "$k" ]; then
  e=$(printf '%s\n' "$k" | grep -ciE 'I/O error|EXT4-fs error|blk_update_request|Buffer I/O error|critical medium error')
fi
r=$(awk '$2 == "/" {print $4}' /proc/mounts 2>/dev/null | tail -1)
case ",$r," in ,,) r=unknown ;; *,ro,*) r=yes ;; *) r=no ;; esac
l=$(cat /sys/class/power_supply/BAT*/charge_control_end_threshold 2>/dev/null | head -1)
echo "health up_s=${u:-unknown} jobs=${j:-unknown} containers=$c cleanup=$m io_errors=${e:-unknown} root_ro=$r charge_limit=${l:-none}"
"""


def parse_health(text):
    """{uptime_s, jobs, containers, io_errors, charge_limit: int or None; cleanup: active|inactive|missing|unknown; root_ro: bool or None}.

    A check that could not run is None ("unknown"), never 0: the page must not show an unknown as healthy."""
    line = next((ln for ln in (text or "").splitlines() if ln.startswith("health ")), None)
    if line is None:
        return None
    d = parse(line)

    def n(k):
        v = d.get(k, "")
        return int(v) if v.isdigit() else None
    cleanup = d.get("cleanup")
    return {"uptime_s": n("up_s"), "jobs": n("jobs"), "containers": n("containers"), "io_errors": n("io_errors"),
            "charge_limit": n("charge_limit"),
            "cleanup": cleanup if cleanup in ("active", "inactive", "missing") else "unknown",
            "root_ro": {"yes": True, "no": False}.get(d.get("root_ro"))}


def poll_health(hosts, timeout=30):
    """{worker name: health dict or None (could not ask)}; all workers at once."""
    procs = []
    for host in hosts:
        try:
            p = subprocess.Popen([tool_path("COMMAND_CENTRE_SSH", "ssh"), "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                                  host, "bash", "-s"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, universal_newlines=True)
        except OSError:
            p = None
        procs.append((host, p))
    out = {}

    def one(host, p):
        if p is None:
            out[host] = None
            return
        try:
            text, _ = p.communicate(HEALTH_SNIPPET, timeout=timeout)
            out[host] = parse_health(text) if p.returncode == 0 else None
        except subprocess.TimeoutExpired:
            p.kill()
            out[host] = None
    threads = [threading.Thread(target=one, args=hp, daemon=True) for hp in procs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out


def fleet(workers):
    """Combined numbers over the reachable workers. RAM is not pooled, so the biggest free RAM on one machine is kept
    next to the total. "next" uses the same rule as `rrun run --on auto`: lowest 1-min load per thread among workers with
    at least 10% free disk, ties broken by more free RAM."""
    up = [w for w in workers if w.get("status") == "ok"]

    def i(w, k):
        v = w.get(k)
        return v if isinstance(v, (int, float)) else None

    def load1(w):
        try:
            return float(str(w.get("load", "")).split("/")[0])
        except ValueError:
            return None
    f = {"total": len(workers), "online": len(up), "threads": sum(i(w, "cores") or 0 for w in up),
         "load1": round(sum(load1(w) or 0 for w in up), 2),
         "ram_free_mb": sum(i(w, "ram_available_mb") or 0 for w in up), "ram_total_mb": sum(i(w, "ram_total_mb") or 0 for w in up),
         "ram_free_max_mb": None, "ram_free_max_on": None,
         "disk_free_gb": sum(i(w, "disk_free_gb") or 0 for w in up), "disk_total_gb": sum(i(w, "disk_total_gb") or 0 for w in up),
         "disk_low_pct": None, "disk_low_on": None, "jobs": None, "containers": None, "counted": 0, "next": None}
    for w in up:
        a = i(w, "ram_available_mb")
        if a is not None and (f["ram_free_max_mb"] is None or a > f["ram_free_max_mb"]):
            f["ram_free_max_mb"], f["ram_free_max_on"] = a, w.get("name")
        p = i(w, "disk_free_pct")
        if p is not None and (f["disk_low_pct"] is None or p < f["disk_low_pct"]):
            f["disk_low_pct"], f["disk_low_on"] = p, w.get("name")
        h = w.get("health") or {}
        for k in ("jobs", "containers"):
            if h.get(k) is not None:
                f[k] = (f[k] or 0) + h[k]
        if h.get("jobs") is not None:
            f["counted"] += 1
    cands = []
    for w in up:
        l, c, p = load1(w), i(w, "cores"), i(w, "disk_free_pct")
        if l is None or not c or p is None or p < 10:
            continue
        cands.append((l / c, -(i(w, "ram_available_mb") or 0), w.get("name")))
    if cands:
        f["next"] = min(cands)[2]
    return f
