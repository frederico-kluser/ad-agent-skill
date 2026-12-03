"""Testes do cliente OpenRouter (sem rede externa: transporte falso + um servidor HTTP local)."""

import base64
import json
import os
import struct
import sys
import tempfile
import threading
import unittest
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlib import openrouter as orr  # noqa: E402
from adlib.errors import AdError  # noqa: E402

KEY = ("sk-or-" + "v1-" + "0123456789abcdef" * 2)


def png(w=1, h=1):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\x00\x00\x00" * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def ok_body(data=None, media="image/png", cost=0.04, n=1):
    data = data or png()
    items = [{"b64_json": base64.b64encode(data).decode(), "media_type": media} for _ in range(n)]
    return json.dumps({"created": 1, "data": items, "usage": {"cost": cost}}).encode()


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, dict(headers), body))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


MODELS = json.dumps({"data": [{"id": "google/gemini-3.1-flash-image", "supported_parameters": ["aspect_ratio", "n", "resolution"]},
                              {"id": "old/model", "supported_parameters": {"n": {}}}]}).encode()


class KeyTests(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(orr.mask_key(None), "(ausente)")
        self.assertEqual(orr.mask_key(KEY), "sk-or-v1-…cdef")
        self.assertNotIn("0123456789", orr.mask_key(KEY))
        self.assertEqual(orr.mask_key("short"), "****")

    def test_env_dotenv_secrets(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as home:
            self.assertEqual(orr.load_api_key({}, cwd=d, home=home), (None, "ausente"))
            self.assertEqual(orr.load_api_key({"OPENROUTER_API_KEY": KEY}, cwd=d, home=home), (KEY, "env"))
            Path(d, ".env").write_text("# x\nOTHER=1\nOPENROUTER_API_KEY='%s' # nota\n" % KEY, encoding="utf-8")
            self.assertEqual(orr.load_api_key({}, cwd=d, home=home), (KEY, ".env"))
            os.remove(Path(d, ".env"))
            Path(home, ".secrets").write_text('export OPENROUTER_API_KEY="%s"\n' % KEY, encoding="utf-8")
            self.assertEqual(orr.load_api_key({}, cwd=d, home=home), (KEY, "~/.secrets"))
            self.assertEqual(orr.load_api_key({}, search_files=False, cwd=d, home=home), (None, "ausente"))


class BuildTests(unittest.TestCase):
    def test_omits_none_and_n1(self):
        b = orr.build_request("um card", "google/gemini-3.1-flash-image", aspect_ratio="4:5")
        self.assertEqual(b, {"model": "google/gemini-3.1-flash-image", "prompt": "um card", "aspect_ratio": "4:5"})
        self.assertEqual(orr.build_request("x", "a/b", n=2)["n"], 2)

    def test_validation(self):
        for kw in ({"prompt": ""}, {"model": "semautor"}, {"n": 9}, {"aspect_ratio": "wide"}, {"resolution": "8K"}, {"output_format": "bmp"}):
            args = dict(prompt="p", model="a/b")
            args.update(kw)
            with self.assertRaises(AdError):
                orr.build_request(args.pop("prompt"), args.pop("model"), **args)

    def test_params_supported(self):
        b = orr.build_request("p", "a/b", resolution="1K", quality="high")
        self.assertEqual(orr.check_params_supported(b, ["aspect_ratio", "resolution"]), ["quality"])


class GenerateTests(unittest.TestCase):
    def run_gen(self, responses, **kw):
        t = FakeTransport(responses)
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "img.png")
            kw.setdefault("sleep", lambda s: None)
            res = orr.generate_image("card", "google/gemini-3.1-flash-image", out, key=KEY, transport=t, **kw)
            sizes = {f["path"]: os.path.getsize(f["path"]) for f in res["files"]}
        return res, t, sizes

    def test_success_and_cost(self):
        res, t, sizes = self.run_gen([(200, {}, MODELS), (200, {}, ok_body())], aspect_ratio="4:5")
        self.assertTrue(res["ok"])
        self.assertEqual(res["cost"], 0.04)
        self.assertEqual(res["files"][0]["media_type"], "image/png")
        self.assertEqual((res["files"][0]["width"], res["files"][0]["height"]), (1, 1))
        post = t.calls[1]
        self.assertEqual(post[0], "POST")
        self.assertTrue(post[1].endswith("/images"))
        self.assertEqual(json.loads(post[3])["aspect_ratio"], "4:5")
        self.assertEqual(post[2]["Authorization"], "Bearer " + KEY)

    def test_n2_files(self):
        res, _t, sizes = self.run_gen([(200, {}, MODELS), (200, {}, ok_body(n=2))], n=2)
        names = sorted(os.path.basename(p) for p in sizes)
        self.assertEqual(names, ["img-1.png", "img-2.png"])

    def test_extension_follows_real_format(self):
        jpg = b"\xff\xd8\xff\xe0" + b"0" * 20
        res, _t, sizes = self.run_gen([(200, {}, MODELS), (200, {}, ok_body(jpg, "image/jpeg"))])
        self.assertTrue(res["files"][0]["path"].endswith(".jpg"))
        self.assertTrue(any("extensão" in n for n in res["notes"]))

    def test_media_type_missing_and_mismatch(self):
        body = json.dumps({"data": [{"b64_json": base64.b64encode(png()).decode()}]}).encode()
        res, _t, _s = self.run_gen([(200, {}, MODELS), (200, {}, body)])
        self.assertEqual(res["files"][0]["media_type"], "image/png")
        with self.assertRaises(AdError):
            self.run_gen([(200, {}, MODELS), (200, {}, ok_body(png(), "image/jpeg"))])
        with self.assertRaises(AdError):
            self.run_gen([(200, {}, MODELS), (200, {}, ok_body(b"nao e imagem"))])

    def test_unsupported_param_blocked_before_spending(self):
        t = FakeTransport([(200, {}, MODELS)])
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(AdError) as cm:
                orr.generate_image("p", "old/model", os.path.join(d, "a.png"), key=KEY, transport=t, resolution="1K", sleep=lambda s: None)
        self.assertIn("resolution", cm.exception.message)
        self.assertEqual(len(t.calls), 1)  # só o catálogo, nenhum POST

    def test_unknown_model(self):
        t = FakeTransport([(200, {}, MODELS)])
        with tempfile.TemporaryDirectory() as d, self.assertRaises(AdError):
            orr.generate_image("p", "x/y", os.path.join(d, "a.png"), key=KEY, transport=t)

    def test_overwrite_checked_before_request(self):
        t = FakeTransport([])
        with tempfile.TemporaryDirectory() as d:
            Path(d, "img.png").write_bytes(b"x")
            with self.assertRaises(AdError):
                orr.generate_image("p", "google/gemini-3.1-flash-image", os.path.join(d, "img.png"), key=KEY, transport=t)
        self.assertEqual(t.calls, [])

    def test_errors_without_retry(self):
        for status, frag in ((401, "chave"), (402, "saldo"), (400, "inválida"), (404, "não encontrado")):
            t = FakeTransport([(200, {}, MODELS), (status, {}, json.dumps({"error": {"message": "falhou"}}).encode())])
            with tempfile.TemporaryDirectory() as d, self.assertRaises(AdError) as cm:
                orr.generate_image("p", "google/gemini-3.1-flash-image", os.path.join(d, "a.png"), key=KEY, transport=t, sleep=lambda s: None)
            self.assertIn(frag, cm.exception.message)
            self.assertEqual(len(t.calls), 2, status)

    def test_retry_after_then_ok(self):
        slept = []
        res, t, _s = self.run_gen([(200, {}, MODELS), (429, {"retry-after": "1"}, b"{}"), (503, {}, b"{}"), (200, {}, ok_body())], sleep=slept.append)
        self.assertEqual(res["attempts"], 3)
        self.assertEqual(slept, [1.0, 2.0])

    def test_retries_exhausted(self):
        t = FakeTransport([(200, {}, MODELS)] + [(503, {}, b"{}")] * 4)
        with tempfile.TemporaryDirectory() as d, self.assertRaises(AdError):
            orr.generate_image("p", "google/gemini-3.1-flash-image", os.path.join(d, "a.png"), key=KEY, transport=t, sleep=lambda s: None)
        self.assertEqual(len(t.calls), 5)  # catálogo + 1 + 3 tentativas

    def test_url_response_downloaded_without_auth(self):
        body = json.dumps({"data": [{"url": "https://cdn.example/x.png"}]}).encode()
        res, t, _s = self.run_gen([(200, {}, MODELS), (200, {}, body), (200, {}, png())], response_format="url")
        self.assertEqual(res["files"][0]["media_type"], "image/png")
        self.assertNotIn("Authorization", t.calls[2][2])

    def test_dry_run_masks_key_and_needs_no_network(self):
        t = FakeTransport([])
        r = orr.generate_image("p", "a/b", "out.png", key=KEY, dry_run=True, transport=t)
        self.assertTrue(r["dry_run"])
        self.assertNotIn(KEY, json.dumps(r))
        self.assertEqual(t.calls, [])
        r2 = orr.generate_image("p", "a/b", "out.png", dry_run=True)
        self.assertIn("sem chave", r2["headers"]["Authorization"])

    def test_missing_key_message(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as d, mock.patch.object(orr, "load_api_key", return_value=(None, "ausente")), self.assertRaises(AdError) as cm:
            orr.generate_image("p", "a/b", os.path.join(d, "a.png"), key=None, transport=FakeTransport([]), validate_params=False)
        self.assertIn("OPENROUTER_API_KEY", cm.exception.message)


class CatalogAndAccountTests(unittest.TestCase):
    def test_list_normalizes_list_and_dict(self):
        rows = orr.list_image_models(transport=FakeTransport([(200, {}, MODELS)]))
        self.assertEqual([r["id"] for r in rows], ["google/gemini-3.1-flash-image", "old/model"])
        self.assertEqual(rows[1]["supported_parameters"], ["n"])

    def test_list_http_error(self):
        with self.assertRaises(AdError):
            orr.list_image_models(transport=FakeTransport([(500, {}, b"{}")]))

    def test_account_status(self):
        body = json.dumps({"data": {"label": "k", "limit": 5, "limit_remaining": 0.5, "usage": 4.5, "is_free_tier": False}}).encode()
        st = orr.account_status(KEY, transport=FakeTransport([(200, {}, body)]))
        self.assertIs(st["enough_for_images"], False)
        self.assertNotIn(KEY, json.dumps(st))
        body2 = json.dumps({"data": {"limit_remaining": None}}).encode()
        self.assertIsNone(orr.account_status(KEY, transport=FakeTransport([(200, {}, body2)]))["enough_for_images"])

    def test_explain_http_error_unsupported_param(self):
        e = orr.explain_http_error(400, json.dumps({"error": {"message": "No provider for m supports the requested parameter(s): resolution"}}).encode(), "m")
        self.assertIn("não aceita", e.message)


class LocalServerTests(unittest.TestCase):
    """Ponta a ponta com o transporte padrão (urllib) contra um servidor HTTP local."""

    @classmethod
    def setUpClass(cls):
        cls.seen = {}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path.endswith("/images/models"):
                    self._send(200, MODELS)
                else:
                    self._send(404, b"{}")

            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0"))
                cls.seen["body"] = json.loads(self.rfile.read(n))
                cls.seen["auth"] = self.headers.get("Authorization")
                self._send(200, ok_body())

            def _send(self, code, data):
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}/api/v1"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            res = orr.generate_image("card", "google/gemini-3.1-flash-image", os.path.join(d, "o.png"), key=KEY, base_url=self.base, aspect_ratio="4:5")
            self.assertTrue(os.path.isfile(res["files"][0]["path"]))
        self.assertEqual(self.seen["auth"], "Bearer " + KEY)
        self.assertEqual(self.seen["body"]["aspect_ratio"], "4:5")

    def test_network_error_has_no_key(self):
        with self.assertRaises(AdError) as cm:
            orr.default_transport("GET", "http://127.0.0.1:1/x", {"Authorization": "Bearer " + KEY}, None, 1.0)
        self.assertNotIn(KEY, cm.exception.format())


if __name__ == "__main__":
    unittest.main()

