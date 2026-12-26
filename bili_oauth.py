"""Bilibili web authorization. Never request browser cookies or persist bearer tokens."""
import hashlib
import hmac
import http.client
import json
import os
import secrets
import time
from urllib.parse import urlencode

CLIENT = os.getenv("QIU_BILI_CLIENT_ID", "").strip()
SECRET = os.getenv("QIU_BILI_CLIENT_SECRET", "").strip()


def fetch(host, path, headers, method="GET"):
    conn = http.client.HTTPSConnection(host, timeout=7)
    try:
        conn.request(method, path, headers=headers)
        res = conn.getresponse()
        if res.status != 200:
            raise ValueError("upstream refused request")
        reply = json.loads(res.read(65536))
        if reply["code"] != 0:
            raise ValueError("authorization failed")
        return reply["data"]
    finally:
        conn.close()


def identity(code):
    params = urlencode(dict(client_id=CLIENT, client_secret=SECRET,
                            grant_type="authorization_code", code=code))
    token = fetch("api.bilibili.com", "/x/account-oauth2/v1/token?" + params,
                  {"Content-Type": "application/x-www-form-urlencoded"}, "POST")["access_token"]
    if not token:
        raise ValueError("missing token")
    headers = {
        "x-bili-accesskeyid": CLIENT,
        "x-bili-content-md5": hashlib.md5(b"", usedforsecurity=False).hexdigest(),
        "x-bili-signature-method": "HMAC-SHA256",
        "x-bili-signature-nonce": secrets.token_hex(16),
        "x-bili-signature-version": "2.0",
        "x-bili-timestamp": str(int(time.time())),
    }
    canonical = "\n".join(k + ":" + headers[k] for k in sorted(headers))
    signature = hmac.new(SECRET.encode(), canonical.encode(), "sha256").hexdigest()
    headers.update({"Authorization": signature, "Access-Token": token,
                    "Content-Type": "application/json", "Accept": "application/json"})
    data = fetch("member.bilibili.com", "/arcopen/fn/user/account/info", headers)
    oid = data["openid"]
    if not isinstance(oid, str) or not oid or len(oid) > 256:
        raise ValueError("missing openid")
    return hashlib.sha256((CLIENT + ":" + oid).encode()).hexdigest(), str(data["name"])[:80]


def authorize(state, callback, mobile):
    args = dict(client_id=CLIENT, state=state, gourl=callback)
    if mobile:
        args.update(navhide=1, callback="skip")
    route = "h5/account-h5" if mobile else "pc/account-pc"
    return f"https://account.bilibili.com/{route}/auth/oauth?" + urlencode(args)


def qr_image(url):
    import base64
    import io
    import qrcode

    qr = qrcode.QRCode(box_size=6, border=4)
    qr.add_data(url)
    buf = io.BytesIO()
    qr.make_image(fill_color="#162f51", back_color="white").save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
