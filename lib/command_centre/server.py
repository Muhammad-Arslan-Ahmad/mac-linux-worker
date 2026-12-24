"""HTTP server and pollers. Localhost only, GET only, Host allow-list (Handler comes from wdash)."""
import argparse
import json
import os
import re
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import VERSION, config, model
from .sources import Unavailable, agents, evidence, files, git, github, jobs, machines, tickets, unavailable

NAME_OK = re.compile(r"^[A-Za-z0-9._-]+$")
FALLBACK_PAGE = "<!DOCTYPE html><title>Command centre</title><h1>Mac + worker resources</h1><p>The page module is not installed.</p>"


def log(*a):
    print("command-centre:", *a, file=sys.stderr, flush=True)


class Poller(threading.Thread):
    def __init__(self, name, interval, fn, on_error, stop):
        threading.Thread.__init__(self, name=name, daemon=True)
        self.interval, self.fn, self.on_error, self.stop_event = interval, fn, on_error, stop

    def run(self):
        while not self.stop_event.is_set():
            started = time.time()
            try:
                self.fn()
            except Unavailable:
                self.on_error()
            except Exception as e:  # keep every other source alive whatever one round does
                log("poll error in %s: %s" % (self.name, e.__class__.__name__))
                self.on_error()
            self.stop_event.wait(max(0.05, self.interval - (time.time() - started)))


class App(object):
    def __init__(self, projects, host, private=False, demo=False, state_dir=None, scale=1.0, with_machines=True, workers=None):
        self.hosts = list(workers or [host])
        self.host, self.private, self.demo, self.scale = self.hosts[0], private, demo, scale
        self.jobs_host = self.host if len(self.hosts) == 1 else None  # None: rrun asks every worker
        self.with_machines = with_machines
        self.state = model.State(projects, host=self.host, private=private, state_dir=state_dir, persist=not demo,
                                 workers=self.hosts)
        self.stop = threading.Event()
        self.threads = []
        self.ALLOWED_HOSTS = set()  # Host headers we answer; anything else is refused (blocks DNS-rebinding pages)

    def _every(self, name, seconds, fn, on_error):
        t = Poller(name, max(0.05, seconds * self.scale), fn, on_error, self.stop)
        self.threads.append(t)
        t.start()

    def start(self):
        if self.demo:
            return
        if self.with_machines:
            t = threading.Thread(target=self._machines_loop, name="machines", daemon=True)
            self.threads.append(t)
            t.start()
            self._every("health", 60, self._health_once, lambda: None)
        for p in self.state.projects:
            if p.error:
                continue
            self._start_project(p)

    def _machines_loop(self):
        last_jobs = 0.0
        while not self.stop.is_set():
            try:
                start = time.time()
                t_ms, l, results = machines.poll_once(self.hosts)
                self.state.set_workers(t_ms, l, results)
                if any(r[1] for r in results) and time.time() - last_jobs > 10 * self.scale:
                    last_jobs = time.time()
                    try:
                        self.state.set_jobs_text(jobs.ls_text(self.jobs_host, max_age=0), t_ms)
                    except Unavailable:
                        pass
                self.stop.wait(max(0.2 * min(1.0, self.scale), 2 * self.scale - (time.time() - start)))
            except Exception as e:  # keep the dashboard alive whatever one round does
                log("poll error in machines: %s" % e.__class__.__name__)
                self.stop.wait(2)

    def _health_once(self):
        self.state.set_health(machines.poll_health(self.hosts), int(time.time() * 1000))

    def _start_project(self, p):
        st = self.state

        def source(name, src, seconds, key=None):
            def run():
                st.set_block(p.id, name, src.poll())

            def fail():
                st.set_failure(p.id, name, unavailable())
            if src.configured():
                self._every("%s:%s" % (p.id, name), seconds, run, fail)
            else:
                st.set_block(p.id, name, {"status": "not_configured", "items": []})
        source("agents", agents.AgentsSource(p), 10)
        source("jobs", jobs.JobsSource(p, self.jobs_host), 10)
        source("worktrees", git.WorktreesSource(p), 30)
        source("prs", github.GithubSource(p), 60)
        source("tickets", tickets.TicketsSource(p), 60)
        source("reviews", evidence.EvidenceSource(p), 60)
        fs = files.FilesSource(p)
        if fs.configured():
            def run_files():
                out = fs.poll()
                st.set_block(p.id, "needs_you", out["needs_you"])
                st.set_block(p.id, "waves", out["waves"])

            def fail_files():
                st.set_failure(p.id, "needs_you", unavailable())
            self._every("%s:files" % p.id, 5, run_files, fail_files)
        else:
            st.set_block(p.id, "needs_you", {"status": "not_configured", "items": []})
            st.set_block(p.id, "waves", {"status": "not_configured", "waves": [], "updated": None})

    def shutdown(self):
        self.stop.set()

    # ---- responses -----------------------------------------------------------------------------------------
    def page(self):
        try:
            from command_centre import page
            return page.render()
        except ImportError:
            return FALLBACK_PAGE

    def _demo(self):
        from command_centre import demo
        return demo

    def state_json(self):
        if self.demo:
            return self._demo().build_state(time.time())
        return self.state.snapshot()

    def resources_json(self):
        if not self.demo:
            return self.state.api_resources()
        s = self._demo().build_state(time.time())
        out = {"local": [], "worker": [], "jobs": "", "jobs_at": int(time.time() * 1000)}
        for k in ("local", "worker"):
            m = s["machines"][k]
            static = {x: str(m.get(x, "")) for x in ("host", "os", "cores", "pcores", "load", "ram_total_mb",
                                                      "ram_available_mb", "swap_total_mb", "swap_used_mb",
                                                      "mem_pressure", "disk_free")}
            static["arch"] = "x86_64"
            for h in s["machines"]["history"].get(k, []):
                d = dict(static, cpu_pct=h["cpu_pct"], ram_used_pct=h["ram_used_pct"])
                out[k].append({"t": h["t"], "d": d})
        rows = [j for p in s.get("projects", []) for j in p["jobs"]["items"]]
        out["jobs"] = "".join("%-22s %-14s\n" % (j["name"], j["state"]) for j in rows)
        return out

    def joblog(self, pid, job):
        if pid not in self.state.project_ids() and not self.demo:
            return None
        if self.demo:
            return self._demo().job_log(pid, job)
        return self.state.joblog(pid, job)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def json(self, code, obj):
        self.send(code, json.dumps(obj), "application/json")

    def do_GET(self):
        app = self.server.app
        if self.headers.get("Host", "") not in app.ALLOWED_HOSTS:
            self.send(403, "forbidden", "text/plain")
            return
        u = urlsplit(self.path)
        try:
            if u.path == "/api":
                self.json(200, app.resources_json())
            elif u.path == "/api/state":
                self.json(200, app.state_json())
            elif u.path == "/api/joblog":
                q = parse_qs(u.query)
                pid, job = (q.get("project") or [""])[0], (q.get("job") or [""])[0]
                if not NAME_OK.match(pid) or not NAME_OK.match(job):
                    self.json(400, {"error": "bad project or job name"})
                    return
                lines = app.joblog(pid, job)
                if lines is None:
                    self.json(404, {"error": "unknown job"})
                else:
                    self.json(200, {"job": job, "lines": lines})
            elif u.path in ("/", "/index.html"):
                self.send(200, app.page(), "text/html; charset=utf-8")
            else:
                self.send(404, "not found", "text/plain")
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            log("request error: %s" % e.__class__.__name__)
            self.json(500, {"error": "internal error"})


def build(port=8765, host=None, config_dir=None, private=False, demo=False, state_dir=None, scale=1.0, with_machines=True):
    """Create the app and the (not yet serving) HTTP server bound to 127.0.0.1. Returns (httpd, app)."""
    host = host or os.environ.get("RHOST")
    if host and not config.MACHINE_NAME.match(host):
        raise ValueError("bad machine name %r" % host)
    workers = [host] if host else ["worker"] if demo else config.load_workers()
    projects = config.load_projects(config_dir)
    app = App(projects, workers[0], private=private, demo=demo, state_dir=state_dir, scale=scale,
              with_machines=with_machines, workers=workers)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.app = app
    p = httpd.server_address[1]
    app.ALLOWED_HOSTS.update({"127.0.0.1:%d" % p, "localhost:%d" % p})
    return httpd, app


def main(argv=None):
    ap = argparse.ArgumentParser(description="Command centre: projects, agents, jobs and PRs on one localhost page.")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default=None, help="watch only this worker (ssh alias); default: every worker in machines.conf")
    ap.add_argument("--no-open", action="store_true", help="do not open the browser")
    ap.add_argument("--private", action="store_true", help="hide real machine names (for screenshots)")
    ap.add_argument("--demo", action="store_true", help="serve made-up data, read nothing and run nothing")
    ap.add_argument("--config-dir", default=None, help="folder with project .json files")
    ap.add_argument("--version", action="version", version="command-centre " + VERSION)
    a = ap.parse_args(argv)
    if a.demo:
        try:
            from command_centre import demo  # noqa: F401
        except ImportError:
            print("command-centre: demo data is not installed", file=sys.stderr)
            return 1
    try:
        httpd, app = build(a.port, a.host, a.config_dir, a.private, a.demo)
    except ValueError as e:
        print("command-centre: %s" % e, file=sys.stderr)
        return 2
    app.start()
    url = "http://127.0.0.1:%d" % a.port
    print("command-centre on %s (Ctrl-C to stop)" % url, flush=True)
    if not a.no_open:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    app.shutdown()
    return 0
