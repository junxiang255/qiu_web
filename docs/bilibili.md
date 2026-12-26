# 哔哩哔哩扫码登录

入口：个人设置 → 哔哩哔哩（`/account/bilibili`，短地址 `/bili`）。
登录凭据只保存在用户浏览器的 HttpOnly cookie `bili_auth` 里，服务器不落库。
不需要 B 站开放平台凭据，不需要 OAuth 回调。

## 页面

- `/account/bilibili`、`/bili`：需要先登录群站。未登录 B 站时显示二维码；已登录时显示昵称、头像、UID、等级和「退出 B 站登录」。
- 退出只是删掉浏览器里的 `bili_auth` cookie。

## 接口（bili_login.py）

| 方法 | 路径 | 返回 |
| --- | --- | --- |
| POST | `/api/bili/qrcode` | `{ok, qrcode_key, url, svg}` |
| GET | `/api/bili/qrcode/poll?qrcode_key=…` | `status`：`waiting` / `scanned` / `expired` / `success` |
| GET | `/api/bili/me` | `{ok, logged_in, mid, uname, face, level, vip}` |
| POST | `/api/bili/logout` | `{ok: true}` |

扫码成功后 `poll` 自己会 `Set-Cookie: bili_auth=…`，前端不用管。

## cookie

- 名字 `bili_auth`：`base64url(JSON)`，只含 `SESSDATA / bili_jct / DedeUserID / DedeUserID__ckMd5 / sid / buvid3`
- `HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=180 天`
- 服务器每次从请求 cookie 解出 B 站 cookie 去请求 B 站；不写入数据库，也不写日志

## 其他模块使用 B 站凭据

```python
import bili_login
cookie = bili_login.cookie_header_from_request()   # 可能为 None
```

## 依赖

- `qrcode`（已装到项目 Python 环境，用来生成二维码 SVG）

## 遗留

- `bili_link` / `bili_pair` 两张表（migration `849de526c002`）是之前 OAuth 绑定方案的遗留，现在没人用了（表里是空的），留着不影响；要删可以另起 migration。
