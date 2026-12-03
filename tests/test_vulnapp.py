"""Exercise the lab app: one test per seeded weakness."""

import base64
import json
import unittest
import urllib.error
import urllib.request

from tests.fixtures.vulnapp_server import running_app


def b64url(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


class LabAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._context = running_app()
        cls.base = cls._context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls._context.__exit__(None, None, None)

    def request(self, path, method="GET", body=None, headers=None):
        request = urllib.request.Request(
            self.base + path, data=body, headers=headers or {}, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, dict(response.headers.items()), response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            payload = error.read().decode("utf-8", "replace")
            headers_out = dict(error.headers.items()) if error.headers else {}
            error.close()
            return error.code, headers_out, payload

    def post_json(self, path, payload):
        body = json.dumps(payload).encode("utf-8")
        return self.request(path, "POST", body, {"Content-Type": "application/json"})

    # -- the app should work at all --------------------------------------
    def test_product_page(self):
        status, _, body = self.request("/product?id=1")
        self.assertEqual(status, 200)
        self.assertIn("Range sensor", body)

    # -- seeded weaknesses -------------------------------------------------
    def test_sql_injection(self):
        status, _, body = self.request("/product?id=1%27")
        self.assertEqual(status, 500)
        self.assertIn("unrecognized token", body)

    def test_reflected_xss(self):
        status, _, body = self.request("/search?q=%3Csvg%2Fonload%3Dalert(1)%3E")
        self.assertEqual(status, 200)
        self.assertIn("<svg/onload=alert(1)>", body)

    def test_path_traversal(self):
        status, _, body = self.request("/download?file=%2Fetc%2Fpasswd")
        self.assertEqual(status, 200)
        self.assertIn("root:", body)

    def test_command_injection(self):
        status, _, body = self.post_json("/api/ping", {"host": "127.0.0.1; id"})
        self.assertEqual(status, 200)
        self.assertIn("uid=", json.loads(body)["output"])

    def test_admin_requires_auth(self):
        status, headers, _ = self.request("/admin")
        self.assertEqual(status, 401)
        self.assertIn("Basic", headers.get("WWW-Authenticate", ""))

    def test_default_credentials(self):
        token = base64.b64encode(b"admin:admin").decode("ascii")
        status, _, _ = self.request("/admin", headers={"Authorization": "Basic " + token})
        self.assertEqual(status, 200)

    def test_idor_between_users(self):
        _, _, first = self.request("/api/users/1")
        _, _, second = self.request("/api/users/2")
        self.assertNotEqual(json.loads(first)["email"], json.loads(second)["email"])

    def test_jwt_alg_none(self):
        _, _, body = self.request("/api/token")
        header, payload, _ = json.loads(body)["token"].split(".")
        forged = "%s.%s." % (b64url(b'{"alg":"none","typ":"JWT"}'), payload)
        status, _, body = self.request("/api/profile", headers={"Authorization": "Bearer " + forged})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["user"]["user"], "admin")

    # -- weak defaults the lab is supposed to keep ------------------------
    def test_session_cookie_has_no_httponly(self):
        _, headers, _ = self.request("/")
        cookie = headers.get("Set-Cookie", "")
        self.assertIn("session=", cookie)
        self.assertNotIn("HttpOnly", cookie)

    def test_security_headers_missing(self):
        _, headers, _ = self.request("/")
        self.assertNotIn("Content-Security-Policy", headers)
        self.assertNotIn("X-Frame-Options", headers)


if __name__ == "__main__":
    unittest.main()
