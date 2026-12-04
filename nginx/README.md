# nginx 配置（版本管理）

这些文件是 `/www/server/panel/vhost/nginx/` 下配置的**副本**，用来做版本管理和 review。

**它们不是运行时配置。** 改这里的文件不会影响线上，改完要用 `sync.sh --push` 推过去。

## 文件对应关系

| 这里的文件 | 服务器上的位置 |
|---|---|
| `qiu_web.conf` | `/www/server/panel/vhost/nginx/python_qiu_web.conf` |
| `folia.conf` | `/www/server/panel/vhost/nginx/folia.conf` |
| `0.ratelimit.conf` | `/www/server/panel/vhost/nginx/0.ratelimit.conf` |
| `extension/qiu_web/*.conf` | `/www/server/panel/vhost/nginx/extension/qiu_web/*.conf` |

## 同步

```bash
# 从服务器拉最新（改之前先拉，避免覆盖别人的改动）
bash nginx/sync.sh

# 反过来推（会先备份，再 nginx -t 校验，通过才 reload）
bash nginx/sync.sh --push
```

默认走 `ecs-root` 这个 SSH 别名，可以覆盖：

```bash
QIU_SSH=ecs bash nginx/sync.sh
```

## 为什么要纳进来

主站塌过一次，根因是 `root /www/wwwroot/qiu_web;` 指到了应用代码目录，`config.py` 和 `app.py` 能被人直接下载。

这个错误在宝塔面板上点鼠标是看不出来的——页面上一切正常，只有实际请求 `/config.py` 拿到 200 才会暴露。配置进了 git 之后：

- 改动能 review（`root` 指向不对一眼能看出来）
- 改坏了能回滚
- 换服务器能照着复刻

对照：Folia 用 Docker Compose，配置是版本化文件，同样的扫描 7 种绕过变体全挡住了。差别就是**有没有模板约束**。

## 关键的几条别动

**`qiu_web.conf` 的 `root`**

```nginx
root /www/wwwroot/qiu_web;
```

这个目录下同时有静态文件和 `.py` 源码，所以必须靠 `extension/qiu_web/security.conf` 拦住源码。`root` 别改成子目录——`index.html` 就在根上。

**`extension/qiu_web/security.conf`**

```nginx
location ~* \.(py|ini|bak|log|env|...)$ { return 404; }
location ~ /\. { deny all; return 404; }
```

没有这段，`/config.py` 就是 200。

**新增后端路由必须加 location**

`location /` 是 `try_files $uri $uri/ /index.html`，任何没配 location 的路径都会**静默返回首页（200）**。新加接口时忘了配，前端会拿到 HTML 当 JSON 解析，报错得莫名其妙。

**用 `proxy_pass` 不是 `uwsgi_pass`**

这个站的 uWSGI 是 `http=127.0.0.1:5000`（HTTP 模式），`uwsgi_pass` 连不上。

## 关于 limit_req

`0.ratelimit.conf` 和 `folia.conf` 里的 `limit_req` 指令**目前不生效**——这台宝塔 nginx 精简编译，没带 `http_limit_req_module`：

```bash
nginx -V | grep limit_req   # 无输出
```

留着是为了将来重编译后自动生效，不影响当前运行。
