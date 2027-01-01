"""No real identity, Drive files or AI calls are used."""
import os
import secrets
import time
import unittest
import json
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest

from account_keys import AccountError, configuration, connect, DISCOVERY, FILES, UPLOAD, SCOPE


class User(dict):
    @property
    def tokens(self):
        return self["tokens"]


def identity(name):
    return User(is_logged_in=True, email=f"{name}@example.com", email_verified=True,
                sub=name, iss="https://accounts.google.com", aud="fake-client",
                exp=int(time.time()) + 3600, tokens={"access": f"test-{name}"})


class FakeDrive:
    def __init__(self):
        self.files = {}
        self.counter = 0
        self.disabled = False

    def __call__(self, method, url, *, headers, params, content, **kwargs):
        assert not kwargs["follow_redirects"]
        owner = headers["Authorization"].split()[1]
        assert owner.startswith("test-")
        if self.disabled:
            return httpx.Response(403, text="not for display")
        records = self.files.setdefault(owner, {})
        if method == "GET" and url == FILES:
            assert params["spaces"] == "appDataFolder"
            rows = [{"id": i} for i, (name, _) in records.items() if f"'{name}'" in params["q"]]
            return httpx.Response(200, json={"files": rows})
        if method == "POST" and url == UPLOAD:
            assert params["uploadType"] == "multipart"
            boundary = headers["Content-Type"].split("boundary=")[1].encode()
            _, meta, data, end = content.split(b"--" + boundary)
            assert end == b"--\r\n"
            info = json.loads(meta.split(b"\r\n\r\n", 1)[1])
            assert info["parents"] == ["appDataFolder"]
            self.counter += 1
            i = str(self.counter)
            records[i] = info["name"], data.split(b"\r\n\r\n", 1)[1][:-2]
            return httpx.Response(200, json={"id": i})
        i = url.rsplit("/", 1)[1]
        name, data = records[i]
        if method == "GET" and url == f"{FILES}/{i}":
            assert params == {"alt": "media"}
            return httpx.Response(200, content=data)
        if method == "PATCH" and url == f"{UPLOAD}/{i}":
            assert params["uploadType"] == "media"
            records[i] = name, content
            return httpx.Response(200, json={"id": i})
        if method == "DELETE" and url == f"{FILES}/{i}":
            del records[i]
            return httpx.Response(204)
        raise AssertionError("Unexpected request")


@patch.dict(os.environ, VIDMIND_PROVIDER="Groq", GROQ_API_KEY="")
class GoogleKeyTests(unittest.TestCase):
    def setUp(self):
        self.auth = dict(client_id="fake-client", client_secret="placeholder",
                         cookie_secret=secrets.token_hex(32), expose_tokens=["access"],
                         server_metadata_url=DISCOVERY, redirect_uri="http://localhost:8501/oauth2callback",
                         client_kwargs={"scope": f"openid email {SCOPE}"})
        self.vault = dict(encryption_key=secrets.token_hex(32))
        self.config = configuration(self.auth, self.vault)
        self.drive = FakeDrive()
        http = patch("httpx.request", side_effect=self.drive)
        http.start()
        self.addCleanup(http.stop)

    def app(self, name=None):
        app = AppTest.from_file("app.py", default_timeout=30)
        app.secrets["auth"] = self.auth
        app.secrets["vidmind"] = self.vault
        app.user = identity(name) if name else {"is_logged_in": False}
        app.run()
        self.assertFalse(app.exception, app.exception)
        return app

    def click(self, app, name):
        next(b for b in app.button if b.label == name).click().run()
        self.assertFalse(app.exception, app.exception)

    def test_verify_identity(self):
        self.assertIsNone(configuration({}, {}))
        self.assertIsNone(connect(self.config, {"is_logged_in": False}))
        for change in [dict(sub=""), dict(email_verified=False), dict(aud="other"),
                       dict(iss="other"), dict(exp=0), dict(tokens={})]:
            user = identity("a")
            user.update(change)
            with self.assertRaises(AccountError):
                connect(self.config, user)
        with self.assertRaises(AccountError):
            configuration(self.auth, {"encryption_key":"abc"})

    def test_encryption_binding_and_corruption(self):
        first = connect(self.config, identity("first"))
        first.save("Groq", "synthetic-key")
        name, blob = self.drive.files["test-first"]["1"]
        self.assertNotIn(b"synthetic-key", blob)
        self.assertNotIn(b"test-first", blob)
        self.assertNotIn("test-first", repr(first))
        self.drive.files["test-second"] = {"1": (name, blob)}
        with self.assertRaises(AccountError):
            connect(self.config, identity("second")).load("Groq")
        self.drive.files["test-first"]["2"] = ("vidmind-openai.v1", blob)
        with self.assertRaises(AccountError):
            first.load("OpenAI")
        self.drive.files["test-first"]["1"] = (name, blob[:-1])
        with self.assertRaises(AccountError):
            first.load("Groq")

    def test_guest_does_not_persist(self):
        app = self.app()
        self.assertIn("Sign in with Google", [b.label for b in app.button])
        self.assertNotIn("Save to Google account", [b.label for b in app.button])
        app.text_input(key="secret_Groq").set_value("temporary")
        self.click(app, "Use for this session")
        self.assertTrue(app.toggle[0].value)
        self.assertTrue(self.app().toggle[0].disabled)
        self.assertEqual(self.drive.files, {})

    def test_save_refresh_update_forget(self):
        a = self.app("a")
        a.text_input(key="secret_Groq").set_value("synthetic-key")
        self.click(a, "Save to Google account")
        self.assertTrue(any("saved to your Google account" in x.value for x in a.success))
        self.assertTrue(self.app("b").toggle[0].disabled)
        fresh = self.app("a")
        self.assertTrue(fresh.toggle[0].value)
        self.assertEqual(fresh.text_input(key="secret_Groq").value, "")
        with patch("providers.Tutor.complete", autospec=True, return_value="OK") as complete:
            self.click(fresh, "Test connection")
            self.assertEqual(complete.call_args.args[0].key, "synthetic-key")
        fresh.text_input(key="secret_Groq").set_value("replacement")
        self.click(fresh, "Update Google account key")
        self.assertEqual(connect(self.config, identity("a")).load("Groq"), "replacement")
        self.assertEqual(len(self.drive.files["test-a"]), 1)
        self.click(fresh, "Forget saved key")
        self.assertTrue(self.app("a").toggle[0].disabled)

    def test_unreadable_key_can_be_removed(self):
        first = connect(self.config, identity("a"))
        first.save("Groq", "synthetic")
        name, blob = self.drive.files["test-a"]["1"]
        self.drive.files["test-a"]["1"] = (name, blob[:-1])
        a = self.app("a")
        self.assertTrue(a.toggle[0].disabled)
        self.assertTrue(any("cannot be decrypted" in x.value for x in a.warning))
        self.assertNotIn("Save to Google account", [b.label for b in a.button])
        self.click(a, "Forget saved key")
        self.assertEqual(first.load("Groq"), "")
        self.assertIn("Save to Google account", [b.label for b in a.button])

    def test_provider_and_session_isolation(self):
        first = connect(self.config, identity("a"))
        first.save("Groq", "original")
        a = self.app("a")
        a.text_input(key="secret_Groq").set_value("override")
        self.click(a, "Use for this session")
        self.assertEqual(first.load("Groq"), "original")
        a.selectbox(key="provider").set_value("OpenAI").run()
        self.assertTrue(a.toggle[0].disabled)
        a.selectbox(key="provider").set_value("Groq").run()
        self.click(a, "Clear session key")
        self.assertTrue(a.toggle[0].value)
        a.user = identity("b")
        a.run()
        self.assertFalse(a.exception, a.exception)
        self.assertTrue(a.toggle[0].disabled)

    def test_deny_wrong_configuration_or_write(self):
        a = self.app("a")
        self.drive.disabled = True
        a.text_input(key="secret_Groq").set_value("not-saved")
        self.click(a, "Save to Google account")
        self.assertTrue(a.error)
        self.assertTrue(a.toggle[0].disabled)
        self.assertNotIn("not for display", str(a.error))
        self.assertNotIn("not-saved", str(a.error))
        self.assertNotIn("Save to Google account", [b.label for b in self.app("a").button])
