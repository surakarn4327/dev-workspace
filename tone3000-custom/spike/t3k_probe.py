"""Throwaway probe: checks what the TONE3000 API allows for a personal (non-commercial) app.

Flow: OAuth 2.0 + PKCE with a loopback redirect, then a few read-only calls, then one model download.
Prints statuses and non-secret facts only. Tokens are kept in memory and never printed or saved.
Key comes from the T3K_PUBLISHABLE_KEY env var or spike/.env (never committed).
"""
import base64
import hashlib
import http.server
import json
import os
import secrets
import socketserver
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

HOST = "https://www.tone3000.com"
API = HOST + "/api/v1"
HERE = Path(__file__).resolve().parent


def load_key() -> str:
    key = os.environ.get("T3K_PUBLISHABLE_KEY", "").strip()
    env_file = HERE / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("T3K_PUBLISHABLE_KEY="):
                key = line.split("=", 1)[1].strip().strip('"')
    if not key.startswith("t3k_pub_"):
        sys.exit("Missing or invalid T3K_PUBLISHABLE_KEY (expected t3k_pub_...). Put it in spike/.env")
    return key


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


class Callback(http.server.BaseHTTPRequestHandler):
    result: dict = {}

    def do_GET(self):  # noqa: N802
        url = urllib.parse.urlparse(self.path)
        if url.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        Callback.result = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<h3>เชื่อมต่อแล้ว ปิดหน้านี้ได้</h3>".encode("utf-8"))

    def log_message(self, *args):
        pass


def authorize(key: str, prompt: str | None = None) -> tuple[dict, dict]:
    Callback.result = {}
    verifier, challenge = pkce_pair()
    state = secrets.token_urlsafe(16)
    server = socketserver.TCPServer(("127.0.0.1", 0), Callback)
    port = server.server_address[1]
    redirect = f"http://127.0.0.1:{port}/callback"
    threading.Thread(target=server.handle_request, daemon=True).start()
    params = {
        "client_id": key, "redirect_uri": redirect, "response_type": "code",
        "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
    }
    if prompt:
        params["prompt"] = prompt
    query = urllib.parse.urlencode(params)
    print(f"[auth] loopback redirect = {redirect}")
    print("[auth] opening your browser — approve access on tone3000.com ...")
    webbrowser.open(f"{API}/oauth/authorize?{query}")
    deadline = time.time() + 180
    while not Callback.result and time.time() < deadline:
        time.sleep(0.3)
    server.server_close()
    res = Callback.result
    if not res:
        sys.exit("[auth] timed out waiting for the browser callback")
    if res.get("state") != state:
        sys.exit("[auth] state mismatch — aborting")
    if "code" not in res:
        sys.exit(f"[auth] no code returned: {res}")
    body = urllib.parse.urlencode({
        "grant_type": "authorization_code", "code": res["code"], "code_verifier": verifier,
        "redirect_uri": redirect, "client_id": key,
    }).encode("ascii")
    req = urllib.request.Request(f"{API}/oauth/token", data=body, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            tok = json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"[auth] token exchange failed: HTTP {e.code} {e.read()[:200]!r}")
    print(f"[auth] OK — token received, expires_in={tok.get('expires_in')} s, refresh_token={'yes' if tok.get('refresh_token') else 'no'}")
    return tok, res


def call(token: str, url: str, label: str):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "tone3000-custom/0.1"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
            ms = int((time.time() - t0) * 1000)
            rl = {k: v for k, v in r.headers.items() if "ratelimit" in k.lower() or k.lower() == "retry-after"}
            print(f"[{label}] HTTP {r.status} in {ms} ms, {len(data)} bytes, content-type={r.headers.get('Content-Type')} {rl or ''}")
            return r.status, data, r.headers
    except urllib.error.HTTPError as e:
        print(f"[{label}] HTTP {e.code}: {e.read()[:240]!r}")
        return e.code, b"", e.headers


def main() -> None:
    key = load_key()
    tok, _ = authorize(key)
    access = tok["access_token"]
    out_dir = HERE / "out"
    out_dir.mkdir(exist_ok=True)

    call(access, f"{API}/user", "user")
    s_status, s_data, _ = call(access, f"{API}/tones/search?query=marshall&format=nam&architecture=2&page_size=5", "search nam a2")
    call(access, f"{API}/tones/search?query=celestion&format=ir&page_size=5", "search ir")
    t_status, t_data, _ = call(access, f"{API}/tones/trending", "trending")
    call(access, f"{API}/tones/favorited?page_size=5", "favorited")

    print("\n[burst] 10 search calls in a row to see where the limit bites")
    for i, q in enumerate(["fender", "vox", "mesa", "orange", "peavey", "marshall plexi", "boss", "ibanez", "bass", "clean"]):
        st, _, _ = call(access, f"{API}/tones/search?query={urllib.parse.quote(q)}&format=nam&architecture=2&page_size=5", f"burst {i + 1}")
        if st == 429:
            print("[burst] hit the rate limit (429) — stopping")
            break
    print()

    tone_id = None
    for status, data in ((s_status, s_data), (t_status, t_data)):
        if status == 200 and data:
            body = json.loads(data)
            items = body.get("data", body if isinstance(body, list) else [])
            if items:
                tone_id = items[0].get("id")
                print(f"[pick] tone id={tone_id} title={items[0].get('title') or items[0].get('name')!r} "
                      f"gear={items[0].get('gear')} format={items[0].get('format')} license={items[0].get('license')}")
                break
    if tone_id is None:
        sys.exit("[pick] no tone available from search or trending — see statuses above")

    m_status, m_data, _ = call(access, f"{API}/models?tone_id={tone_id}&architecture=2&page_size=100", "models")
    if m_status != 200:
        sys.exit("[models] could not list models")
    models = json.loads(m_data).get("data", [])
    print(f"[models] {len(models)} model(s)")
    for m in models[:5]:
        print(f"   - {m.get('name')!r} size={m.get('size')} arch={m.get('architecture_version')}")
    if not models:
        sys.exit("[models] none returned")

    url = models[0]["model_url"]
    parsed = urllib.parse.urlparse(url)
    if parsed.netloc != "www.tone3000.com":
        sys.exit(f"[download] refusing to send token to unexpected host {parsed.netloc}")
    d_status, d_data, d_headers = call(access, HOST + parsed.path + ("?" + parsed.query if parsed.query else ""), "download")
    if d_status == 200:
        ext = Path(parsed.path).suffix or ".bin"
        path = out_dir / f"model-{models[0].get('id')}{ext}"
        path.write_bytes(d_data)
        print(f"[download] saved {path.name}, {len(d_data)} bytes")
        try:
            doc = json.loads(d_data)
            print(f"[download] JSON .nam: version={doc.get('version')} architecture={doc.get('architecture')} "
                  f"sample_rate={doc.get('sample_rate')} metadata_keys={list((doc.get('metadata') or {}).keys())[:6]}")
        except (ValueError, UnicodeDecodeError):
            print(f"[download] binary file, first bytes: {d_data[:12]!r}")
    if "--select" in sys.argv:
        print("\n[select] opening tone3000's own picker — choose any tone in the browser")
        tok2, picked = authorize(key, prompt="select_tone")
        print(f"[select] callback returned these fields: {[k for k in picked if k not in ('code', 'state')]}")
        sel = picked.get("tone_id")
        if sel:
            call(tok2["access_token"], f"{API}/tones/{sel}?architecture=2", "selected tone")
        else:
            print("[select] no tone_id came back — the picker flow did not return a tone")

    print("\nDone. Nothing secret was printed or stored.")


if __name__ == "__main__":
    main()
