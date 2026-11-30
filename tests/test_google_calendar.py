from __future__ import annotations

import datetime as dt
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import Mock, patch

import bot
import gcal_bridge
import google_calendar as gc
import nl_engine


def config(granted=True):
    cfg = {"owner_id": 12, "bot_token": "100:fixture", "google_oauth_client": {"id": "sample", "secret": "fixture"}}
    if granted:
        cfg["google_oauth_grant"] = {"owner": 12, "bot": "100", "refresh_token": "fixture"}
    return cfg


class CalendarOAuthTests(unittest.TestCase):
    def test_import_accepts_only_desktop_credentials(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "client.json"
            path.write_text('{"web":{}}')
            with self.assertRaises(gc.CalendarConnectionError):
                gc.import_desktop_client(path)
            path.write_text('{"installed":{"client_id":"test.apps.googleusercontent.com","client_secret":"GOCSPX-test"}}')
            cfg = config()
            with patch.object(gc, "edit_config", side_effect=lambda action: action(cfg)):
                gc.import_desktop_client(path)
            self.assertNotIn("google_oauth_grant", cfg)
            self.assertTrue(gc.client_ready(cfg))

    def test_shared_client_does_not_fall_back_to_another_accounts_grant(self):
        cfg = {"owner_id": 12, "bot_token": "100:example"}
        shared = {"id": "shared-1", "secret": "dummy-value"}
        with patch.object(gc, "shared_client", return_value=shared):
            self.assertTrue(gc.client_ready(cfg))
            self.assertFalse(gc.authorized(cfg))
            grant = {"owner": 12, "bot": "100", "refresh_token": "fixture", "client_id": "shared-1"}
            cfg["google_oauth_grant"] = grant
            self.assertTrue(gc.authorized(cfg))
            self.assertFalse(gc.authorized(dict(cfg, owner_id=32)))
            grant["client_id"] = "different-client"
            self.assertFalse(gc.authorized(cfg))
            grant.pop("client_id")
            self.assertFalse(gc.authorized(cfg))
            cfg["google_oauth_client"] = {"id": "personal", "secret": "fixture"}
            self.assertTrue(gc.authorized(cfg))

    def test_grant_is_bound_to_paired_owner_and_bot(self):
        cfg = config()
        self.assertTrue(gc.authorized(cfg))
        self.assertFalse(gc.authorized(dict(cfg, owner_id=13)))
        self.assertFalse(gc.authorized(dict(cfg, bot_token="101:fixture")))

    def test_link_and_callback_validate_state_and_only_grant_once(self):
        cfg = config(False)
        callback = Mock()
        with patch.object(gc, "read_config", return_value=cfg), patch.object(gc, "edit_config", side_effect=lambda action: action(cfg)), patch.object(gc, "ThreadingHTTPServer") as server_type, patch.object(gc.threading, "Thread"), patch.object(gc, "_token", return_value={"access_token": "test-access", "refresh_token": "test-refresh", "scope": gc.SCOPE}) as token, patch.object(gc, "_calendar_request", return_value={"timeZone": "Asia/Ho_Chi_Minh"}):
            server_type.return_value.server_port = 35473
            try:
                with self.assertRaises(gc.CalendarConnectionError):
                    gc.begin_authorization(callback, owner_id=13)
                link = gc.begin_authorization(callback, owner_id=12)
                query = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query)
                self.assertEqual(query["code_challenge_method"], ["S256"])
                self.assertEqual(query["access_type"], ["offline"])
                self.assertEqual(query["scope"], [gc.SCOPE])
                self.assertEqual(query["redirect_uri"], ["http://127.0.0.1:35473/oauth/calendar"])
                handler_type = server_type.call_args.args[1]
                handler = object.__new__(handler_type)
                handler.headers = {"Host": "127.0.0.1:35473"}
                handler.respond = Mock()
                handler.path = "/oauth/calendar?state=wrong&code=one"
                handler.do_GET()
                handler.respond.assert_called_with(400, "Yêu cầu đăng nhập không hợp lệ.")
                token.assert_not_called()
                handler.path = "/oauth/calendar?" + urllib.parse.urlencode({"state": query["state"][0], "code": "one"})
                handler.do_GET()
                self.assertTrue(gc.authorized(cfg))
                self.assertTrue(token.call_args.kwargs["code_verifier"])
                handler.do_GET()
                handler.respond.assert_called_with(410, "Liên kết đã được sử dụng.")
                token.assert_called_once()
                callback.assert_called_once()
            finally:
                gc._active = False

    def test_list_follows_pages_and_uses_calendar_api(self):
        def api(_cfg, query):
            if query.get("pageToken"):
                return {"items": [{"summary": "Hai"}]}
            return {"items": [{"summary": "Một"}], "nextPageToken": "page-2"}
        with patch.object(gc, "_events", side_effect=api) as call:
            events = gc.list_events(config(), "2026-12-01T00:00:00+07:00", "2027-01-01T00:00:00+07:00")
        self.assertEqual([event["summary"] for event in events], ["Một", "Hai"])
        self.assertEqual(call.call_count, 2)

    def test_note_writes_directly_before_mac_or_webhook(self):
        cfg = config()
        event = {"id": "event-example", "htmlLink": "https://calendar.google.com/calendar/event?eid=example"}
        with patch.object(gcal_bridge, "read_config", return_value=cfg), patch.object(gc, "_events", return_value=event) as api, patch.object(gcal_bridge, "_mac_calendar") as mac:
            res = gcal_bridge.create_google_calendar_event("Quay", dt.date(2026, 12, 5), dt.date(2026, 12, 5))
        self.assertEqual(res["method"], "google_oauth")
        self.assertEqual(api.call_args.args[2]["end"], {"date": "2026-12-06"})
        self.assertEqual(res["event_url"], event["htmlLink"])
        mac.assert_not_called()

    def test_unconfigured_status_is_reported_without_asking_gemini(self):
        status = {"oauth_granted": False, "oauth_configured": False, "has_webhook": False, "macos_calendar": None, "legacy_webhook": False}
        client = Mock()
        msg = {"chat": {"id": 12, "type": "private"}, "from": {"id": 12}, "text": "có đang kết nối với lịch Google của tôi không?"}
        with patch.object(gcal_bridge, "get_calendar_sync_status", return_value=status), patch.object(nl_engine, "ask_gemini") as ai:
            bot.handle_message(client, config(False), msg)
            ai.assert_not_called()
            self.assertIn("Chưa kết nối trực tiếp", client.send_message.call_args.args[1])
            with patch.object(gcal_bridge, "list_events", return_value=[]), patch.object(nl_engine, "_load_local_calendar_events", return_value=[]):
                self.assertIn("Đang xem lịch cục bộ", nl_engine._try_calendar_query("check lịch 5/12")["reply"])

    def test_telegram_connect_is_owner_only_and_returns_link(self):
        message = {"chat": {"id": 12, "type": "private"}, "from": {"id": 12}, "text": "/gcal connect"}
        client = Mock()
        with patch.object(gc, "begin_authorization", return_value="https://accounts.google.com/example") as auth:
            bot.handle_message(client, config(False), message)
            self.assertEqual(auth.call_args.kwargs["owner_id"], 12)
            markup = client.send_message.call_args.kwargs["reply_markup"]
            self.assertEqual(markup["inline_keyboard"][0][0]["url"], "https://accounts.google.com/example")
            message["chat"] = {"id": -5, "type": "group"}
            bot.handle_message(client, config(False), message)
            auth.assert_called_once()
