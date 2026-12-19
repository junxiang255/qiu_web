# 小秋の垃圾桶

[逛逛群站](https://www.xn--rubbish-o27ow52hy3g.xyz/) · [作品推荐](https://www.xn--rubbish-o27ow52hy3g.xyz/RecWorks.html) · [画家专区](https://www.xn--rubbish-o27ow52hy3g.xyz/art) · [二创专区](https://www.xn--rubbish-o27ow52hy3g.xyz/fanwork) · [加入 QQ 群 707983601](https://qm.qq.com/q/YcYmHiZN2C)

群里聊到的好作品，过几天就翻不到了。我们把这些推荐、画作和二创收在这里，让新来的群友也能从一条安利、一幅画认识大家。

[![小秋の垃圾桶首页，右下角是看板娘秋月雾雪](docs/screenshots/home.jpg)](https://www.xn--rubbish-o27ow52hy3g.xyz/)

## 从一条安利开始

| [作品推荐](https://www.xn--rubbish-o27ow52hy3g.xyz/RecWorks.html) | [画家专区](https://www.xn--rubbish-o27ow52hy3g.xyz/art) |
| :--- | :--- |
| [![作品推荐的分类、搜索和推荐卡片](docs/screenshots/picks.jpg)](docs/screenshots/picks.jpg) | [![群友的原创画作与精选标记](docs/screenshots/art.jpg)](docs/screenshots/art.jpg) |
| 没想好看什么？点「随便看看」抽一部作品。详情里把推荐语和个人感受分开，先读简介，再看群友怎么说。 | 从「精选」看起，或按最新发布浏览。点开画作可以看大图、留评论，也能去画师主页看更多作品。 |

### 和秋月雾雪逛群站

右下角的白狐是看板娘 **秋月雾雪**。可以拖动她换个位置，聊天窗口也会跟着走。登录后，试着对她说：

> 帮我打开作品推荐里的 hanser。

她会先点进「作品推荐」，再找到 **hanser** 的卡片。到了群友主页，还可以点「雾雪讲解」，听她介绍这位群友分享过什么。

### 把风景带回桌面

[动态壁纸](https://www.xn--rubbish-o27ow52hy3g.xyz/fanwork/wallpapers) 是二创专区的一部分。打开「雾雪花信」或「月落星湖」，可以暂停动画、全屏预览，也可以下载 HTML，在本地浏览器里打开。

[![动态壁纸专区及雾雪花信预览](docs/screenshots/walls.jpg)](https://www.xn--rubbish-o27ow52hy3g.xyz/fanwork/wallpapers)

## 投稿与管理

- **群友**：在个人主页查看画作、推荐、评论和留言。登录后可投稿，画作和二创经审核后公开。
- **管理员**：从 [管理后台](https://www.xn--rubbish-o27ow52hy3g.xyz/admin) 处理注册申请、编辑推荐和榜单。画作可设为精选，作者获得最多 200 点经验，受等级上限限制。
- **动态壁纸**：[独立审核队列](https://www.xn--rubbish-o27ow52hy3g.xyz/manager/fanwork/wallpapers) 按待审核、已公开、未公开分组。管理员可以管理投稿，也可以单独上下架内置场景。

## 本地运行

后端使用 Flask 3、SQLAlchemy 和 MySQL。前端是原生 HTML、CSS、JavaScript 与 Jinja 模板，无需 Node.js 构建。

准备 **Linux 或 WSL、Python 3.10+、MySQL**。看板娘模块使用了 Unix 的 `fcntl`。先创建使用 `utf8mb4` 的数据库和有建表权限的专用账号，默认库名和用户名都是 `qiu_web`。

```bash
git clone https://github.com/junxiang255/qiu_web.git
cd qiu_web
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp config.example.py config.py

# 在当前 Bash 会话中输入数据库密码，生成本地会话密钥
read -rsp 'MySQL password: ' QIU_DB_PASSWORD; echo
export QIU_DB_PASSWORD
export QIU_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"

flask --app app db upgrade
python app.py
```

打开 <http://127.0.0.1:5000/>。仓库不含线上数据库和用户投稿。空库不会显示截图里的内容。

### 配置与维护

| 项目 | 说明 |
| :--- | :--- |
| 数据库 | 在 [配置示例](config.example.py) 查看默认值。连接参数可用 `QIU_DB_HOST`、`QIU_DB_PORT`、`QIU_DB_USER`、`QIU_DB_NAME` 覆盖。 |
| 注册与邮件 | 群成员名单用于匹配注册申请，其他申请由管理员审核。启用邮箱验证时配置 `QIU_SMTP_USER` 和 `QIU_SMTP_PASS`，后者使用 SMTP 授权码。 |
| 作品推荐 | [导出脚本](scripts/export_recworks.py) 用于生成推荐列表的静态快照。需要重建时执行 `python scripts/export_recworks.py`。 |
| 看板娘 | [对话服务](fox_ai.py) 和 [主页讲解](fox_profile.py) 在服务端运行。使用自有服务时检查域名白名单、密钥文件与状态目录权限。 |
| 动态壁纸 | `QIU_WALLPAPER_DIR` 指定内置壁纸上下架状态的存放目录。部署时保证应用可写，并在更新版本时保留该目录。 |

### 部署

线上使用 **nginx → uWSGI → Flask**。参考 [nginx 说明](nginx/README.md) 和 [uWSGI 配置示例](uwsgi.ini.example)，按自己的域名和目录调整。路由与数据模型见 [app.py](app.py)，数据库版本见 [migrations](migrations/)。

更新前备份数据库、上传文件和运行状态。生产环境应固定保存 `QIU_SECRET_KEY`，不要每次启动都重新生成。不要将真实配置、密钥、群成员名单或数据库备份提交到仓库。
