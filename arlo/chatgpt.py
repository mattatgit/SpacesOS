"""Plan-only, tool-free adapter. No credentials cross the shell IPC boundary."""

import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import secrets
import re
import subprocess
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
import uuid

AUTH = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
DIRECT = "chatgpt.tokens.use.direct"
TOKEN = AUTH + "/api/accounts/oauth/token"


class Problem(Exception):
    """Only fixed, public error messages may reach the UI."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, token=None, form=None, body=None):
    headers = {}
    data = None
    if token:
        headers["Authorization"] = "Bearer " + token
    if form:
        data = urlencode(form).encode()
    if body:
        headers["Content-Type"] = "application/json"
        headers["Accept"] = "text/event-stream"
        data = json.dumps(body).encode()
    try:
        return build_opener(NoRedirect).open(Request(url, data, headers), timeout=35)
    except HTTPError as e:
        e.close()
        raise Problem(
            {
                400: "Request declined. Check message length or reconnect ChatGPT.",
                401: "Reconnect ChatGPT to continue.",
                403: "ChatGPT plan or workspace access denied.",
                429: "ChatGPT usage limit reached. Try again later.",
            }.get(e.code, "ChatGPT unavailable. Try again later.")
        ) from None
    except OSError:
        raise Problem("Cannot reach ChatGPT. Check your network and retry.") from None


def fetch(*args, **kwargs):
    with request(*args, **kwargs) as response:
        return json.load(response)


def identity(tokens, client, nonce):
    import jwt

    token = tokens["id_token"]
    key = jwt.PyJWKClient(
        AUTH + "/.well-known/jwks.json", timeout=10
    ).get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        key.key,
        algorithms=["RS256"],
        issuer=AUTH,
        audience=client,
        options={"require": ["exp", "sub", "nonce", "iat"]},
    )
    if (
        claims["nonce"] != nonce
        or not claims["sub"]
        or claims.get("azp", client) != client
    ):
        raise Problem("Could not verify ChatGPT sign-in.")
    return claims["sub"]


def callback(query, state, previous):
    fields = parse_qs(query)
    if fields.get("state") != [state]:
        raise Problem("Sign-in could not be verified.")
    if "error" in fields:
        raise Problem("ChatGPT permission declined. Local settings remain available.")
    (client,) = fields.get("client_id", [previous])
    if (
        not client
        or client == "dynamic_agent_client"
        or (previous and previous != client)
    ):
        raise Problem("Invalid ChatGPT registration.")
    (code,) = fields["code"]
    return client, code


def authorize(host, previous):
    state, nonce, verifier = (secrets.token_urlsafe(48) for _ in range(3))
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path != "/auth/callback" or self.headers.get("Host") != address:
                self.send_error(404)
                return
            self.server.query = url.query
            self.send_response(200)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"Return to Arlo in Home to check sign-in.")

    class Listener(HTTPServer):
        query = None

        def get_request(self):
            conn, peer = super().get_request()
            conn.settimeout(3)
            return conn, peer

        def handle_error(self, *args):
            pass

    with Listener(("127.0.0.1", 0), Handler) as server:
        address = f"127.0.0.1:{server.server_port}"
        uri = "http://" + address + "/auth/callback"
        params = dict(
            client_id=previous or "dynamic_agent_client",
            ext_agent_host_id=host,
            response_type="code",
            redirect_uri=uri,
            resource=RESOURCE,
            state=state,
            nonce=nonce,
            scope="openid profile email offline_access resource.invoke " + DIRECT,
            code_challenge_method="S256",
            code_challenge=challenge,
        )
        if not previous:
            params["agent_name_hint"] = "SpacesOS Arlo"
        url = AUTH + "/api/accounts/authorize?" + urlencode(params)
        browser = subprocess.Popen(
            ["xdg-open", url],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        server.timeout = 1
        deadline = time.monotonic() + 180
        while server.query is None:
            if browser.poll() or time.monotonic() > deadline:
                raise Problem("Browser sign-in did not finish. Try again.")
            server.handle_request()
        client, code = callback(server.query, state, previous)
    tokens = fetch(
        TOKEN,
        form=dict(
            grant_type="authorization_code",
            client_id=client,
            code=code,
            code_verifier=verifier,
            redirect_uri=uri,
            resource=RESOURCE,
        ),
    )
    return client, identity(tokens, client, nonce), tokens


def save(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as f:
        try:
            json.dump(value, f)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
        except BaseException:
            os.unlink(f.name)
            raise


def grant(tokens, old=None):
    record = {**(old or {}), **tokens}
    if DIRECT not in record.get("scope", "").split():
        raise Problem("ChatGPT plan usage was not authorised.")
    if (
        not tokens.get("access_token")
        or not record.get("refresh_token")
        or record["token_type"].lower() != "bearer"
    ):
        raise Problem("Incomplete ChatGPT credentials.")
    record["expires"] = time.time() + int(tokens["expires_in"])
    return record


class Account:
    def __init__(self, directory):
        self.path = directory / "accounts"
        self.path.mkdir(mode=0o700, exist_ok=True)
        self.index = self.path / "registration.json"
        self.lock = threading.Lock()
        self.key = ""
        self.registration = {}
        if self.index.exists():
            try:
                registration = json.loads(self.index.read_text())
                key = registration["key"]
                if re.fullmatch("[0-9a-f]{64}", key):
                    self.registration = registration
                    if (self.path / key).is_file():
                        self.key = key
            except (OSError, ValueError, TypeError, KeyError):
                # A broken registration must not break offline settings.
                pass

    def connect(self, new=False, selected=""):
        host = self.path / "host"
        if not host.exists():
            save(host, uuid.uuid4().urn)
        old = {} if new else self.registration
        if not new and selected:
            if not re.fullmatch("[0-9a-f]{64}", selected):
                raise Problem("Unknown registration.")
            old = json.loads((self.path / (selected + ".json")).read_text())
            if old["key"] != selected:
                raise Problem("Unknown registration.")
        client, subject, tokens = authorize(
            json.loads(host.read_text()), old.get("client")
        )
        key = hashlib.sha256(json.dumps([client, subject]).encode()).hexdigest()
        if old and old["key"] != key:
            raise Problem("The account does not match the saved registration.")
        record = grant(tokens)
        self.registration = dict(key=key, client=client)
        save(self.path / (key + ".json"), self.registration)
        save(self.index, self.registration)
        save(self.path / key, dict(record, subject=subject, client_id=client))
        self.key = key

    def disconnect(self):
        with self.lock:
            path = self.path / self.key
            record = json.loads(path.read_text())
            path.unlink()
            self.key = ""
        endpoint = fetch(AUTH + "/.well-known/openid-configuration")[
            "revocation_endpoint"
        ]
        if not endpoint.startswith(AUTH + "/"):
            raise Problem("Disconnected locally. Check connected apps in ChatGPT.")
        with request(
            endpoint,
            form=dict(
                token=record["refresh_token"],
                token_type_hint="refresh_token",
                client_id=record["client_id"],
            ),
        ):
            pass

    def token(self, key):
        with self.lock:
            if not key or self.key != key:
                raise Problem("Reconnect the original ChatGPT account.")
            path = self.path / key
            record = json.loads(path.read_text())
            if record["expires"] < time.time() + 90:
                tokens = fetch(
                    TOKEN,
                    form=dict(
                        grant_type="refresh_token",
                        resource=RESOURCE,
                        client_id=record["client_id"],
                        refresh_token=record["refresh_token"],
                    ),
                )
                record = grant(tokens, record)
                save(path, record)
            if DIRECT not in record["scope"].split():
                raise Problem("ChatGPT plan access required.")
            return record["access_token"]

    def stream(self, key, messages, stop):
        token = self.token(key)
        catalog = fetch(RESOURCE + "/models", token)
        model = next(
            (m["slug"] for m in catalog["models"] if m["visibility"] == "list"), None
        )
        if not model:
            raise Problem("No chat model available on this plan.")
        yield "model", model
        if stop.is_set():
            return
        body = dict(model=model, input=messages, stream=True, store=False)
        with request(RESOURCE + "/responses", token, body=body) as response:
            yield from events(response, stop)


def events(response, stop):
    for line in response:
        if stop.is_set():
            return
        if not line.startswith(b"data:"):
            continue
        payload = line[5:].strip()
        if payload == b"[DONE]":
            break
        event = json.loads(payload)
        kind = event["type"]
        if kind in ("response.output_text.delta", "response.refusal.delta"):
            yield "delta", event["delta"]
        elif (
            kind == "response.completed" and event["response"]["status"] == "completed"
        ):
            return
        elif kind in ("error", "response.failed", "response.incomplete"):
            break
    raise Problem("ChatGPT did not finish the answer. Retry when ready.")
