"""B 站扫码登录（后端代理）。

- 二维码由 B 站 passport 接口生成，服务端转成 SVG 给前端
- 登录凭据只存在用户浏览器里：打包成 base64 JSON 写进本站 HttpOnly cookie `bili_auth`
- 服务器不落库、不记录 cookie 值；每次请求靠浏览器带来的 cookie 去问 B 站

挂载方式（app.py 末尾，和 fox_ai / direct_messages 同一个风格）：

    from bili_login import register as register_bili_login
    register_bili_login(app)
"""
import base64
import io
import json
import urllib.parse
import urllib.request

from flask import jsonify, request

BILI_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
PASSPORT = "https://passport.bilibili.com/x/passport-login/web/qrcode"
NAV_API = "https://api.bilibili.com/x/web-interface/nav"

COOKIE_NAME = "bili_auth"
COOKIE_MAX_AGE = 180 * 86400  # B 站 SESSDATA 常见有效期约半年
# 只留这几个有用的字段，其它 Set-Cookie 不存
KEEP_KEYS = ("SESSDATA", "bili_jct", "DedeUserID", "DedeUserID__ckMd5", "sid", "buvid3")


def _get(url, cookie=None, timeout=15):
    """发一个 GET 到 B 站，返回 (response, body)。"""
    headers = {
        "User-Agent": BILI_UA,
        "Referer": "https://www.bilibili.com/",
        "Origin": "https://www.bilibili.com",
        "Accept": "application/json, text/plain, */*",
    }
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r, r.read()


def _pack(jar):
    raw = json.dumps(jar, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unpack(value):
    try:
        pad = "=" * (-len(value) % 4)
        return json.loads(base64.urlsafe_b64decode(value + pad).decode("utf-8"))
    except Exception:
        return {}


def _browser_jar():
    """从浏览器带来的 cookie 里解出 B 站凭据（没有就返回 {}）。"""
    raw = request.cookies.get(COOKIE_NAME)
    if not raw:
        return {}
    jar = _unpack(raw)
    if not isinstance(jar, dict):
        return {}
    return {k: v for k, v in jar.items() if k in KEEP_KEYS and isinstance(v, str) and v}


def _cookie_header(jar):
    return "; ".join("%s=%s" % (k, jar[k]) for k in KEEP_KEYS if jar.get(k))


def cookie_header_from_request():
    """给别的模块用：拿当前浏览器 cookie 拼成 B 站 Cookie 头；没有返回 None。"""
    jar = _browser_jar()
    return _cookie_header(jar) or None


def _qr_svg(text):
    """把二维码内容画成 SVG 字符串（前端直接 innerHTML）。"""
    import qrcode
    import qrcode.image.svg

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    svg = buf.getvalue().decode("utf-8")
    # 去掉 xml 声明，剩下的 <svg> 可以直接放进 HTML
    if svg.startswith("<?xml"):
        svg = svg.split("?>", 1)[1].lstrip()
    return svg


def register(app):
    @app.post("/api/bili/qrcode")
    def bili_qrcode_generate():
        """生成一张新的登录二维码。"""
        try:
            _, body = _get(PASSPORT + "/generate")
            data = json.loads(body.decode("utf-8"))
        except Exception:
            app.logger.warning("B 站二维码接口请求失败", exc_info=True)
            return jsonify(ok=False, msg="请求 B 站失败，请稍后再试"), 502

        if data.get("code") != 0:
            return jsonify(ok=False, msg="B 站返回错误：%s" % (data.get("message") or "未知")), 502

        d = data.get("data") or {}
        url = d.get("url") or ""
        key = d.get("qrcode_key") or ""
        if not url or not key:
            return jsonify(ok=False, msg="B 站返回数据不完整"), 502

        try:
            svg = _qr_svg(url)
        except Exception:
            app.logger.warning("二维码 SVG 生成失败", exc_info=True)
            svg = ""

        resp = jsonify(ok=True, qrcode_key=key, url=url, svg=svg)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/bili/qrcode/poll")
    def bili_qrcode_poll():
        """轮询扫码状态。成功时把 B 站 cookie 打包写进浏览器 cookie。"""
        key = (request.args.get("qrcode_key") or "").strip()
        if not key:
            return jsonify(ok=False, msg="缺少 qrcode_key"), 400

        try:
            resp, body = _get(PASSPORT + "/poll?qrcode_key=" + urllib.parse.quote(key))
            data = json.loads(body.decode("utf-8"))
        except Exception:
            app.logger.warning("B 站扫码状态请求失败", exc_info=True)
            return jsonify(ok=False, status="error", msg="请求 B 站失败"), 502

        d = data.get("data") or {}
        code = d.get("code")
        if code == 86101:
            return jsonify(ok=True, status="waiting", msg="请用 B 站 App 扫码")
        if code == 86090:
            return jsonify(ok=True, status="scanned", msg="已扫码，请在手机上确认")
        if code == 86038:
            return jsonify(ok=True, status="expired", msg="二维码已过期，请刷新")
        if code != 0:
            return jsonify(ok=False, status="error", msg=d.get("message") or "未知状态"), 400

        # 登录成功：cookie 可能在 Set-Cookie 里，也可能编码在 data.url 的 query 里
        jar = {}
        headers = getattr(resp, "headers", None)
        for line in (headers.get_all("Set-Cookie") if headers is not None else None) or []:
            first = line.split(";", 1)[0]
            if "=" in first:
                k, v = first.split("=", 1)
                jar[k.strip()] = v.strip()

        q = urllib.parse.parse_qs(urllib.parse.urlparse(d.get("url") or "").query)
        for k in KEEP_KEYS:
            if q.get(k) and not jar.get(k):
                jar[k] = q[k][0]

        keep = {k: jar[k] for k in KEEP_KEYS if jar.get(k)}
        if not keep.get("SESSDATA"):
            return jsonify(ok=False, status="error", msg="B 站没有返回登录凭据，请重试"), 502

        resp = jsonify(ok=True, status="success", msg="登录成功")
        resp.set_cookie(
            COOKIE_NAME,
            _pack(keep),
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            secure=True,
            samesite="Lax",
            path="/",
        )
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/bili/me")
    def bili_me():
        """验证浏览器里的 B 站 cookie 是否还有效，并返回昵称/头像。"""
        jar = _browser_jar()
        if not jar.get("SESSDATA"):
            return jsonify(ok=True, logged_in=False)

        try:
            _, body = _get(NAV_API, cookie=_cookie_header(jar))
            data = json.loads(body.decode("utf-8"))
        except Exception:
            app.logger.warning("B 站 nav 接口请求失败", exc_info=True)
            return jsonify(ok=False, logged_in=False, msg="请求 B 站失败"), 502

        d = data.get("data") or {}
        if not d.get("isLogin"):
            resp = jsonify(ok=True, logged_in=False, msg="登录已失效，请重新扫码")
            resp.delete_cookie(COOKIE_NAME, path="/")
            return resp

        level_info = d.get("level_info") or {}
        resp = jsonify(
            ok=True,
            logged_in=True,
            mid=d.get("mid"),
            uname=d.get("uname"),
            face=d.get("face"),
            level=level_info.get("current_level"),
            vip=d.get("vipStatus") == 1,
        )
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.post("/api/bili/logout")
    def bili_logout():
        resp = jsonify(ok=True)
        resp.delete_cookie(COOKIE_NAME, path="/")
        return resp
