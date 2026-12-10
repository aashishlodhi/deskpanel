import http.client
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from deskpanel import actions, config, osal, service
from deskpanel.actions import Actions, build_cmd
from deskpanel.osal.base import SYS_ACTIONS
from deskpanel.server import App, Handler, QuietServer, static_path
from deskpanel.system import State

KEY = "k" * 12


class BuildCmdTests(unittest.TestCase):
    def test_per_backend_ops(self):
        mac, lin, win = osal.backend("mac"), osal.backend("linux"), osal.backend("windows")
        self.assertEqual(build_cmd({"type": "app", "app": "Notes"}, backend=mac).argv, ["open", "-a", "Notes"])
        self.assertEqual(build_cmd({"type": "url", "url": "https://x.com", "browser": "Safari"}, backend=mac).argv,
                         ["open", "-a", "Safari", "https://x.com"])
        self.assertEqual(build_cmd({"type": "url", "url": "https://x.com"}, "Arc", backend=mac).argv,
                         ["open", "-a", "Arc", "https://x.com"])
        self.assertEqual(build_cmd({"type": "url", "url": "https://x.com"}, backend=mac).argv, ["open", "https://x.com"])
        self.assertEqual(build_cmd({"type": "osa", "osa": "beep"}, backend=mac).argv, ["osascript", "-e", "beep"])
        with mock.patch("deskpanel.osal.linux.which", lambda n: "/usr/bin/" + n if n in ("xdg-open", "firefox") else None):
            self.assertEqual(build_cmd({"type": "url", "url": "https://x.com"}, backend=lin).argv, ["xdg-open", "https://x.com"])
            self.assertEqual(build_cmd({"type": "url", "url": "https://x.com", "browser": "Firefox"}, backend=lin).argv,
                             ["/usr/bin/firefox", "https://x.com"])
        for backend in (mac, lin, win):  # AppleScript is macOS only
            if backend is not mac:
                self.assertFalse(actions.execute(build_cmd({"type": "osa", "osa": "beep"}, backend=backend))["ok"])
        self.assertIsNotNone(build_cmd({"type": "app", "app": "notepad"}, backend=win).fn)

    def test_cmd_has_no_shell(self):
        op = build_cmd({"type": "cmd", "cmd": "echo hi; rm -rf /"})
        self.assertEqual(op.argv, ["echo", "hi;", "rm", "-rf", "/"])  # one command, never a shell line
        self.assertEqual(osal.split_cmd('echo "a b" c'), ["echo", "a b", "c"])

    def test_sys_actions_exist_on_every_backend(self):
        with mock.patch("deskpanel.osal.linux.which", lambda n: "/usr/bin/" + n):
            for name in ("mac", "linux", "windows"):
                b = osal.backend(name)
                for act in SYS_ACTIONS:
                    self.assertIsNotNone(b.sys_op(act), (name, act))
                for act in ("playpause", "next", "prev"):
                    self.assertIsNotNone(b.media_op(act, "Spotify"), (name, act))
        self.assertIsNone(osal.backend("mac").media_op("playpause", None))  # nothing playing
        self.assertIsNone(osal.backend("mac").sys_op("nonsense"))

    def test_linux_sys_commands(self):
        have = {"loginctl", "systemctl", "playerctl", "pactl", "xset"}
        with mock.patch("deskpanel.osal.linux.which", lambda n: "/usr/bin/" + n if n in have else None):
            lin = osal.backend("linux")
            self.assertEqual(lin.sys_op("lock").argv, ["loginctl", "lock-session"])
            self.assertEqual(lin.sys_op("sleep").argv, ["systemctl", "suspend"])
            self.assertEqual(lin.sys_op("mute").argv, ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
            self.assertEqual(lin.media_op("prev").argv, ["playerctl", "previous"])
            self.assertEqual(lin.sys_op("screenshot").fn()["ok"], False)  # no screenshot tool: friendly error

    def test_linux_app_resolution(self):
        with mock.patch("deskpanel.osal.linux.which", lambda n: "/usr/bin/" + n if n == "konsole" else None):
            self.assertEqual(osal.backend("linux").app_op("Terminal").argv, ["/usr/bin/konsole"])
            self.assertFalse(osal.backend("linux").app_op("Nope").fn()["ok"])

    def test_windows_op_uses_shellexecute_without_cmd(self):
        calls = []
        win = osal.backend("windows")
        with mock.patch("deskpanel.osal.windows.shell_open", lambda t, p=None: calls.append((t, p)) or {"ok": True}):
            self.assertTrue(actions.execute(win.app_op("notepad"))["ok"])
            self.assertTrue(actions.execute(win.url_op("https://a.com/?x=1&y=2"))["ok"])
            self.assertTrue(actions.execute(win.url_op("https://a.com", "Chrome"))["ok"])
        self.assertEqual(calls, [("notepad", None), ("https://a.com/?x=1&y=2", None), ("chrome.exe", "https://a.com")])
        self.assertEqual(win.sys_op("sleep").argv[0], "rundll32.exe")

    def test_execute_reports_errors_without_raising(self):
        self.assertFalse(actions.execute(["definitely-not-a-command-xyz"])["ok"])
        self.assertIn("not found", actions.execute(["definitely-not-a-command-xyz"])["err"])
        self.assertTrue(actions.execute([sys.executable, "-c", "pass"])["ok"])
        self.assertFalse(actions.execute([sys.executable, "-c", "import sys; sys.exit(3)"])["ok"])
        self.assertTrue(actions.execute(osal.Op([sys.executable, "-c", "import time; time.sleep(1.5)"], detach=True))["ok"])
        self.assertFalse(actions.execute(osal.Op([sys.executable, "-c", "import sys; sys.exit(2)"], detach=True))["ok"])


class MigrationTests(unittest.TestCase):
    def test_v1_gets_groups_and_new_keys_and_keeps_custom(self):
        old = {"shortcuts": [{"label": "Terminal", "type": "app", "app": "Terminal", "icon": "\U0001F4BB"},
                             {"label": "Mine", "type": "url", "url": "https://example.com", "icon": "M"}]}
        raw, changed = config.migrate(old)
        self.assertTrue(changed)
        cfg, errs = config.clean_config(raw)
        self.assertFalse(errs, errs)
        labels = {s["label"]: s for s in cfg["shortcuts"]}
        for n in ("GitHub", "LeetCode", "LinkedIn", "X", "Substack", "Mine"):
            self.assertIn(n, labels)
        self.assertEqual(labels["Mine"]["group"], "Custom")
        self.assertEqual(labels["Terminal"]["group"], "Dev")

    def test_current_version_untouched(self):
        raw, changed = config.migrate({"version": config.CONFIG_VERSION, "shortcuts": []})
        self.assertFalse(changed)

    def test_every_starter_shortcut_is_valid(self):
        for s in config.STARTER_SHORTCUTS:
            cfg, errs = config.clean_config({"shortcuts": [dict(s)]})
            self.assertFalse(errs, (s["label"], errs))

    def test_bad_settings_are_rejected_or_defaulted(self):
        cfg, errs = config.clean_config({"settings": {"theme": "neon", "accent": "red", "focus_min": 9999}})
        self.assertTrue(errs)  # invalid input is reported, never silently stored

    def test_bad_timezone_rejected(self):
        _, errs = config.clean_config({"world": [["Nowhere", "Not/AZone"]]})
        self.assertTrue(errs)

    def test_hot_reload_picks_up_external_edit(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.json")
            st = config.ConfigStore(p)
            st.load(log=lambda *_: None)
            v0 = st.version
            with open(p) as f:
                cfg = json.load(f)
            cfg["shortcuts"].append({"label": "Hot", "type": "url", "url": "https://example.com"})
            time.sleep(0.02)
            with open(p, "w") as f:
                json.dump(cfg, f)
            os.utime(p, (time.time() + 5, time.time() + 5))
            st.reload_if_changed(lambda *_: None)
            self.assertGreater(st.version, v0)
            self.assertIn("Hot", [s["label"] for s in st.config["shortcuts"]])


class ServerSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        store = config.ConfigStore(os.path.join(cls.tmp.name, "c.json"))
        store.load(log=lambda *_: None)
        state = State()
        cls.srv = QuietServer(("127.0.0.1", 0), Handler)
        cls.port = cls.srv.server_address[1]
        cls.srv.app = App(KEY, cls.port, store, state, Actions(store, state, demo=True), demo=True)
        cls.store = store
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.tmp.cleanup()

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def test_editor_allowed_on_localhost_host(self):
        self.assertEqual(self.req("GET", "/edit?k=" + KEY)[0], 200)
        self.assertEqual(self.req("GET", "/api/admin/config?k=" + KEY)[0], 200)

    def test_editor_blocks_foreign_host_header(self):  # DNS-rebinding defence
        for h in ("evil.example.com", "192.168.1.5:8080"):
            self.assertEqual(self.req("GET", "/edit?k=" + KEY, headers={"Host": h})[0], 403, h)
            self.assertEqual(self.req("GET", "/api/admin/config?k=" + KEY, headers={"Host": h})[0], 403, h)

    def test_admin_post_needs_json_and_valid_config(self):
        self.assertEqual(self.req("POST", "/api/admin/config?k=" + KEY, body=b"{}",
                                  headers={"Content-Type": "text/plain"})[0], 415)
        bad = json.dumps({"shortcuts": [{"label": "x", "type": "url", "url": "javascript:alert(1)"}]})
        code, body = self.req("POST", "/api/admin/config?k=" + KEY, body=bad.encode(),
                              headers={"Content-Type": "application/json"})
        self.assertEqual(code, 400)
        self.assertIn("errors", json.loads(body))
        # The handler rejects from Content-Length before reading an oversized body.
        self.assertEqual(self.req("POST", "/api/admin/config?k=" + KEY,
                                  headers={"Content-Type": "application/json", "Content-Length": "300000"})[0], 400)

    def test_admin_post_roundtrip(self):
        cfg = json.loads(self.req("GET", "/api/admin/config?k=" + KEY)[1])
        for k in ("phone_urls", "starter", "demo", "app_version"):
            cfg.pop(k)
        cfg["shortcuts"].append({"label": "RoundTrip", "type": "url", "url": "https://example.com", "icon": "RT"})
        code, _ = self.req("POST", "/api/admin/config?k=" + KEY, body=json.dumps(cfg).encode(),
                           headers={"Content-Type": "application/json"})
        self.assertEqual(code, 200)
        pub = json.loads(self.req("GET", "/api/config?k=" + KEY)[1])
        self.assertIn("RoundTrip", [s["label"] for s in pub["shortcuts"]])

    def test_no_secret_leaks_in_public_assets(self):
        for p in ("/static/panel.js", "/static/panel.css", "/sw.js", "/static/editor.js"):
            code, body = self.req("GET", p)
            self.assertEqual(code, 200, p)
            self.assertNotIn(KEY.encode(), body)

    def test_static_whitelist(self):
        for name in ("../server.py", "..%2fserver.py", "server.py", "panel.js/../../config.py", "", "index.html"):
            self.assertIsNone(static_path(name), name)
        self.assertIsNotNone(static_path("panel.js"))

    def test_throttle_blocks_after_limit(self):
        app = self.srv.app
        for _ in range(15):
            app.note_fail("203.0.113.9")
        self.assertTrue(app.blocked("203.0.113.9"))
        self.assertFalse(app.blocked("203.0.113.10"))

    def test_security_headers(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request("GET", "/api/stats?k=" + KEY)
        r = c.getresponse()
        r.read()
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.getheader("Cache-Control"), "no-store")
        self.assertNotIn("Python", r.getheader("Server") or "")


class ServiceTests(unittest.TestCase):
    def test_plist_valid_with_and_without_caffeinate(self):
        for keep in (True, False):
            x = service.make_plist("/usr/bin/python3", "/tmp/work", keep, {
                "DESKPANEL_PORT": "8080", "DESKPANEL_TLS_CERT": "/home/user/cert.pem",
                "DESKPANEL_TLS_KEY": "/home/user/key.pem",
            })
            d = plistlib.loads(x if isinstance(x, bytes) else x.encode())
            self.assertEqual(d["Label"], "com.deskpanel.agent")
            self.assertTrue(d["RunAtLoad"])
            self.assertEqual(d["ProgramArguments"][-2:], ["-m", "deskpanel"])
            self.assertEqual(d["ProgramArguments"][0] == "/usr/bin/caffeinate", keep)
            self.assertEqual(d["EnvironmentVariables"]["DESKPANEL_TLS_CERT"], "/home/user/cert.pem")


class ServiceFilesTests(unittest.TestCase):
    def test_systemd_unit(self):
        u = service.make_systemd_unit("/usr/bin/python3", "/home/u/app", True, {
            "DESKPANEL_PORT": "9000", "DESKPANEL_TLS_CERT": "/home/u/cert.pem",
            "DESKPANEL_TLS_KEY": "/home/u/key.pem",
        }, which=lambda n: "/usr/bin/" + n)
        self.assertIn("ExecStart=systemd-inhibit --what=idle:sleep", u)
        self.assertIn("/usr/bin/python3 -m deskpanel", u)
        self.assertIn("WantedBy=default.target", u)
        self.assertIn('Environment="DESKPANEL_PORT=9000"', u)
        self.assertIn('Environment="DESKPANEL_TLS_KEY=/home/u/key.pem"', u)
        secure = service.make_systemd_unit("/usr/bin/python3", "/x", False, {
            "DESKPANEL_TLS_CERT": '/home/user/cert "one".pem',
        }, which=lambda n: None)
        self.assertIn('Environment="DESKPANEL_TLS_CERT=/home/user/cert \\"one\\".pem"', secure)
        plain = service.make_systemd_unit("/usr/bin/python3", "/x", False, which=lambda n: None)
        self.assertIn("ExecStart=/usr/bin/python3 -m deskpanel", plain)

    def test_windows_launcher_script(self):
        v = service.make_vbs(r"C:\Python\pythonw.exe", r"C:\Users\a b\app", True, {
            "DESKPANEL_PORT": "9000", "DESKPANEL_TLS_CERT": r"C:\Users\a b\cert.pem",
            "DESKPANEL_TLS_KEY": r"C:\Users\a b\key.pem",
        })
        self.assertIn('CreateObject("WScript.Shell")', v)
        self.assertIn(r'DESKPANEL_TLS_CERT") = "C:\Users\a b\cert.pem"', v)
        self.assertIn('PYTHONPATH") = "C:\\Users\\a b\\app"', v)
        self.assertIn('DESKPANEL_KEEP_AWAKE', v)
        self.assertIn('sh.Run """C:\\Python\\pythonw.exe"" -m deskpanel", 0, False', v)
        with self.assertRaises(ValueError):
            service.make_vbs("a\nb", "c")


class ParserTests(unittest.TestCase):
    """Parse realistic command output (the real commands only exist on their own OS)."""

    def test_mac_parsers(self):
        mac = osal.backend("mac")
        top = "Processes: 400 total\nCPU usage: 7.14% user, 5.00% sys, 87.86% idle\n"
        vm = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages active:   300000.\n"
              "Pages wired down:   100000.\nPages occupied by compressor:   50000.\n")
        pm = "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t82%; discharging; 5:10 remaining present: true\n"
        outputs = {"top": top, "vm_stat": vm, "sysctl": str(16 * 1024 ** 3), "pmset": pm}
        with mock.patch("deskpanel.osal.mac.run", lambda cmd, timeout=5: outputs.get(cmd[0], "")):
            self.assertEqual(mac.cpu(), 12.1)
            pct, used, total = mac.ram()
            self.assertEqual(total, 17.2)
            self.assertAlmostEqual(used, 7.4, places=1)
            self.assertEqual(mac.battery(), (82, False))

    def test_windows_tasklist_parser(self):
        csv_text = ('"chrome.exe","100","Console","1","1,200,000 K"\n"chrome.exe","101","Console","1","300,000 K"\n'
                    '"Code.exe","5","Console","1","500,000 K"\n')
        win = osal.backend("windows")
        with mock.patch("deskpanel.osal.windows.run", lambda cmd, timeout=5: csv_text), \
                mock.patch.object(type(win), "_meminfo", lambda self: (16 * 1024 ** 3, 8 * 1024 ** 3)):
            procs = win.procs()
        self.assertEqual([p["name"] for p in procs], ["chrome", "Code"])
        self.assertIsNone(procs[0]["cpu"])
        self.assertAlmostEqual(procs[0]["mem"], 8.9, places=1)

    def test_linux_music_parser(self):
        lin = osal.backend("linux")
        with mock.patch("deskpanel.osal.linux.which", lambda n: "/usr/bin/playerctl"), \
                mock.patch("deskpanel.osal.linux.run", lambda cmd, timeout=5: "spotify|Playing|Song|Artist\n"):
            self.assertEqual(lin.music(), {"app": "Spotify", "state": "playing", "title": "Song", "artist": "Artist"})
        with mock.patch("deskpanel.osal.linux.which", lambda n: "/usr/bin/playerctl"), \
                mock.patch("deskpanel.osal.linux.run", lambda cmd, timeout=5: "spotify|Stopped||\n"):
            self.assertIsNone(lin.music())

    def test_all_backends_load_and_have_starters_for_the_required_keys(self):
        for name in ("mac", "linux", "windows"):
            keys = config.starter_shortcuts(osal.backend(name))
            cfg, errs = config.clean_config({"shortcuts": keys})
            self.assertFalse(errs, (name, errs))
            labels = {k["label"] for k in keys}
            for need in ("GitHub", "LeetCode", "LinkedIn", "X", "Substack", "Claude", "ChatGPT", "Notes", "Lock"):
                self.assertIn(need, labels, name)


class CliTests(unittest.TestCase):
    def run_cli(self, *args, home):
        env = dict(os.environ, DESKPANEL_HOME=home)
        return subprocess.run([sys.executable, "-m", "deskpanel", *args], capture_output=True, text=True, env=env, timeout=30)

    def test_version_url_add_url_reset_doctor(self):
        with tempfile.TemporaryDirectory() as home:
            r = self.run_cli("--version", home=home)
            self.assertIn("DeskPanel", r.stdout + r.stderr)
            r = self.run_cli("--url", home=home)
            self.assertEqual(r.returncode, 0)
            self.assertIn("?k=", r.stdout)
            r = self.run_cli("--add-url", "AlgorithmXLR8", "https://example.com/x", "--icon", "AX", "--group", "Dev", home=home)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(home, "deskpanel.json")) as f:
                cfg = json.load(f)
            self.assertIn("AlgorithmXLR8", [s["label"] for s in cfg["shortcuts"]])
            r = self.run_cli("--add-url", "Evil", "javascript:alert(1)", home=home)
            self.assertNotEqual(r.returncode, 0)
            r = self.run_cli("--new-key", home=home)
            self.assertEqual(r.returncode, 0)
            r = self.run_cli("--reset-config", home=home)
            self.assertEqual(r.returncode, 0)
            self.assertTrue(os.path.exists(os.path.join(home, "deskpanel.json.bak")))
            r = self.run_cli("--doctor", home=home)
            self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
