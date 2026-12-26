# 给 DeepSeek 的交接任务：小秋の垃圾桶 · 绑定哔哩哔哩

请在 junxiang255/qiu_web 的 feature-bili-oauth 分支上，核对现有 Flask 后端与前端契约，补齐缺失的测试和部署检查。先看 git status，不要覆盖站长未提交的修改。不要直接上线。

## 目标与范围

入口在「个人设置 → 哔哩哔哩」。已登录的群友可用手机扫码授权，也可用当前设备授权。只绑定，不做第三方登录、注册或账号合并。手机扫码后不得自动登录群站。普通群友无需自己配置应用。

只使用 B 站开放平台网页授权。二维码内容是群站的短期配对地址，不是 B 站登录码。禁止采集、导入、代理或保存用户的 B 站登录 Cookie；不要让前端接触应用密钥或 OAuth 令牌。授权未开通时保留「暂未开通」，不要伪造成功。

## 现有文件

- templates/account.html：设置入口。templates/bilibili.html：电脑、手机、已绑定和未配置四种视图。static/js/bili-bind.js：前端状态、轮询和倒计时。
- app.py：BiliLink、BiliPair、bili_page、bili_qr、bili_scan、bili_callback、bili_confirm。bili_oauth.py：服务端官方授权适配。不要重复建表或注册同名路由。
- migrations/versions/849de526c002_bili_link.py、requirements.txt、docs/bilibili.md：迁移、依赖与启用说明。前端压缩包不包含后端，请使用上述仓库分支联调。

## 接口约定

全部路径相对 /account/bilibili。页面与接口同源，禁止缓存。表单 POST 带 _csrf，异步 POST 带 X-CSRF-Token。除手机确认及其回调外，要求正常、已登录的群站账号。

| 方法与相对路径 | 行为 |
| --- | --- |
| GET 根路径 | 渲染 user.display_name、link.nickname（如有）、bili_ready、csrf_token()。未登录返回群站登录页。 |
| POST 根路径 | 无 action：跳转官方授权，回调核对发起人后绑定。action=unlink：仅解除本站关联。 |
| POST /qr | 返回 JSON：ticket 为 48 位小写十六进制字符串，image 为 PNG data URL，pin 为四位数字字符串，保留前导零。5 分钟有效，重新生成使旧码失效。 |
| GET /qr?ticket=… | 原浏览器轮询，返回 status。waiting 等待扫码；scanned 已通过手机核对；ready 附 nickname，仍待确认；expired 需重新生成。 |
| GET、POST /scan/<ticket> | 手机打开后展示目标群站昵称。POST 输入 pin，错误即作废；正确后才前往 B 站授权。 |
| GET /callback | 服务端检查一次性 state、时效和会话。用授权码获取公开身份。扫码分支只写临时配对，手机提示回原浏览器确认。 |
| POST /confirm | 接收 ticket，核验发起账号、会话、有效期和配对状态。一次性消费后建立唯一关联，303 返回绑定页。 |

接口异常：400/401/403 提示检查群站登录或会话，404 未配置，409 已有绑定，429 请稍后刷新。网络异常仅重试状态查询，不自动重放绑定提交。倒计时由前端展示，是否有效以服务端为准。

## 联调与交付

1. 在隔离数据库验证升级、回退和重新升级。只用测试账号及模拟上游，确认访客无法创建或确认配对，手机不会获得群站登录态。
2. 验证同机授权、跨设备确认、取消、错码、过期、重放、跨浏览器抢确认、重复绑定与解绑。解绑后群站会话应保持不变。
3. 确认长期绑定表只存群站用户 ID、身份摘要和昵称。检查反代和应用日志，不记录回调参数、配对路径、核对码、密钥或令牌。测试昵称按纯文本显示。
4. 站长在服务端配置 QIU_BILI_CLIENT_ID、QIU_BILI_CLIENT_SECRET，并核对回调 https://www.xn--rubbish-o27ow52hy3g.xyz/account/bilibili/callback 。未配置时报告缺项，不索取群友凭据，不把密钥写进报告。
5. 输出改动清单、可复现测试及实际结果、待真机验证项和回退步骤。模拟通过不等于官方授权通过。数据库降级会丢失绑定记录，回退优先恢复原应用、保留表。

参考：[项目配置说明](https://github.com/junxiang255/qiu_web/blob/feature-bili-oauth/docs/bilibili.md) · [网页应用授权](https://share.apifox.cn/apidoc/docs-site/1106400/doc-885676) · [公开信息](https://share.apifox.cn/apidoc/docs-site/1106400/api-23691686)
