import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from deskpanel import config
from deskpanel.actions import Actions
from deskpanel.server import App, Handler, QuietServer, listen_host, make_tls_context, phone_urls
from deskpanel.system import State

KEY = "abc123abc123"


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        store = config.ConfigStore(os.path.join(cls.tmp.name, "c.json"))
        store.load(log=lambda *_: None)
        state = State()
        state.update(cpu=10.0, ram=20.0)
        cls.srv = QuietServer(("127.0.0.1", 0), Handler)
        port = cls.srv.server_address[1]
        cls.srv.app = App(KEY, port, store, state, Actions(store, state, demo=True), demo=True)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % port

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.tmp.cleanup()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_requires_key(self):
        self.assertIn(self.get("/api/stats")[0], (401, 403))
        self.assertIn(self.get("/api/stats?k=wrong")[0], (401, 403))
        self.assertEqual(self.get("/api/stats?k=" + KEY)[0], 200)

    def test_index_and_static(self):
        code, body = self.get("/?k=" + KEY)
        self.assertEqual(code, 200)
        self.assertIn(KEY.encode(), body)
        self.assertEqual(self.get("/static/panel.js")[0], 200)
        self.assertEqual(self.get("/static/../server.py")[0], 404)
        self.assertEqual(self.get("/static/%2e%2e/server.py")[0], 404)

    def test_config_has_shortcuts_without_commands(self):
        code, body = self.get("/api/config?k=" + KEY)
        cfg = json.loads(body)
        self.assertEqual(code, 200)
        self.assertTrue(cfg["shortcuts"])
        self.assertNotIn("cmd", body.decode())

    def test_run_unknown_and_demo(self):
        def post(path):
            req = urllib.request.Request(self.base + path, method="POST")
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        self.assertEqual(post("/api/run/nope?k=" + KEY)[0], 404)
        sid = json.loads(self.get("/api/config?k=" + KEY)[1])["shortcuts"][0]["id"]
        code, body = post("/api/run/%s?k=%s" % (sid, KEY))
        self.assertEqual((code, body.get("demo")), (200, True))

    def test_manifest_and_icon(self):
        self.assertEqual(self.get("/manifest.webmanifest?k=" + KEY)[0], 200)
        code, png = self.get("/icon-192.png?k=" + KEY)
        self.assertEqual((code, png[:4]), (200, b"\x89PNG"))

    def test_phone_urls_are_never_plain_http(self):
        self.assertEqual(phone_urls(KEY, 8080), [])
        self.assertEqual(phone_urls(KEY, 8080, secure=True), [])
        urls = phone_urls(KEY, 8080, secure=True, lan_access=True)
        self.assertEqual(len(urls), 2)
        self.assertTrue(all(url.startswith("https://") for url in urls))

    def test_listener_requires_tls_outside_loopback(self):
        self.assertEqual(listen_host(None), "127.0.0.1")
        self.assertEqual(listen_host(None, tls_enabled=True), "0.0.0.0")
        self.assertEqual(listen_host("localhost"), "localhost")
        with self.assertRaisesRegex(ValueError, "requires TLS"):
            listen_host("0.0.0.0")
        with self.assertRaisesRegex(ValueError, "requires TLS"):
            listen_host("192.168.1.5")

    def test_tls_certificate_and_key_must_be_supplied_together(self):
        self.assertIsNone(make_tls_context(None, None))
        with self.assertRaisesRegex(ValueError, "Both --tls-cert and --tls-key"):
            make_tls_context("certificate.pem", None)


if __name__ == "__main__":
    unittest.main()
