"""Unit tests for the command centre backend. Run: python3 -m unittest discover -s tests -p 'test_*.py'"""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from command_centre import config, model, sanitize, server  # noqa: E402
from command_centre.sources import Unavailable, agents, evidence, files, git, github, jobs, machines, run_cmd, tickets  # noqa: E402
from command_centre.sources import parse_iso  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures")
STUBS = os.path.join(FIX, "stubs")
SECRETS = ["sk-ant-FAKE0123456789abcdef", "TOKEN=supersecret", "supersecret", "AWS_SECRET_ACCESS_KEY=abc",
           "export AWS_SECRET_ACCESS_KEY=abc", "PROMPT-MARKER"]

PATTERNS = {
    "stage": [r"^== (?P<stage>\w+)$"],
    "step": [r"^==> (?P<step>[\w:-]+):"],
    "result": [r"^(?P<check>[\w:-]+)\s+(?P<result>PASSED|FAILED|NOT AVAILABLE)\s+(?P<secs>[\d.]+)"],
    "exit": [r"^(?P<stage>[A-Z]+)_EXIT=(?P<code>\d+)"],
    "summary": [r"^VERIFY (?P<verdict>PASSED|FAILED|INCOMPLETE)"],
}


def local_ts(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(epoch))


def utc_ts(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(epoch))


def read_fixture(name):
    with open(os.path.join(FIX, name)) as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def make_stub_dir(root, now):
    d = os.path.join(root, "stub")
    write(os.path.join(d, "ls.txt"), read_fixture("rrun_ls.txt"))
    fail, run, old = (read_fixture(n) for n in ("rrun_log_failed.log", "rrun_log_running.log", "rrun_log_passed_old.log"))

    def render(t, s, e=None):
        return t.replace("@START@", local_ts(s)).replace("@END@", local_ts(e) if e else "")
    write(os.path.join(d, "logs", "webapp-cal-170916.log"), render(fail, now - 3000, now - 300))
    write(os.path.join(d, "logs", "webapp-full-1805.log"), render(run, now - 250))
    write(os.path.join(d, "logs", "webapp-old-0900.log"), render(old, now - 6 * 3600, now - 5.9 * 3600))
    write(os.path.join(d, "logs", "webapp-stopped-1.log"), render(run, now - 3600))
    write(os.path.join(d, "gh_prs.json"), read_fixture("gh_prs.json").replace("@TODAY@", utc_ts(now).replace(".000Z", "Z")))
    write(os.path.join(d, "tickets_list.json"), read_fixture("tickets_list.json"))
    write(os.path.join(d, "ticket_show_T-1.md"), read_fixture("ticket_show_T-1.md"))
    return d


def jl(ts, typ, cwd, message=None, **extra):
    o = {"type": typ, "timestamp": utc_ts(ts), "cwd": cwd}
    if message is not None:
        o["message"] = message
    o.update(extra)
    return json.dumps(o)


def assistant(ts, cwd, msg_id, blocks, model_name="claude-sonnet-4-6", usage=(100, 1000, 5000, 200)):
    u = {"input_tokens": usage[0], "cache_creation_input_tokens": usage[1], "cache_read_input_tokens": usage[2],
         "output_tokens": usage[3]}
    return jl(ts, "assistant", cwd, {"id": msg_id, "model": model_name, "usage": u, "content": blocks})


def tool_use(name, **inp):
    return {"type": "tool_use", "id": "tu_" + name, "name": name, "input": inp}


def user_text(ts, cwd, text):
    return jl(ts, "user", cwd, {"role": "user", "content": text})


def tool_result(ts, cwd, text, tool_use_id="tu_Bash"):
    return jl(ts, "user", cwd, {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tool_use_id, "content": text}]})


def write_lines(path, lines, mtime=None):
    write(path, "\n".join(lines) + "\n")
    t = mtime if mtime is not None else time.time()
    os.utime(path, (t, t))


def write_meta(path, mtime, finished, desc="Builder", model="sonnet"):
    write(path, json.dumps({"agentType": "general-purpose", "description": desc, "model": model, "finished": finished}))
    os.utime(path, (mtime, mtime))


class TempCase(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="cc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.saved = dict(os.environ)
        self.addCleanup(self._restore)
        self.now = time.time()
        jobs._ls_cache["at"] = 0.0

    def _restore(self):
        os.environ.clear()
        os.environ.update(self.saved)

    def stubs(self):
        d = make_stub_dir(self.tmp, self.now)
        os.environ.update({"STUB_DIR": d, "RRUN": os.path.join(STUBS, "rrun"), "GH": os.path.join(STUBS, "gh")})
        return d


# ---------------------------------------------------------------------------------------------------- sanitize
class SanitizeTests(unittest.TestCase):
    def test_mask_secrets(self):
        t = "FAILED export AWS_SECRET_ACCESS_KEY=abc TOKEN=supersecret sk-ant-FAKE0123456789abcdef Bearer abcdefghijkl123"
        m = sanitize.mask(t)
        for bad in ("abc ", "supersecret", "sk-ant", "abcdefghijkl123"):
            self.assertNotIn(bad, m + " ")
        self.assertIn("TOKEN=***", m)

    def test_mask_keeps_exit_code_and_masks_paths(self):
        self.assertEqual(sanitize.mask("# exit=1 2026-12-11T10:00:00"), "# exit=1 2026-12-11T10:00:00")
        self.assertNotIn("/Users/bob", sanitize.mask("see /Users/bob/secret/dir/file.log now"))
        self.assertEqual(sanitize.mask("\x1b[31mred\x1b[0m"), "red")

    def test_program_name(self):
        pn = sanitize.program_name
        self.assertEqual(pn("npm run test -- --token abc"), "npm")
        self.assertEqual(pn("TOKEN=x FOO=bar npm test"), "npm")
        self.assertEqual(pn("cd /tmp/x && env A=1 sudo /usr/bin/python3 run.py"), "python3")
        self.assertEqual(pn("export AWS_SECRET_ACCESS_KEY=abc; ./scripts/build.sh --all"), "build.sh")
        self.assertIsNone(pn(""))

    def test_now_doing(self):
        repo = "/work/repo"
        nd = sanitize.now_doing
        self.assertEqual(nd("Edit", {"file_path": "/work/repo/src/a.ts"}, repo), "Edit src/a.ts")
        self.assertEqual(nd("Read", {"file_path": "/etc/hosts"}, repo), "Read hosts")
        self.assertEqual(nd("Bash", {"command": "TOKEN=abc npm run x"}, repo), "Bash npm")
        self.assertEqual(nd("Grep", {"pattern": "secret", "path": "/work/repo"}, repo), "Grep")
        self.assertEqual(nd("WebFetch", {"url": "https://x"}, repo), "WebFetch")


# ---------------------------------------------------------------------------------------------------- config
class ConfigTests(TempCase):
    def test_load_defaults_and_errors(self):
        d = os.path.join(self.tmp, "cfg")
        write(os.path.join(d, "ok.json"), json.dumps({"name": "Ok", "repo_path": "~/x", "evidence_glob": "~/ev/*"}))
        write(os.path.join(d, "bad.json"), "{not json")
        write(os.path.join(d, "noname.json"), "{}")
        write(os.path.join(d, "badrx.json"), json.dumps({"name": "R", "job_patterns": {"step": ["("]}}))
        ps = {p.id: p for p in config.load_projects(d)}
        self.assertIsNone(ps["ok"].error)
        self.assertEqual(ps["ok"].alerts["agent_idle_minutes"], 15)
        self.assertEqual(ps["ok"].session_since_hours, 12)
        self.assertTrue(ps["ok"].evidence_globs[0].startswith(os.path.expanduser("~")))
        for k in ("bad", "noname", "badrx"):
            self.assertTrue(ps[k].error, k)

    def test_env_override(self):
        d = os.path.join(self.tmp, "envcfg")
        write(os.path.join(d, "a.json"), json.dumps({"name": "A"}))
        os.environ["COMMAND_CENTRE_CONFIG_DIR"] = d
        self.assertEqual([p.id for p in config.load_projects()], ["a"])

    def test_invalid_project_is_unavailable_not_a_crash(self):
        st = model.State([config.parse_project("bad", {"nope": 1})], persist=False)
        view = st.snapshot()["projects"][0]
        self.assertEqual(view["status"], "unavailable")
        self.assertIn("name is required", view["error"])
        self.assertEqual(view["agents"]["status"], "unavailable")


# ---------------------------------------------------------------------------------------------------- machines
class MachinesConfTests(TempCase):
    def conf(self, text):
        path = os.path.join(self.tmp, "machines.conf")
        with open(path, "w") as f:
            f.write(text)
        return path

    def test_workers_from_conf(self):
        self.assertEqual(config.load_workers(self.conf('# mine\nWORKERS="worker worker2  worker3"\n')), ["worker", "worker2", "worker3"])
        self.assertEqual(config.load_workers(self.conf("WORKERS='a.b c_d'")), ["a.b", "c_d"])

    def test_missing_or_empty_conf_means_worker(self):
        self.assertEqual(config.load_workers(os.path.join(self.tmp, "nope")), ["worker"])
        self.assertEqual(config.load_workers(self.conf('WORKERS=""')), ["worker"])

    def test_bad_name_is_an_error_naming_the_file(self):
        path = self.conf('WORKERS="ok -oProxyCommand=x"')
        with self.assertRaises(ValueError) as cm:
            config.load_workers(path)
        self.assertIn(path, str(cm.exception))
        with self.assertRaises(ValueError):
            config.load_workers(self.conf('WORKERS="a;b"'))


class MachinesTests(unittest.TestCase):
    def test_probe_fields_win_over_battery_snippet(self):
        text = ("host=w os=Ubuntu arch=x86_64 cores=8 pcores=4 cpu_pct=5 load=1/2/3 ram_total_mb=1000 ram_available_mb=500 "
                "disk_total_gb=100 disk_free_gb=8 disk_free_pct=8 battery_pct=61 battery_status=Not_charging on_charger=yes\n"
                "battery percent=99 status=Discharging\nac online=0\n")
        d, bat = machines.sample(subprocess.Popen(["printf", "%s", text], stdout=subprocess.PIPE, universal_newlines=True))
        self.assertEqual(bat, {"percent": 61, "status": "Not charging", "on_charger": True})
        view = machines.to_view(d, bat, with_battery=True)
        self.assertEqual((view["disk_free_pct"], view["disk_free_gb"], view["disk_total_gb"]), (8, 8, 100))

    def test_sample_with_battery(self):
        text = ("host=worker os=Ubuntu-26 arch=x86_64 cores=8 pcores=4 cpu_pct=95 load=1/2/3 ram_total_mb=1000 "
                "ram_available_mb=500 swap_total_mb=100 swap_used_mb=50 mem_pressure=psi0.0 disk_free=10G \n"
                "battery percent=38 status=Not_charging\nac online=0\n")
        proc = subprocess.Popen(["printf", "%s", text], stdout=subprocess.PIPE, universal_newlines=True)
        d, bat = machines.sample(proc)
        self.assertEqual(d["ram_used_pct"], 50.0)
        self.assertEqual(bat, {"percent": 38, "status": "Not charging", "on_charger": False})
        view = machines.to_view(d, bat, with_battery=True)
        self.assertEqual(view["swap_used_pct"], 50.0)
        self.assertEqual(view["battery"]["percent"], 38)

    def test_sample_without_battery(self):
        proc = subprocess.Popen(["printf", "%s", "host=a cpu_pct=1 ram_total_mb=10 ram_available_mb=5\n"],
                                stdout=subprocess.PIPE, universal_newlines=True)
        d, bat = machines.sample(proc)
        self.assertIsNotNone(d)
        self.assertIsNone(bat)

    def test_health_line_and_unknown_checks(self):
        h = machines.parse_health("noise\nhealth up_s=600 jobs=2 containers=unknown cleanup=missing io_errors=0 root_ro=no charge_limit=none\n")
        self.assertEqual(h, {"uptime_s": 600, "jobs": 2, "containers": None, "io_errors": 0, "charge_limit": None,
                             "cleanup": "missing", "root_ro": False})
        self.assertIsNone(machines.parse_health("ssh: connect to host: timed out"))

    def test_fleet_totals_and_next_job(self):
        def w(name, load, cores, avail, disk_pct, jobs=None):
            return {"name": name, "status": "ok", "load": "%s/0/0" % load, "cores": cores, "ram_available_mb": avail,
                    "ram_total_mb": 16000, "disk_free_gb": 50, "disk_total_gb": 200, "disk_free_pct": disk_pct,
                    "health": {"jobs": jobs, "containers": None}}
        f = machines.fleet([w("big", 8, 8, 20000, 40, 3), w("idle", 0.4, 4, 9000, 50), w("full", 0.1, 4, 15000, 5),
                            {"name": "gone", "status": "unreachable"}])
        self.assertEqual((f["online"], f["total"], f["threads"]), (3, 4, 16))
        self.assertEqual((f["ram_free_max_on"], f["disk_low_on"], f["jobs"], f["containers"]), ("big", "full", 3, None))
        self.assertEqual(f["next"], "idle")  # "full" is idler but has under 10% free disk, as in rrun --on auto

    def test_sample_failure(self):
        proc = subprocess.Popen(["false"], stdout=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(machines.sample(proc), (None, None))


# ---------------------------------------------------------------------------------------------------- jobs
class JobsTests(TempCase):
    def project(self, **extra):
        cfg = {"name": "Web app", "worker_job_prefix": "webapp-", "job_patterns": PATTERNS}
        cfg.update(extra)
        p = config.parse_project("webapp", cfg)
        self.assertIsNone(p.error)
        return p

    def test_parse_ls(self):
        got = jobs.parse_ls(read_fixture("rrun_ls.txt"))
        self.assertEqual([(j["name"], j["state"], j["exit"]) for j in got][:3],
                         [("webapp-cal-170916", "done", 1), ("webapp-full-1805", "running", None), ("webapp-old-0900", "done", 0)])

    def test_analyse_failed_log_keeps_only_matching_lines(self):
        text = read_fixture("rrun_log_failed.log").replace("@START@", local_ts(self.now - 3000)).replace("@END@", local_ts(self.now))
        pats = self.project().job_patterns
        info = jobs.analyse_log(text, pats)
        joined = "\n".join(info["lines"])
        self.assertIn("test  FAILED  692.4", joined)
        self.assertIn("== FULL", joined)
        self.assertIn("==> typecheck:", joined)
        self.assertIn("# exit=1", joined)
        for noise in ("npm WARN", "PROMPT-MARKER", "\x1b"):
            self.assertNotIn(noise, joined)
        for s in SECRETS:
            self.assertNotIn(s, joined)
        self.assertEqual(info["failed_checks"], ["test"])
        self.assertEqual(info["stage"], "FULL")
        self.assertEqual(jobs.summarize(info, "done", 1, 100)[1], "FAILED: test (see log)")

    def test_generic_defaults_without_config_patterns(self):
        pats = config.parse_project("g", {"name": "G"}).job_patterns
        info = jobs.analyse_log("noise\n 38 passed (38)\n# exit=0 2026-12-11T10:00:00\n", pats)
        self.assertEqual(info["passed"], 38)
        self.assertEqual(jobs.summarize(info, "done", 0, None), ("passed", "PASSED · 38 passed"))

    def test_poll_with_stub_rrun(self):
        self.stubs()
        blk = jobs.JobsSource(self.project(), "worker").poll(self.now)
        self.assertEqual(blk["status"], "ok")
        by = {i["name"]: i for i in blk["items"]}
        self.assertNotIn("other-thing", by)       # other prefix
        self.assertNotIn("webapp-old-0900", by)    # finished 5 h ago
        self.assertEqual(by["webapp-cal-170916"]["result"], "failed")
        self.assertEqual(by["webapp-cal-170916"]["summary"], "FAILED: test (see log)")
        self.assertEqual(by["webapp-cal-170916"]["exit"], 1)
        self.assertEqual(by["webapp-cal-170916"]["runtime_s"], 2700)
        self.assertEqual(by["webapp-full-1805"]["state"], "running")
        self.assertEqual(by["webapp-full-1805"]["summary"], "FULL check · step typecheck · 4 min")
        self.assertEqual(by["webapp-full-1805"]["result"], "running")
        self.assertEqual(by["webapp-stopped-1"]["result"], "stopped")
        self.assertEqual(blk["items"][0]["state"], "running")

    def test_unconfigured_and_unreachable(self):
        self.assertEqual(jobs.JobsSource(config.parse_project("x", {"name": "X"}), "worker").poll()["status"], "not_configured")
        os.environ["RRUN"] = "false"
        with self.assertRaises(Unavailable):
            jobs.JobsSource(self.project(), "worker").poll()
        jobs._ls_cache["at"] = 0.0


# ---------------------------------------------------------------------------------------------------- agents
class AgentFixture(TempCase):
    """Builds fake session folders; no tests of its own."""

    def setUp(self):
        TempCase.setUp(self)
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        self.other = os.path.join(self.tmp, "elsewhere")
        os.makedirs(self.other)
        self.sessions = os.path.join(self.tmp, "sessions")
        self.n = self.now
        self.proj = config.parse_project("webapp", {"name": "Web app", "repo_path": self.repo,
                                                   "claude_session_dirs": [self.sessions],
                                                   "claude_session_allow": ["allowed-session"]})
        self.assertIsNone(self.proj.error)

    def lead(self, sid, cwd, extra_blocks=None):
        lines = [user_text(self.n - 600, cwd, "PROMPT-MARKER please do X"),
                 assistant(self.n - 500, cwd, "m1", [{"type": "text", "text": "sk-ant-FAKE0123456789abcdef TOKEN=supersecret"},
                                                    tool_use("Bash", command="export AWS_SECRET_ACCESS_KEY=abc && TOKEN=supersecret npm test")]),
                 assistant(self.n - 20, cwd, "m2", extra_blocks or [tool_use("Edit", file_path=os.path.join(self.repo, "src", "a.ts"))])]
        write_lines(os.path.join(self.sessions, sid + ".jsonl"), lines, self.n - 20)

    def sub(self, sid, name, last_age, blocks=None, finished=None, meta_age=None, cwd=None):
        cwd = cwd or self.other
        ts = self.n - last_age
        lines = [assistant(ts - 60, cwd, name + "-a", [tool_use("Read", file_path="/etc/hosts")], model_name="claude-opus-4-7"),
                 assistant(ts, cwd, name + "-b", blocks or [tool_use("Write", file_path=os.path.join(self.repo, "x.ts"))])]
        p = os.path.join(self.sessions, sid, "subagents", name + ".jsonl")
        write_lines(p, lines, ts)
        if finished is not None:
            write_meta(p[:-6] + ".meta.json", self.n - (meta_age if meta_age is not None else 0), finished,
                       desc="Builder " + name)
        else:
            write_meta(p[:-6] + ".meta.json", self.n - 1000, False, desc="Builder " + name)
        return p

    def build(self):
        self.lead("lead1", self.repo)
        self.sub("lead1", "agent-running", 60)
        self.sub("lead1", "agent-finished", 600, finished=True, meta_age=0)
        self.sub("lead1", "agent-resumed", 120, finished=True, meta_age=1200)
        self.sub("lead1", "agent-waiting", 60, blocks=[tool_use("Bash", command="sleep 900", run_in_background=True)])
        self.sub("lead1", "agent-idle", 30 * 60)
        # non-member session with a subagent: hidden
        self.lead("stranger", self.other)
        self.sub("stranger", "agent-hidden", 60)
        # member by allow-list, cwd elsewhere
        self.lead("allowed-session", self.other)

    def poll(self):
        return agents.AgentsSource(self.proj).poll(self.n)


class AgentsTests(AgentFixture):
    def test_states_and_membership(self):
        self.build()
        blk = self.poll()
        self.assertEqual(blk["status"], "ok")
        by = {i["id"]: i for i in blk["items"]}
        self.assertEqual(by["agent-running"]["state"], "running")
        self.assertEqual(by["agent-finished"]["state"], "finished")
        self.assertEqual(by["agent-resumed"]["state"], "running")
        self.assertEqual(by["agent-waiting"]["state"], "waiting")
        self.assertEqual(by["agent-idle"]["state"], "idle")
        self.assertEqual(by["lead:lead1"]["state"], "running")
        self.assertEqual(by["lead:lead1"]["kind"], "lead")
        self.assertEqual(by["lead:lead1"]["description"], "Lead session")
        self.assertIn("lead:allowed-session", by)
        self.assertNotIn("agent-hidden", by)
        self.assertNotIn("lead:stranger", by)
        self.assertEqual(by["agent-running"]["session"], "lead1")        # foreign cwd, inherited membership
        self.assertEqual(by["agent-running"]["description"], "Builder agent-running")
        self.assertEqual(by["agent-running"]["model_family"], "sonnet")
        self.assertIsNone(by["agent-finished"]["now_doing"])

    def test_now_doing_and_tokens(self):
        self.build()
        by = {i["id"]: i for i in self.poll()["items"]}
        self.assertEqual(by["lead:lead1"]["now_doing"], "Edit src/a.ts")
        self.assertEqual(by["agent-running"]["now_doing"], "Write x.ts")
        self.assertEqual(by["agent-waiting"]["now_doing"], "Bash sleep")
        t = by["lead:lead1"]["tokens"]
        self.assertEqual(t, {"input": 200, "cache_write": 2000, "cache_read": 10000, "output": 400})   # 2 messages
        self.assertEqual(by["lead:lead1"]["relative_cost"], 200 + 2000 * 1.25 + 10000 * 0.1 + 400 * 5)

    def test_incremental_read_and_resume(self):
        self.build()
        src = agents.AgentsSource(self.proj)
        first = {i["id"]: i for i in src.poll(self.n)["items"]}
        self.assertEqual(first["agent-finished"]["state"], "finished")
        path = os.path.join(self.sessions, "lead1", "subagents", "agent-finished.jsonl")
        offset = src.files[path].offset
        # a new message after the meta file's time: the agent runs again
        with open(path, "a") as f:
            f.write(assistant(self.n + 30, self.other, "agent-finished-c", [tool_use("Read", file_path="/x/y.ts")]) + "\n")
        os.utime(path, (self.n + 30, self.n + 30))
        again = {i["id"]: i for i in src.poll(self.n)["items"]}
        self.assertGreater(src.files[path].offset, offset)
        self.assertEqual(again["agent-finished"]["state"], "running")     # newer lines than meta: running again
        self.assertEqual(again["agent-finished"]["tokens"]["input"], first["agent-finished"]["tokens"]["input"] + 100)

    def test_waiting_by_tool_result_text_and_idle_not_waiting(self):
        self.lead("lead1", self.repo)
        p = self.sub("lead1", "agent-bgres", 60, blocks=[tool_use("Bash", command="npm test")])
        with open(p, "a") as f:
            f.write(tool_result(self.n - 30, self.other, "Command running in background with ID: abc123") + "\n")
        os.utime(p, (self.n - 30, self.n - 30))
        by = {i["id"]: i for i in self.poll()["items"]}
        self.assertEqual(by["agent-bgres"]["state"], "waiting")

    def test_old_sessions_are_ignored_and_missing_dir_is_unavailable(self):
        self.lead("lead1", self.repo)
        p = os.path.join(self.sessions, "lead1.jsonl")
        os.utime(p, (self.n - 48 * 3600, self.n - 48 * 3600))
        self.assertEqual(self.poll()["items"], [])
        proj = config.parse_project("p", {"name": "P", "claude_session_dirs": [os.path.join(self.tmp, "nope")]})
        self.assertEqual(agents.AgentsSource(proj).poll()["status"], "unavailable")

    def test_no_text_in_state(self):
        self.build()
        dump = json.dumps(self.poll())
        for s in SECRETS:
            self.assertNotIn(s, dump)

    def test_model_share(self):
        self.build()
        blk = self.poll()
        self.assertAlmostEqual(sum(blk["model_share_today"].values()), 1.0, places=2)
        self.assertGreater(blk["model_share_today"]["opus"], 0)
        self.assertLessEqual(len(blk["top_cost"]), 3)


# ---------------------------------------------------------------------------------------------------- other sources
    def _killed_sub(self, sid, name, extra=None):
        p = self.sub(sid, name, 30 * 60)
        kill = "Exit code 137\n[Request interrupted] SECRET-KILL-TEXT: killed while Claude Code was shutting down"
        lines = [tool_result(self.n - 29 * 60, self.other, kill)] + (extra or [])
        with open(p, "a") as f:
            f.write("\n".join(lines) + "\n")
        return p

    def test_agent_killed_by_restart_is_stopped_until_new_lines_follow(self):
        self.lead("lead1", self.repo)
        self._killed_sub("lead1", "agent-killed")
        self._killed_sub("lead1", "agent-back", [assistant(self.n - 60, self.other, "later", [tool_use("Read", file_path="/x")])])
        blk = self.poll()
        by = {i["id"]: i for i in blk["items"]}
        self.assertEqual(by["agent-killed"]["state"], "stopped")
        self.assertEqual(by["agent-killed"]["stopped_at"], agents.iso(self.n - 29 * 60))
        self.assertIsNotNone(by["agent-killed"]["now_doing"])
        self.assertNotEqual(by["agent-back"]["state"], "stopped")
        self.assertIsNone(by["agent-back"]["stopped_at"])
        self.assertNotIn("SECRET-KILL-TEXT", json.dumps(blk, default=str))

    def test_resumed_session_lists_each_subagent_once_and_hides_old_lead(self):
        self.lead("old", self.repo)
        self.lead("new", self.repo)
        for sid in ("old", "new"):
            self.sub(sid, "agent-one", 60)
            self.sub(sid, "agent-two", 60)
        self.sub("old", "agent-only-old", 60)
        old_t, new_t = self.n - 3000, self.n - 10
        os.utime(os.path.join(self.sessions, "old.jsonl"), (old_t, old_t))
        os.utime(os.path.join(self.sessions, "new.jsonl"), (new_t, new_t))
        items = self.poll()["items"]
        ids = [i["id"] for i in items]
        self.assertEqual(sorted(i for i in ids if i.startswith("agent-")), ["agent-one", "agent-only-old", "agent-two"])
        self.assertEqual([i["session"] for i in items if i["id"] == "agent-one"], ["new"])
        self.assertIn("lead:new", ids)
        self.assertNotIn("lead:old", ids)


class SourceTests(TempCase):
    def test_github(self):
        self.stubs()
        p = config.parse_project("c", {"name": "C", "github_repo": "owner/name"})
        blk = github.GithubSource(p).poll(self.now)
        by = {i["number"]: i for i in blk["items"]}
        self.assertEqual(by[112]["column"], "ready")
        self.assertEqual(by[113]["column"], "draft")
        self.assertEqual(by[113]["mergeable"], "CONFLICTING")
        self.assertEqual(by[109]["column"], "merged_today")
        self.assertEqual(by[100]["column"], "merged")
        self.assertEqual(by[99]["column"], "closed")
        self.assertNotIn("supersecret", json.dumps(blk))
        os.environ["GH"] = "false"
        with self.assertRaises(Unavailable):
            github.GithubSource(p).poll()

    def test_tickets(self):
        self.stubs()
        p = config.parse_project("c", {"name": "C", "tickets_command": [os.path.join(STUBS, "tickets"), "list", "--json"]})
        blk = tickets.TicketsSource(p).poll()
        by = {i["id"]: i for i in blk["items"]}
        self.assertEqual((by["T-1"]["ac_done"], by["T-1"]["ac_total"]), (2, 3))
        self.assertIsNone(by["T-2"]["ac_done"])
        self.assertEqual(tickets.count_ac("- [x] a\n- [ ] b\n"), (1, 2))
        self.assertEqual(tickets.count_ac("no boxes"), (None, None))
        p2 = config.parse_project("c", {"name": "C", "tickets_command": "%s list --json" % os.path.join(STUBS, "tickets")})
        self.assertEqual(p2.tickets_command[1:], ["list", "--json"])

    def test_files(self):
        d = os.path.join(self.tmp, "f")
        write(os.path.join(d, "needs.md"), read_fixture("needs_you.md"))
        write(os.path.join(d, "waves.json"), read_fixture("waves.json"))
        p = config.parse_project("c", {"name": "C", "needs_you_file": os.path.join(d, "needs.md"),
                                       "waves_file": os.path.join(d, "waves.json")})
        src = files.FilesSource(p)
        out = src.poll()
        self.assertEqual(out["needs_you"]["items"], ["Archive the 18 old tickets? (yes/no)", "Pick the colour  TOKEN=***"])
        self.assertEqual(out["waves"]["waves"][0]["packages"][0],
                         {"name": "Calendar", "phase": "consolidating", "ticket": "T-1"})
        self.assertEqual(parse_iso(out["waves"]["updated"]), parse_iso("2026-12-11T20:00:00+05:00"))
        # unchanged file is not read again; a changed file is
        self.assertIs(src.poll()["needs_you"], out["needs_you"])
        write(os.path.join(d, "needs.md"), "- [ ] new one\n")
        os.utime(os.path.join(d, "needs.md"), (self.now + 10, self.now + 10))
        self.assertEqual(src.poll()["needs_you"]["items"], ["new one"])
        os.remove(os.path.join(d, "needs.md"))
        self.assertEqual(src.poll()["needs_you"]["status"], "unavailable")

    def test_evidence_and_pr_matching(self):
        ev = os.path.join(self.tmp, "ev")
        for name, pics in (("review-pr112", 2), ("review-ready", 3), ("fidelity-d1-shared", 1), ("checks-2026", 0)):
            for i in range(pics):
                write(os.path.join(ev, name, "ready", "%03d-home-1440.png" % i), "x")
            os.makedirs(os.path.join(ev, name, "cfix"), exist_ok=True)
        write(os.path.join(ev, "review-pr112", "notes.txt"), "not a picture")
        os.utime(os.path.join(ev, "review-ready"), (self.now - 5000, self.now - 5000))
        p = config.parse_project("c", {"name": "C", "evidence_globs": [os.path.join(ev, "review-*"), os.path.join(ev, "fidelity-*")]})
        blk = evidence.EvidenceSource(p).poll(self.now)
        by = {i["name"]: i for i in blk["items"]}
        self.assertEqual(set(by), {"review-pr112", "review-ready", "fidelity-d1-shared"})
        self.assertEqual(by["review-pr112"]["pictures"], 2)
        self.assertEqual(by["review-pr112"]["subfolders"], ["cfix", "ready"])
        self.assertEqual(by["review-pr112"]["pr"], 112)
        self.assertTrue(by["review-pr112"]["link"].startswith("vscode://file/"))
        self.assertEqual(blk["items"][-1]["name"], "review-ready")   # oldest last
        prs = [{"number": 112, "state": "OPEN", "branch": "feat/d1-shared", "review": None},
               {"number": 7, "state": "OPEN", "branch": "feat/other", "review": None}]
        evidence.match_prs(blk["items"], prs)
        self.assertEqual(prs[0]["review"]["name"], "review-pr112")   # newest folder wins; also matched by number
        self.assertEqual(by["fidelity-d1-shared"]["pr"], 112)        # matched by branch name
        self.assertIsNone(prs[1]["review"])

    def test_git_worktrees(self):
        wt = os.path.join(self.tmp, "wts", "w-one")
        os.makedirs(wt)
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        for args in (["init", "-q", "-b", "feat/one"], ["commit", "-q", "--allow-empty", "-m", "hello TOKEN=supersecret"]):
            subprocess.check_call(["git", "-C", wt] + args, env=env, stdout=subprocess.DEVNULL)
        write(os.path.join(wt, "dirty.txt"), "x")
        blk = git.WorktreesSource(config.parse_project("c", {"name": "C", "worktrees_glob": os.path.join(self.tmp, "wts", "*")})).poll()
        it = blk["items"][0]
        self.assertEqual((it["name"], it["branch"], it["dirty"], it["ahead"], it["behind"]), ("w-one", "feat/one", 1, None, None))
        self.assertEqual(it["last_commit_subject"], "hello TOKEN=***")
        self.assertLess(it["last_commit_age_s"], 60)


# ---------------------------------------------------------------------------------------------------- timeouts
class TimeoutTests(TempCase):
    def test_run_cmd_timeout(self):
        t = time.time()
        with self.assertRaises(Unavailable):
            run_cmd([os.path.join(STUBS, "sleeper")], timeout=0.5)
        self.assertLess(time.time() - t, 5)

    def test_hanging_source_makes_block_unavailable(self):
        os.environ["COMMAND_CENTRE_MAX_TIMEOUT"] = "0.5"
        p = config.parse_project("c", {"name": "C", "tickets_command": [os.path.join(STUBS, "sleeper")]})
        st = model.State([p], persist=False, state_dir=self.tmp)
        src = tickets.TicketsSource(p)
        done = threading.Event()
        stop = threading.Event()
        poller = server.Poller("t", 60, lambda: st.set_block("c", "tickets", src.poll()),
                               lambda: (st.set_block("c", "tickets", {"status": "unavailable", "items": []}), done.set()), stop)
        poller.start()
        self.assertTrue(done.wait(8))
        stop.set()
        self.assertEqual(st.snapshot()["projects"][0]["tickets"], {"status": "unavailable", "items": []})


# ---------------------------------------------------------------------------------------------------- model
class ModelTests(TempCase):
    def state(self, **cfg):
        c = {"name": "C"}
        c.update(cfg)
        return model.State([config.parse_project("c", c)], state_dir=self.tmp)

    def test_machine_alerts(self):
        st = self.state()
        good = {"host": "h", "cpu_pct": 1.0, "ram_used_pct": 5.0, "ram_total_mb": "100", "ram_available_mb": "95",
                "swap_total_mb": "100", "swap_used_mb": "95", "cores": "1", "pcores": "1"}
        st.set_machines(int(self.now * 1000), dict(good), None, None)
        st.set_machines(int(self.now * 1000) + 2000, dict(good), None, None)
        ids = {a["id"]: a for a in st.snapshot()["alerts"]}
        self.assertEqual(set(ids), {"worker-unreachable", "mac-swap"})
        self.assertEqual(ids["worker-unreachable"]["level"], "critical")
        bat = {"percent": 38, "status": "Discharging", "on_charger": False}
        st.set_machines(int(self.now * 1000) + 4000, dict(good, swap_used_mb="5"), dict(good), bat)
        ids = {a["id"]: a for a in st.snapshot()["alerts"]}
        self.assertEqual(set(ids), {"worker-battery"})
        self.assertIn("38%", ids["worker-battery"]["text"])
        st.set_machines(int(self.now * 1000) + 6000, dict(good, swap_used_mb="5"), dict(good), dict(bat, percent=80))
        self.assertEqual(st.snapshot()["alerts"], [])
        self.assertTrue(any("Cleared" in e["text"] for e in st.snapshot()["timeline"]))

    def test_health_alerts_and_charge_limit(self):
        st = model.State([config.parse_project("c", {"name": "C"})], workers=["worker"], state_dir=self.tmp)
        good = {"host": "h", "cpu_pct": 1.0, "ram_used_pct": 5.0, "ram_total_mb": "100", "ram_available_mb": "95",
                "swap_total_mb": "100", "swap_used_mb": "5", "cores": "1", "pcores": "1", "disk_free_pct": "50"}
        held = {"percent": 80, "status": "Not charging", "on_charger": True}
        st.set_health({"worker": {"uptime_s": 60, "jobs": 1, "containers": 2, "io_errors": 4, "charge_limit": 90,
                                  "cleanup": "active", "root_ro": False}}, int(self.now * 1000))
        st.set_workers(int(self.now * 1000), dict(good), [("worker", dict(good), held)])
        snap = st.snapshot()
        ids = {a["id"]: a for a in snap["alerts"]}
        self.assertEqual(set(ids), {"worker-disk-errors", "worker-not-charging"})  # 80% < limit 90 - 5
        self.assertEqual(ids["worker-disk-errors"]["level"], "critical")
        self.assertEqual(snap["machines"]["workers"][0]["health"]["jobs"], 1)
        self.assertEqual(snap["machines"]["fleet"]["jobs"], 1)
        st.set_health({"worker": None}, int(self.now * 1000) + 1000)  # a failed check keeps the last good one
        st.set_workers(int(self.now * 1000) + 2000, dict(good), [("worker", dict(good), dict(held, percent=88))])
        self.assertEqual({a["id"] for a in st.snapshot()["alerts"]}, {"worker-disk-errors"})

    def test_two_workers_alerts_and_shape(self):
        st = model.State([config.parse_project("c", {"name": "C"})], workers=["worker", "worker2", "worker3"], state_dir=self.tmp)
        good = {"host": "h", "cpu_pct": 1.0, "ram_used_pct": 5.0, "ram_total_mb": "100", "ram_available_mb": "95",
                "swap_total_mb": "100", "swap_used_mb": "5", "cores": "1", "pcores": "1", "disk_free_pct": "50"}
        full = {"percent": 100, "status": "Not charging", "on_charger": True}
        for i in range(2):
            st.set_workers(int(self.now * 1000) + 2000 * i, dict(good), [
                ("worker", dict(good, disk_free_pct="12"), None), ("worker2", dict(good, disk_free_pct="8"), full),
                ("worker3", None, None)])
        snap = st.snapshot()
        ids = {a["id"]: a for a in snap["alerts"]}
        # 100% and "Not charging" is a laptop holding its charge limit, not a fault
        self.assertEqual(set(ids), {"worker-disk", "worker2-disk", "worker3-unreachable"})
        self.assertEqual((ids["worker-disk"]["level"], ids["worker2-disk"]["level"]), ("warning", "critical"))
        self.assertEqual(ids["worker2-disk"]["text"], "worker2 disk 8% free: run rrun prune --on worker2")
        self.assertEqual(ids["worker3-unreachable"]["level"], "critical")
        m = snap["machines"]
        self.assertEqual([w["name"] for w in m["workers"]], ["worker", "worker2", "worker3"])
        self.assertEqual([w["status"] for w in m["workers"]], ["ok", "ok", "unreachable"])
        self.assertEqual(m["worker"]["name"], "worker")
        self.assertEqual(m["workers"][1]["battery"]["status"], "Not charging")
        self.assertEqual(set(m["history"]["workers"]), {"worker", "worker2", "worker3"})
        self.assertEqual(len(m["history"]["workers"]["worker2"]), 2)
        self.assertEqual(m["history"]["worker"], m["history"]["workers"]["worker"])

    def test_project_alerts_events_and_counts(self):
        st = self.state()
        job_ok = {"name": "j1", "state": "running", "exit": None, "result": "running", "summary": "x", "_lines": ["l"]}
        st.set_block("c", "jobs", {"status": "ok", "items": [job_ok]}, self.now)
        job_fail = dict(job_ok, state="done", exit=1, result="failed", summary="FAILED: test (see log)")
        st.set_block("c", "jobs", {"status": "ok", "items": [job_fail]}, self.now + 10)
        pr = {"number": 5, "state": "OPEN", "draft": True, "mergeable": "MERGEABLE", "column": "draft", "branch": "b", "review": None}
        st.set_block("c", "prs", {"status": "ok", "items": [pr]}, self.now)
        st.set_block("c", "prs", {"status": "ok", "items": [dict(pr, draft=False, column="ready", mergeable="CONFLICTING")]}, self.now + 10)
        snap = st.snapshot(self.now + 20)
        p = snap["projects"][0]
        ids = {a["id"]: a for a in p["alerts"]}
        self.assertEqual(ids["job-failed:j1"]["text"], "Job j1 failed: test (see log).")
        self.assertIn("pr-conflict:5", ids)
        self.assertEqual(p["now"]["counts"], {"agents_running": 0, "agents_waiting": 0, "jobs_running": 0, "prs_ready": 1})
        texts = [e["text"] for e in snap["timeline"]]
        self.assertTrue(any("Job j1 finished" in t for t in texts))
        self.assertTrue(any("PR #5 is ready for review" in t for t in texts))
        self.assertTrue(any("PR #5 has merge conflicts" in t for t in texts))
        self.assertNotIn("_lines", json.dumps(snap))
        self.assertEqual(st.joblog("c", "j1"), ["l"])
        self.assertIsNone(st.joblog("c", "nope"))

    def test_agent_idle_alert_and_events(self):
        st = self.state()
        a = {"id": "agent-1", "state": "running", "description": "Builder", "_last": self.now}
        st.set_block("c", "agents", {"status": "ok", "items": [a]}, self.now)
        st.set_block("c", "agents", {"status": "ok", "items": [dict(a, state="idle", _last=self.now - 1200)]}, self.now)
        ids = [x["id"] for x in st.snapshot(self.now)["projects"][0]["alerts"]]
        self.assertEqual(ids, ["agent-idle:agent-1"])
        self.assertTrue(any("went idle" in e["text"] for e in st.snapshot(self.now)["timeline"]))

    def test_stopped_agent_raises_no_idle_alert_and_logs_event(self):
        st = self.state()
        a = {"id": "agent-1", "state": "running", "description": "Builder", "_last": self.now}
        st.set_block("c", "agents", {"status": "ok", "items": [a]}, self.now)
        st.set_block("c", "agents", {"status": "ok", "items": [dict(a, state="stopped", _last=self.now - 1200)]}, self.now)
        snap = st.snapshot(self.now)
        self.assertEqual(snap["projects"][0]["alerts"], [])
        self.assertTrue(any("stopped when Claude Code restarted" in e["text"] for e in snap["timeline"]))

    def test_building_and_reviews_join(self):
        st = self.state()
        st.set_block("c", "worktrees", {"status": "ok", "items": [{"name": "w1", "branch": "feat/phone", "dirty": 0, "last_commit_age_s": 600},
                                                             {"name": "w2", "branch": "feat/d1", "dirty": 2, "last_commit_age_s": 600},
                                                             {"name": "w3", "branch": "feat/old", "dirty": 0, "last_commit_age_s": 9 * 86400}]})
        pr = {"number": 112, "state": "OPEN", "draft": False, "mergeable": "MERGEABLE", "column": "ready", "branch": "feat/d1", "review": None}
        st.set_block("c", "prs", {"status": "ok", "items": [pr], "building": []})
        st.set_block("c", "reviews", {"status": "ok", "items": [{"name": "review-pr112", "age_s": 1, "pictures": 1, "subfolders": [],
                                                                  "link": "vscode://file/x", "pr": 112}]})
        p = st.snapshot()["projects"][0]
        self.assertEqual(p["prs"]["building"], [{"branch": "feat/phone", "worktree": "w1"}])
        self.assertEqual(p["prs"]["items"][0]["review"], {"name": "review-pr112", "link": "vscode://file/x"})

    def test_timeline_persists_loads_and_trims(self):
        st = self.state()
        st.event("c", "recent thing", self.now - 60)
        st.event("c", "mid thing", self.now - 3 * 3600)
        st.event("c", "ancient thing", self.now - 30 * 3600)
        st2 = self.state()
        self.assertEqual([e["text"] for e in st2.timeline], ["recent thing", "mid thing"])   # 24 h trim on load
        with open(st2.path) as f:
            self.assertEqual(len(f.readlines()), 2)
        shown = [e["text"] for e in st2.snapshot(self.now)["timeline"]]
        self.assertEqual(shown, ["recent thing"])   # only the last 2 h, newest first

    def test_snapshot_has_contract_keys(self):
        snap = self.state().snapshot()
        self.assertEqual(set(snap), {"version", "generated_at", "demo", "machines", "alerts", "projects", "timeline"})
        self.assertEqual(set(snap["machines"]), {"local", "worker", "workers", "history", "fleet"})
        p = snap["projects"][0]
        self.assertEqual({"id", "name", "github_repo", "now", "needs_you", "alerts", "agents", "jobs", "worktrees", "prs", "tickets",
                          "reviews"} - set(p), set())
        self.assertEqual(set(p["now"]), {"waves", "waves_updated", "counts", "last_update"})
        self.assertEqual(set(p["agents"]) & {"model_share_today", "top_cost"}, {"model_share_today", "top_cost"})
        self.assertIn("building", p["prs"])


# ---------------------------------------------------------------------------------------------------- server
class ServerTests(AgentFixture):
    """Starts the real server on an ephemeral port with stub commands, then checks the HTTP behaviour and privacy."""

    def setUp(self):
        AgentFixture.setUp(self)
        stub = self.stubs()
        os.environ["COMMAND_CENTRE_SSH"] = "false"
        os.environ["COMMAND_CENTRE_STATE_DIR"] = os.path.join(self.tmp, "state")
        d = os.path.join(self.tmp, "needs")
        write(os.path.join(d, "needs.md"), read_fixture("needs_you.md"))
        cfgdir = os.path.join(self.tmp, "cfg")
        jobs._ls_cache["at"] = 0.0
        write(os.path.join(cfgdir, "webapp.json"), json.dumps({
            "name": "Web app frontend", "repo_path": self.repo, "github_repo": "owner/name",
            "claude_session_dirs": [self.sessions], "session_since_hours": 12, "worker_job_prefix": "webapp-",
            "tickets_command": [os.path.join(STUBS, "tickets"), "list", "--json"],
            "needs_you_file": os.path.join(d, "needs.md"), "job_patterns": PATTERNS}))
        write(os.path.join(cfgdir, "broken.json"), "{oops")
        self.build()
        self.httpd, self.app = server.build(port=0, config_dir=cfgdir, scale=0.05, with_machines=False)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.app.start()
        self.addCleanup(self.stop)
        self.assertTrue(stub)

    def stop(self):
        self.app.shutdown()
        self.httpd.shutdown()
        self.httpd.server_close()

    def get(self, path, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path, headers={"Host": host} if host else {})
        r = c.getresponse()
        body = r.read().decode()
        c.close()
        return r.status, body

    def wait_state(self, ok):
        end = time.time() + 20
        while time.time() < end:
            s = json.loads(self.get("/api/state")[1])
            if ok(s):
                return s
            time.sleep(0.2)
        self.fail("state never became ready: %s" % [(p["id"], {k: p[k]["status"] for k in ("agents", "jobs", "prs", "tickets", "needs_you")}) for p in s["projects"]])

    def test_endpoints_privacy_and_hosts(self):
        s = self.wait_state(lambda s: all(s["projects"][1][k]["status"] == "ok" for k in ("agents", "jobs", "prs", "tickets", "needs_you")))
        self.assertEqual(self.get("/api/state")[0], 200)
        self.assertEqual(self.get("/api/state", host="evil.example")[0], 403)
        self.assertEqual(self.get("/", host="evil.example:%d" % self.port)[0], 403)
        self.assertEqual(self.get("/")[0], 200)
        self.assertEqual(self.get("/nope")[0], 404)
        code, body = self.get("/api")
        self.assertEqual(code, 200)
        self.assertEqual(set(json.loads(body)), {"local", "worker", "jobs", "jobs_at"})
        proj = {p["id"]: p for p in s["projects"]}
        self.assertEqual(proj["broken"]["status"], "unavailable")
        c = proj["webapp"]
        self.assertEqual(c["needs_you"]["items"][0], "Archive the 18 old tickets? (yes/no)")
        self.assertEqual({a["state"] for a in c["agents"]["items"]}, {"running", "waiting", "idle", "finished"})
        self.assertEqual(c["now"]["counts"]["jobs_running"], 1)
        # joblog: only the filtered, masked lines; unknown or malformed names are refused
        code, body = self.get("/api/joblog?project=webapp&job=webapp-cal-170916")
        self.assertEqual(code, 200)
        log = json.loads(body)
        self.assertEqual(log["job"], "webapp-cal-170916")
        self.assertTrue(any("FAILED" in ln for ln in log["lines"]))
        self.assertEqual(self.get("/api/joblog?project=webapp&job=other-thing")[0], 404)
        self.assertEqual(self.get("/api/joblog?project=webapp&job=..%2Fetc")[0], 400)
        self.assertEqual(self.get("/api/joblog?project=nope&job=x")[0], 404)
        # privacy: nothing from prompts, secrets or tokens anywhere
        everything = json.dumps(s) + body + self.get("/api")[1] + self.get("/api/state")[1]
        for secret in SECRETS:
            self.assertNotIn(secret, everything)
        self.assertNotIn("/Users/", json.dumps(s).replace("vscode://file/", ""))   # no absolute paths outside links
        self.assertNotIn(self.tmp, json.dumps(s).replace(self.tmp + "/ev", ""))

    def test_demo_mode(self):
        try:
            from command_centre import demo
        except ImportError:
            self.skipTest("demo module not present yet")
        s = demo.build_state(time.time())
        self.assertTrue(s["demo"])
        self.assertEqual({"version", "generated_at", "demo", "machines", "alerts", "projects", "timeline"} - set(s), set())
        p = s["projects"][0]
        self.assertEqual({a["state"] for a in p["agents"]["items"]}, {"running", "waiting", "idle", "stopped", "finished"})
        self.assertIn("failed", {j["result"] for j in p["jobs"]["items"]})
        self.assertIn("CONFLICTING", {x["mergeable"] for x in p["prs"]["items"]})
        self.assertTrue(p["needs_you"]["items"])
        self.assertTrue(p["alerts"])
        self.assertIsInstance(demo.job_log(p["id"], p["jobs"]["items"][0]["name"]), list)


if __name__ == "__main__":
    unittest.main()


class ProgramNameFirstLineTest(unittest.TestCase):
    def test_heredoc_and_multiline_scripts_use_the_first_line(self):
        from command_centre import sanitize
        self.assertEqual(sanitize.program_name("cd x && python3 - <<'EOF'\nimport os\nprint(1)\nEOF"), "python3")
        self.assertEqual(sanitize.program_name("TOKEN=abc \\\n  npm test"), "npm")


class ReviewFixTests(TempCase):
    def state(self, **cfg):
        c = {"name": "C"}
        c.update(cfg)
        return model.State([config.parse_project("c", c)], state_dir=self.tmp)

    # 1
    def test_api_jobs_has_no_commands_and_no_foreign_jobs(self):
        ls = ("webapp-x  done exit=0  TOKEN=abc npm ci && echo secret\n"
              "webapp-run  running  npm run verify\n"
              "other-thing  running  sleep 100\n")
        st = self.state(worker_job_prefix="webapp-")
        st.set_jobs_text(ls, 1000)
        out = st.api_resources()
        self.assertEqual(set(out), {"local", "worker", "jobs", "jobs_at"})
        self.assertEqual(out["jobs"], "webapp-x  done exit=0\nwebapp-run  running\n")
        for bad in ("TOKEN", "npm", "secret", "other-thing", "sleep"):
            self.assertNotIn(bad, out["jobs"])
        st2 = self.state()
        st2.set_jobs_text(ls, 1000)
        self.assertEqual(st2.api_resources()["jobs"], "webapp-x  done exit=0\nwebapp-run  running\nother-thing  running\n")
        self.assertNotIn("npm", st2.api_resources()["jobs"])

    # 2
    def test_job_stage_and_step_are_masked_and_bounded(self):
        pats = config.parse_project("x", {"name": "X", "job_patterns": {"step": [r"(?P<step>.*)"]}}).job_patterns
        info = jobs.analyse_log("TOKEN=supersecret abc\n", pats)
        self.assertEqual(info["step"], "TOKEN=*** abc")
        info["stage"] = "S" * 200
        info["step"] = "TOKEN=supersecret " + "x" * 200
        res, summary = jobs.summarize(info, "running", None, 60)
        self.assertNotIn("supersecret", summary)
        self.assertLess(len(summary), 200)
        pats2 = config.parse_project("x", {"name": "X", "job_patterns": {"stage": [r"(?P<stage>.*)"]}}).job_patterns
        self.assertEqual(jobs.analyse_log("TOKEN=supersecret\n", pats2)["stage"], "TOKEN=***")
        self.assertEqual(len(jobs.analyse_log("a" * 300 + "\n", pats2)["stage"]), 60)

    # 3
    def test_mask_absolute_paths_with_two_or_more_segments(self):
        m = sanitize.mask
        self.assertEqual(m("see /Library/x/y.py"), "see .../y.py")
        self.assertEqual(m("at /app/src/a.py:3"), "at .../a.py:3")
        self.assertEqual(m("/work/acme/t.py::t FAILED"), ".../t.py::t FAILED")
        self.assertEqual(m("https://github.com/o/r/pull/1"), "https://github.com/o/r/pull/1")
        self.assertEqual(m("src/a/b.py ./x/y ../p/q"), "src/a/b.py ./x/y ../p/q")
        self.assertEqual(m("GET /api now"), "GET /api now")
        self.assertEqual(m("see /var/log/test.log"), "see .../test.log")

    # 4
    def test_program_name_option_values(self):
        pn = sanitize.program_name
        self.assertEqual(pn("env -u NAME node a.js"), "node")
        self.assertEqual(pn("sudo -u bob psql"), "psql")
        self.assertEqual(pn("timeout 30 curl x"), "curl")
        self.assertEqual(pn("nice -n 5 make"), "make")
        self.assertEqual(pn("timeout -s KILL 30 npm test"), "npm")
        self.assertEqual(pn("xargs -I {} rm {}"), "rm")
        self.assertEqual(pn("env -i A=1 node x"), "node")

    # 8, 9
    def test_branch_matching_whole_tokens_and_link_shape(self):
        revs = [{"name": "review-install", "link": "l1", "pr": None}, {"name": "review-mod-calendar-c1", "link": "l2", "pr": None},
                {"name": "review-pr9", "link": "l3", "pr": 9}]
        prs = [{"number": 1, "state": "OPEN", "branch": "feat/all", "review": None},
               {"number": 2, "state": "OPEN", "branch": "feat/mod-calendar-c1", "review": None},
               {"number": 9, "state": "OPEN", "branch": "feat/all", "review": None}]
        evidence.match_prs(revs, prs)
        self.assertIsNone(revs[0]["pr"])
        self.assertEqual(revs[1]["pr"], 2)
        self.assertEqual(revs[2]["pr"], 9)
        ev = os.path.join(self.tmp, "ev", "review-x")
        os.makedirs(ev)
        p = config.parse_project("c", {"name": "C", "evidence_globs": [os.path.join(self.tmp, "ev", "review-*")]})
        link = evidence.EvidenceSource(p).poll(self.now)["items"][0]["link"]
        self.assertTrue(link.startswith("vscode://file/"))
        self.assertFalse(link.startswith("vscode://file//"))

    # 6
    def test_failed_polls_keep_last_good_block_then_unavailable(self):
        st = self.state()
        bad = {"name": "j1", "state": "done", "exit": 1, "result": "failed", "summary": "FAILED: t (see log)", "_lines": []}
        st.set_block("c", "jobs", {"status": "ok", "items": [bad]}, self.now)
        since = st.snapshot(self.now + 1)["projects"][0]["alerts"][0]["since"]
        for k in range(3):
            st.set_failure("c", "jobs", model.empty_block(), self.now + 10 + k)
            p = st.snapshot(self.now + 20)["projects"][0]
            self.assertEqual(p["jobs"]["status"], "ok")
            self.assertIn("stale_since", p["jobs"])
            self.assertEqual([(a["id"], a["since"]) for a in p["alerts"]], [("job-failed:j1", since)])
        self.assertFalse(any("Cleared" in e["text"] for e in st.snapshot(self.now + 20)["timeline"]))
        st.set_failure("c", "jobs", model.empty_block(), self.now + 30)
        self.assertEqual(st.snapshot(self.now + 40)["projects"][0]["jobs"]["status"], "unavailable")

    def test_diff_uses_last_good_block_after_outage(self):
        st = self.state()
        run = {"name": "j1", "state": "running", "exit": None, "result": "running", "summary": "x", "_lines": []}
        st.set_block("c", "jobs", {"status": "ok", "items": [run]}, self.now)
        for k in range(5):
            st.set_failure("c", "jobs", model.empty_block(), self.now + 10 + k)
        self.assertEqual(st.snapshot(self.now + 20)["projects"][0]["jobs"]["status"], "unavailable")
        done = dict(run, state="done", exit=0, result="passed", summary="PASSED")
        st.set_block("c", "jobs", {"status": "ok", "items": [done]}, self.now + 30)
        self.assertTrue(any("Job j1 finished: PASSED" in e["text"] for e in st.snapshot(self.now + 31)["timeline"]))


class ReviewFixAgentTests(AgentFixture):
    # 5
    def test_read_result_with_background_phrase_is_not_waiting(self):
        fx = self
        fx.lead("lead1", fx.repo)
        p = fx.sub("lead1", "agent-read", 60, blocks=[tool_use("Read", file_path="/x/y.md")])
        with open(p, "a") as f:
            f.write(tool_result(fx.n - 30, fx.other, "task is running in background somewhere", "tu_Read") + "\n")
        os.utime(p, (fx.n - 30, fx.n - 30))
        by = {i["id"]: i for i in fx.poll()["items"]}
        self.assertEqual(by["agent-read"]["state"], "running")

    # 7
    def test_agents_files_are_pruned_and_message_ids_capped(self):
        fx = self
        fx.lead("lead1", fx.repo)
        gone = fx.sub("lead1", "agent-gone", 60)
        old = fx.sub("lead1", "agent-old", 60)
        src = agents.AgentsSource(fx.proj)
        src.poll(fx.n)
        self.assertIn(gone, src.files)
        self.assertIn(old, src.files)
        os.remove(gone)
        t = fx.n - 20 * 3600
        os.utime(old, (t, t))
        src.poll(fx.n)
        self.assertNotIn(gone, src.files)
        self.assertNotIn(old, src.files)
        self.assertIn(os.path.join(fx.sessions, "lead1.jsonl"), src.files)
        old_cap = agents.MAX_MSGS
        agents.MAX_MSGS = 3
        self.addCleanup(setattr, agents, "MAX_MSGS", old_cap)
        fs = agents.FileState("/nonexistent.jsonl", [], None)
        for i in range(10):
            fs._assistant({}, {"id": "m%d" % i, "model": "claude-sonnet-4-6", "usage": {"input_tokens": 1}}, [], fx.n)
        self.assertEqual(len(fs.msgs), 3)
        self.assertEqual(fs.tokens()["input"], 10)


class MachinesLoopJobsTest(TempCase):
    def test_jobs_are_polled_when_only_a_later_worker_answers(self):
        got = threading.Event()
        orig = (machines.poll_once, jobs.ls_text)
        machines.poll_once = lambda hosts: (1, None, [("worker", None, None), ("worker2", {"cores": "4"}, None)])
        jobs.ls_text = lambda host, max_age=0: got.set() or ""
        self.addCleanup(lambda: (setattr(machines, "poll_once", orig[0]), setattr(jobs, "ls_text", orig[1])))
        app = server.App([], "worker", workers=["worker", "worker2"], state_dir=self.tmp, scale=0.05)
        t = threading.Thread(target=app._machines_loop, daemon=True)
        t.start()
        self.assertTrue(got.wait(5))
        app.stop.set()
        t.join(5)


class LoadingStateTest(unittest.TestCase):
    def test_a_block_not_read_yet_shows_loading_not_unavailable(self):
        from command_centre import model, config
        p = config.parse_project("web", {"name": "Web"})
        st = model.State([p], state_dir=tempfile.mkdtemp())
        self.assertEqual(st.snapshot()["projects"][0]["agents"]["status"], "loading")


class LsFormatTest(unittest.TestCase):
    def test_reads_machine_column_and_old_format(self):
        from command_centre.sources import jobs
        text = ("worker2  web-e2e-1  running  bash -c npm test\n"
                "worker3  UNREACHABLE\n"
                "web-old  done exit=1  npm run verify\n")
        got = [(j["machine"], j["name"], j["state"], j["exit"]) for j in jobs.parse_ls(text)]
        self.assertEqual(got, [("worker2", "web-e2e-1", "running", None), (None, "web-old", "done", 1)])
