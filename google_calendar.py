"""Google Calendar authorization for a bot running on a user's own computer."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from runtime import SOURCE_DIR, edit_config, open_https, read_config

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"
SESSION_SECONDS = 300
SHARED_CLIENT_FILENAME = "google_oauth_desktop.json"
SHARED_CLIENT_PATH = SOURCE_DIR / SHARED_CLIENT_FILENAME
_session_lock = threading.Lock()
_active = False
_access_lock = threading.Lock()
_access_cache = None


class CalendarConnectionError(ValueError):
    """Safe to display to the owner."""


def _binding(cfg: dict) -> tuple[int | None, str]:
    token = cfg.get("bot_token") or ""
    return cfg.get("owner_id"), token.partition(":")[0]


def parse_desktop_client(raw: bytes | str) -> dict:
    try:
        if len(raw) > 65536:
            raise ValueError
        client = json.loads(raw)["installed"]
        client_id, secret = client["client_id"], client["client_secret"]
        if not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", client_id) or not re.fullmatch(r"[\w-]{8,256}", secret):
            raise ValueError
    except (KeyError, AttributeError, TypeError, ValueError):
        raise CalendarConnectionError("Cần JSON OAuth Client loại Desktop app tải từ Google Cloud.") from None
    return {"id": client_id, "secret": secret}


def shared_client() -> dict:
    try:
        with SHARED_CLIENT_PATH.open("rb") as stream:
            return parse_desktop_client(stream.read(65537))
    except (CalendarConnectionError, OSError):
        return {}


def _personal_client(cfg: dict) -> dict:
    client = cfg.get("google_oauth_client")
    return client if isinstance(client, dict) and client.get("id") and client.get("secret") else {}


def _effective_client(cfg: dict) -> dict:
    return _personal_client(cfg) or shared_client()


def client_ready(cfg: dict) -> bool:
    return bool(_effective_client(cfg))


def authorized(cfg: dict) -> bool:
    grant = cfg.get("google_oauth_grant") or {}
    owner, bot_id = _binding(cfg)
    client = _effective_client(cfg)
    grant_client = grant.get("client_id")
    # Older releases only stored personal clients. Keep their existing consent.
    if not grant_client and _personal_client(cfg):
        grant_client = client.get("id")
    return bool(client and owner and bot_id and grant_client == client["id"]
                and grant.get("owner") == owner and grant.get("bot") == bot_id and grant.get("refresh_token"))


def import_desktop_client(path: Path) -> None:
    try:
        with path.open("rb") as stream:
            credentials = parse_desktop_client(stream.read(65537))
    except OSError:
        raise CalendarConnectionError("Chưa đọc được file OAuth Desktop JSON đã chọn.") from None

    def apply(cfg):
        if cfg.get("google_oauth_client") != credentials:
            cfg.pop("google_oauth_grant", None)
        cfg["google_oauth_client"] = credentials

    edit_config(apply)


def _request(url: str, *, form: dict | None = None, access: str = "", payload: dict | None = None) -> dict:
    headers = {"Accept": "application/json"}
    data = None
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urllib.parse.urlencode(form).encode()
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode()
    if access:
        headers["Authorization"] = f"Bearer {access}"
    req = urllib.request.Request(url, data=data, headers=headers)
    with open_https(req, timeout=12) as response:
        result = json.loads(response.read(2 * 1024 * 1024))
    if not isinstance(result, dict):
        raise CalendarConnectionError("Google Calendar trả về dữ liệu không hợp lệ.")
    return result


def _token(client: dict, **fields) -> dict:
    try:
        return _request(TOKEN_URL, form=dict(fields, client_id=client["id"], client_secret=client["secret"]))
    except urllib.error.HTTPError as exc:
        with exc:
            try:
                error = json.loads(exc.read(32768)).get("error")
            except (ValueError, OSError):
                error = None
        if error == "invalid_grant":
            raise CalendarConnectionError("Quyền Google hết hạn hoặc đã bị thu hồi. Dùng /gcal để đăng nhập lại.") from None
        if error in ("invalid_client", "unauthorized_client"):
            raise CalendarConnectionError("Google từ chối OAuth Client. Kiểm tra file Desktop JSON và cấu hình Google Cloud.") from None
        raise CalendarConnectionError("Chưa đổi được mã đăng nhập Google. Hãy mở lại /gcal và thử lại.") from None
    except (OSError, ValueError):
        raise CalendarConnectionError("Chưa kết nối được dịch vụ đăng nhập Google.") from None


def _check_token(token: dict, require_refresh: bool = False) -> str:
    access = token.get("access_token")
    if not isinstance(access, str) or not access:
        raise CalendarConnectionError("Google chưa cấp access token cho lịch.")
    if require_refresh and not token.get("refresh_token"):
        raise CalendarConnectionError("Google chưa cấp quyền dùng lịch khi bạn vắng mặt. Hãy đăng nhập và cấp quyền lại.")
    scopes = token.get("scope")
    if scopes and SCOPE not in scopes.split():
        raise CalendarConnectionError("Bạn chưa cấp quyền đọc và ghi lịch Google.")
    return access


def _calendar_request(access: str, query: dict, payload: dict | None = None) -> dict:
    url = EVENTS_URL + "?" + urllib.parse.urlencode(query)
    try:
        return _request(url, access=access, payload=payload)
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 401:
            raise
        if exc.code == 403:
            msg = "Google Calendar từ chối quyền. Kiểm tra Calendar API và quyền đã cấp, rồi thử /gcal."
        elif exc.code == 429:
            msg = "Google Calendar đang giới hạn lượt gọi. Hãy thử lại sau."
        else:
            msg = "Google Calendar chưa xác nhận thao tác."
        raise CalendarConnectionError(msg) from None
    except (OSError, ValueError):
        raise CalendarConnectionError("Chưa nhận được kết quả từ Google Calendar.") from None


def _access(cfg: dict, *, force: bool = False) -> str:
    global _access_cache
    if not authorized(cfg):
        raise CalendarConnectionError("Chưa kết nối Google Calendar. Dùng /gcal để đăng nhập.")
    client = _effective_client(cfg)
    refresh = cfg["google_oauth_grant"]["refresh_token"]
    identity = (client["id"], refresh)
    with _access_lock:
        if not force and _access_cache and _access_cache[0] == identity and time.monotonic() < _access_cache[2]:
            return _access_cache[1]
        token = _token(client, grant_type="refresh_token", refresh_token=refresh)
        access = _check_token(token)
        _access_cache = (identity, access, time.monotonic() + max(0, int(token.get("expires_in", 3600)) - 60))
        return access


def _events(cfg: dict, query: dict, payload: dict | None = None) -> dict:
    if not authorized(cfg):
        raise CalendarConnectionError("Chưa kết nối Google Calendar. Dùng /gcal để đăng nhập.")
    try:
        return _calendar_request(_access(cfg), query, payload)
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise
    # A 401 explicitly rejected the request. Retry once with a newly minted token.
    try:
        return _calendar_request(_access(cfg, force=True), query, payload)
    except urllib.error.HTTPError:
        raise CalendarConnectionError("Google không còn chấp nhận quyền đã cấp. Dùng /gcal để đăng nhập lại.") from None


def probe(cfg: dict) -> None:
    _events(cfg, {"maxResults": 1, "fields": "timeZone"})


def list_events(cfg: dict, start: str, end: str) -> list[dict]:
    query = {
        "singleEvents": "true", "orderBy": "startTime", "showDeleted": "false",
        "timeMin": start, "timeMax": end, "maxResults": 250,
        "fields": "nextPageToken,items(summary,start,end,status,htmlLink)",
    }
    events = []
    for _ in range(10):
        page = _events(cfg, query)
        items = page.get("items", [])
        if not isinstance(items, list):
            raise CalendarConnectionError("Dữ liệu sự kiện Google không hợp lệ.")
        events.extend(items)
        if not page.get("nextPageToken"):
            return events
        query["pageToken"] = page["nextPageToken"]
    raise CalendarConnectionError("Có quá nhiều sự kiện trong khoảng này. Hãy chọn khoảng ngắn hơn.")


def create_event(cfg: dict, summary: str, start: str, end: str) -> dict:
    result = _events(cfg, {"fields": "id,htmlLink"}, {
        "summary": summary, "start": {"date": start}, "end": {"date": end},
    })
    if not result.get("id"):
        raise CalendarConnectionError("Google chưa xác nhận đã lưu sự kiện. Hãy kiểm tra lịch trước khi gửi lại.")
    return result


def _authorization_url(client_id: str, redirect: str, state: str, verifier: str) -> str:
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code",
        "scope": SCOPE, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        "access_type": "offline", "prompt": "consent select_account",
    })


def begin_authorization(on_result, *, owner_id: int | None = None) -> str:
    """Return a one-use URL and complete consent on the local loopback in the background."""
    global _active
    cfg = read_config()
    binding = _binding(cfg)
    if owner_id is not None and owner_id != binding[0]:
        raise CalendarConnectionError("Quyền chủ bot đã thay đổi.")
    if not binding[0] or not binding[1]:
        raise CalendarConnectionError("Hãy ghép cặp chủ bot Telegram trước.")
    client = _effective_client(cfg)
    if not client:
        raise CalendarConnectionError("Bản cài này chưa có OAuth Client chung. Dùng bản GitHub đã tích hợp, hoặc nhập OAuth Desktop JSON riêng trong MediaTeleBot.")
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    done = threading.Event()
    consumed = threading.Lock()
    reported = threading.Lock()

    def finish(message):
        if reported.acquire(blocking=False):
            done.set()
            try:
                on_result(message)
            except Exception:
                pass

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(5)
            super().setup()

        def log_message(self, *args):
            pass

        def respond(self, code: int, message: str):
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(message.encode())

        def do_GET(self):
            parts = urllib.parse.urlsplit(self.path)
            params = urllib.parse.parse_qs(parts.query)
            actual = params.get("state", [""])[0]
            if (self.headers.get("Host") != f"127.0.0.1:{server.server_port}" or parts.path != "/oauth/calendar"
                    or not actual.isascii() or not hmac.compare_digest(actual, state)):
                self.respond(400, "Yêu cầu đăng nhập không hợp lệ.")
                return
            if not consumed.acquire(blocking=False):
                self.respond(410, "Liên kết đã được sử dụng.")
                return
            try:
                if time.monotonic() >= deadline:
                    raise CalendarConnectionError("Liên kết Google Calendar đã hết hạn.")
                code = params.get("code", [""])[0]
                if not code:
                    raise CalendarConnectionError("Bạn chưa cấp quyền Google Calendar.")
                token = _token(client, grant_type="authorization_code", code=code, redirect_uri=redirect, code_verifier=verifier)
                access = _check_token(token, require_refresh=True)
                try:
                    _calendar_request(access, {"maxResults": 1, "fields": "timeZone"})
                except urllib.error.HTTPError:
                    raise CalendarConnectionError("Google Calendar chưa chấp nhận quyền vừa cấp.") from None

                def save(current):
                    if _binding(current) != binding or _effective_client(current) != client or done.is_set() or time.monotonic() >= deadline:
                        raise CalendarConnectionError("Phiên đăng nhập đã hết hạn hoặc cấu hình đã thay đổi.")
                    current["google_oauth_grant"] = {
                        "refresh_token": token["refresh_token"], "owner": binding[0], "bot": binding[1],
                        "client_id": client["id"],
                    }

                edit_config(save)
                message = "Đã kết nối trực tiếp lịch Google chính. Bạn có thể quay lại Telegram để ghi hoặc xem lịch."
                status = 200
            except (CalendarConnectionError, OSError, ValueError) as exc:
                message = str(exc) if isinstance(exc, CalendarConnectionError) else "Chưa lưu được kết nối Google Calendar."
                status = 400
            try:
                self.respond(status, message)
            finally:
                finish(message)

    with _session_lock:
        if _active:
            raise CalendarConnectionError("Đang có một phiên đăng nhập Google. Dùng liên kết vừa gửi hoặc đợi tối đa 5 phút.")
        try:
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        except OSError:
            raise CalendarConnectionError("Chưa mở được cổng đăng nhập trên máy đang chạy bot.") from None
        _active = True

    redirect = f"http://127.0.0.1:{server.server_port}/oauth/calendar"
    deadline = time.monotonic() + SESSION_SECONDS

    def wait_for_browser():
        global _active
        try:
            server.timeout = 0.5
            while not done.is_set() and time.monotonic() < deadline:
                server.handle_request()
            if not done.is_set():
                finish("Liên kết Google Calendar đã hết hạn. Dùng /gcal để lấy liên kết mới.")
        finally:
            server.server_close()
            with _session_lock:
                _active = False

    threading.Thread(target=wait_for_browser, name="google-calendar-consent", daemon=True).start()
    return _authorization_url(client["id"], redirect, state, verifier)
