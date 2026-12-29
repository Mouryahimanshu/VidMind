"""Offline caption import and recovery tests, using synthetic responses."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from streamlit.testing.v1 import AppTest
from youtube_transcript_api import IpBlocked, RequestBlocked, TranscriptsDisabled

from engine import CaptionError, caption_rows, fetch, passages, video_id

VID = "4U1aaTW8rzE"
URL = f"https://www.youtube.com/watch?v={VID}&t=1s"
TRACKS = "youtube_transcript_api.YouTubeTranscriptApi.list"
SETTINGS = dict(SUPADATA_API_KEY="", VIDMIND_PROVIDER="Groq", GROQ_API_KEY="")
SRT = "1\r\n00:00:12,500 --> 00:00:13,500\r\nHello\r\nworld\r\n\r\n2\n00:01:00,000 --> 00:01:02,000\nनमस्ते"


@patch.dict(os.environ, SETTINGS)
class CaptionTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(video_id(URL), VID)
        self.assertEqual(caption_rows(SRT, 'test.srt'), [(12.5, "Hello world"), (60, "नमस्ते")])
        vtt = "\ufeffWEBVTT\n\ncue1\n00:02.000 --> 00:04.123 align:start\n<b>AI</b> &amp; ML"
        self.assertEqual(caption_rows(vtt), [(2, 'AI & ML')])
        self.assertEqual(caption_rows("0:15\nहिन्दी\n[1:02:03] Example"), [(15, "हिन्दी"), (3723, "Example")])
        self.assertEqual(caption_rows("Ordinary text"), [(None, "Ordinary text")])
        for text, name in [("", ""), ("junk", "x.srt"), ("a" * 400001, ""), ("\x00data", "")]:
            with self.assertRaises(ValueError):
                caption_rows(text, name)

    def test_preamble_preserves_first_link(self):
        docs = passages(caption_rows("Introduction\n0:04\nFirst topic"))
        self.assertEqual(docs, [(None,"Introduction"),(4,"First topic")])

    @patch("httpx.get")
    @patch(TRACKS)
    def test_direct_success_and_block(self, tracks, get):
        track = Mock(language_code="hi", language="Hindi")
        track.fetch.return_value = [SimpleNamespace(start=2.3, text="पाठ")]
        tracks.return_value = [track]
        self.assertEqual(fetch(VID, "hi"), ("Hindi", [(2.3, "पाठ")]))
        track.fetch.side_effect = RequestBlocked(VID)
        with self.assertRaisesRegex(CaptionError, "blocked"):
            fetch(VID, "hi")
        tracks.side_effect = IpBlocked(VID)
        with self.assertRaisesRegex(CaptionError, "blocked"):
            fetch(VID, "hi")
        get.assert_not_called()

    @patch.dict(os.environ, SUPADATA_API_KEY="fake-test-key")
    @patch("httpx.get")
    @patch(TRACKS)
    def test_optional_service(self, tracks, get):
        tracks.return_value = []
        with self.assertRaisesRegex(CaptionError, "No caption"):
            fetch(VID, "hi")
        tracks.side_effect = TranscriptsDisabled(VID)
        with self.assertRaisesRegex(CaptionError, "no accessible"):
            fetch(VID, "hi")
        get.assert_not_called()
        tracks.side_effect = RequestBlocked(VID)
        get.return_value = httpx.Response(200, json={"lang":"hi","content":[{"offset":5200,"text":"पाठ"}]})
        self.assertEqual(fetch(VID, "hi"), ("hi · Supadata", [(5.2, "पाठ")]))
        params = get.call_args.kwargs["params"]
        self.assertEqual(params["mode"], "native")
        self.assertEqual(params["url"], URL.split("&")[0])
        self.assertNotIn("fake-test-key", str(params))
        for status in (200, 202, 206, 401, 429, 503):
            get.return_value = httpx.Response(status, text="fake-test-key")
            with self.assertRaises(CaptionError) as error:
                fetch(VID, "en")
            self.assertNotIn("fake-test-key", str(error.exception))
        get.side_effect = httpx.ReadTimeout("fake-test-key")
        with self.assertRaisesRegex(CaptionError, "backup service"):
            fetch(VID, "en")

    def click(self, app, label):
        next(b for b in app.button if b.label == label).click().run()
        self.assertFalse(app.exception, app.exception)

    def blocked_app(self):
        app = AppTest.from_file("app.py", default_timeout=20).run()
        next(w for w in app.text_input if w.label == "Video URL or ID").set_value(URL)
        self.click(app, "Fetch video and transcript")
        self.assertTrue(any("blocked" in item.value for item in app.warning))
        return app

    @patch(TRACKS, side_effect=RequestBlocked(VID))
    def test_paste_after_block_and_chat(self, tracks):
        app = self.blocked_app()
        app.text_area(key="text_" + VID).set_value("0:04\nMachine learning\n1:03\nGradient descent").run()
        self.click(app, "Use these captions")
        self.assertEqual(app.session_state["vid"], VID)
        self.assertEqual(app.session_state["index"].docs, [(4,"Machine learning"),(63,"Gradient descent")])
        self.assertNotIn("caption_issue", app.session_state)
        app.chat_input[0].set_value("gradient").run()
        self.assertEqual(app.session_state["turns"][0]["hits"][0], 1)
        self.click(app, "Fetch video and transcript")
        self.assertEqual(app.session_state["index"].docs[0][0], 4)
        self.assertEqual(len(app.session_state["turns"]), 1)
        app.text_area(key="text_" + VID).set_value("Plain transcript without timestamps").run()
        self.click(app, "Use these captions")
        self.assertEqual(app.session_state["index"].docs[0][0], None)
        self.assertEqual(tracks.call_count, 2)

    @unittest.skipUnless(hasattr(AppTest, "file_uploader"), "Streamlit AppTest lacks file uploads")
    @patch(TRACKS, side_effect=IpBlocked(VID))
    def test_upload_after_block(self, tracks):
        app = self.blocked_app()
        app.file_uploader[0].upload("lecture.srt", SRT.encode(), "text/plain").run()
        self.click(app, "Use these captions")
        self.assertEqual(app.session_state["index"].docs, [(12.5, "Hello world"), (60, "नमस्ते")])
        self.assertEqual(tracks.call_count, 1)

    @patch(TRACKS, side_effect=RequestBlocked(VID))
    def test_research_block(self, tracks):
        app = AppTest.from_file("app.py", default_timeout=20).run()
        next(w for w in app.selectbox if w.label == "Workspace").set_value("Research studio").run()
        next(w for w in app.text_input if w.label == "Video link or ID").set_value(URL)
        self.click(app, "Add to collection")
        self.assertTrue(any("blocked" in item.value for item in app.warning))
        self.assertEqual(app.session_state["collection"], [])
