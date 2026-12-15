# 饮食与症状日记

[English](README.md) · [Magyar](README.hu.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Polski](README.pl.md) · [Português](README.pt.md) · **中文**

一个可自行部署的小型网页应用，供家庭记录孩子的饮食、症状和排便情况，并向医生提供清晰的汇总。界面支持中文、英语、匈牙利语、德语、西班牙语、法语、波兰语和葡萄牙语。

- 饮食记录：配料、欧盟 14 种过敏原、消化诱发因素（FODMAP、组胺、高脂等）及食物来源
- 症状记录：严重程度、持续时间及之前的那顿饮食；大便按布里斯托分类法记录
- 与整体平均基线对比的频率统计表，并带有统计学上的“建议关注”标记
- 回避 / 再引入 / 治疗阶段，并与此前同等时长的时期对比
- 可打印的报告（A4 / PDF），以及带二维码、有有效期的只读分享链接，方便交给医生
- 多个儿童档案、带会话的登录、浅色/深色主题、完整的 JSON 备份

仅使用 Python 标准库 + SQLite：无任何外部依赖，浏览器也不会从其他服务器加载任何内容。

> **重要提示：** 本日记提供的是频率统计，不是诊断，也不能替代医生。请在咨询过敏科或消化科医生之后再进行食物回避：过早忌口可能影响检查结果。如出现急性症状（呼吸困难、面部或舌头肿胀、反复呕吐、异常嗜睡），请立即拨打急救电话（中国 120，欧盟 112）。

## 快速开始（Docker）

GitHub Packages 上的现成镜像（`ghcr.io/maallsipsec-maker/food-diary`，支持 amd64 和 arm64，每次发布时自动重新构建）：

```
docker run -d --name food-diary --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="mama:mima1,baba:mima2" ghcr.io/maallsipsec-maker/food-diary:latest
```

或使用附带的 `docker-compose.yml`：`docker compose pull && docker compose up -d`（现成镜像），或 `docker compose up -d --build`（从源码构建）。请先修改其中的密码。数据库保存在 `naplo-data` 数据卷中，更新镜像时不会丢失。

容器监听 `127.0.0.1:8080`；请在前面放置一个启用 HTTPS 的反向代理，例如 Caddy：

```
diary.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

请勿在没有 HTTPS 的情况下对外开放：否则密码和会话 Cookie 将以明文传输。

在反向代理之后，容器看到的代理地址是 Docker 网络的网关。请将该地址填入 `TRUSTED_PROXIES`（参见 `docker network inspect`），否则登录次数限制会把所有客户端视为同一个 IP。

镜像由 `.github/workflows/docker.yml` 在 GitHub 每次发布新版本（例如标签 `v1.2.0`）时构建并发布；也可以在 Actions 页面手动运行。

## Proxmox LXC（不使用 Docker）

在 Debian/Ubuntu 容器中（无需开启 nesting），以 root 身份在解压后的目录中执行：

```
sh install.sh
nano /etc/naplo.env        # 设置密码
systemctl enable --now naplo
```

升级到新版本（在解压后的目录中）：`sh deploy.sh`（数据库和密码保持不变）。

单文件更新：`sh tools/build-deploy.sh` 会生成 `naplo-deploy.sh`，这是一个包含完整程序的单一文件（带备份、校验和以及失败自动回滚）。将其复制到容器中并运行 `sh naplo-deploy.sh`。文件约 170 KB：请以文件形式传输，直接粘贴到终端可能导致控制台卡死。每个 GitHub 发布版本也附带此文件。

服务以 `naplo` 用户运行，数据位于 `/var/lib/naplo/naplo.db`。请将反向代理指向容器的 8080 端口，并用防火墙限制该端口仅允许代理访问。Proxmox 容器备份（`vzdump`）会包含数据库。

## 配置

环境变量（LXC 中为 `/etc/naplo.env`，Docker 中为 `environment:`）：

| 变量 | 含义 |
|---|---|
| `AUTH_USERS` | `mama:mima1,baba:mima2` – 带会话 Cookie 的登录页面。密码中不能有逗号，用户名中不能有冒号。 |
| `TRUSTED_PROXIES` | 反向代理的 IP 地址（默认 `127.0.0.1,::1`）。只有来自这些地址的请求，其 `X-Forwarded-For` 最后一项才会用于日志和登录次数限制。 |
| `TRUST_PROXY_USER_HEADER` | 例如 `Remote-User`：由反向代理（Authelia、Authentik 等）负责登录，并在该请求头中传递用户名。此时服务器只能通过代理访问。 |
| `DB_PATH` | SQLite 文件（默认 `./data/naplo.db`；Docker 中为 `/data/naplo.db`） |
| `HOST`、`PORT` | 默认 `0.0.0.0`、`8080` |

如未设置任何认证变量，任何人都可以访问日记——仅用于测试。

## 登录

- 登录页面位于 `/login`，使用会话 Cookie（HttpOnly、SameSite=Lax，在 HTTPS 代理后为 Secure）。勾选“保持登录状态”有效期为 30 天，否则为 1 天。每条记录都会显示记录人。退出菜单可选择仅在此设备退出，或在所有设备上退出。
- HTTP Basic 认证可用于脚本（curl、Home Assistant 等），但不适用于浏览器：浏览器在退出后会自动重新发送已缓存的 Basic 凭据。
- 登录次数限制：5 分钟内，同一 IP 失败 10 次或总计失败 50 次，将返回 HTTP 429。总量限制可防止更换 IP 的攻击，但在遭受攻击时也可能让正常登录被阻止 5 分钟。
- 在代理之后，服务日志（`journalctl -u naplo`）会显示客户端的真实 IP，括号中为代理地址；启动时会列出受信任的代理。
- 如果由代理负责登录，请将 `/r/*` 和 `/api/shared/*` 排除在保护之外，否则医生打开分享链接时也会被要求登录。

## 使用说明

**记录类型**
- 饮食：食物、产品/配料、食用量、烹饪方式、来源（自制 / 食堂、餐厅 / 方便食品）、过敏原（“含有”和“可能含有微量”）、其他诱发因素。
- 症状：症状标签、严重程度、发生在哪顿饮食之后、持续时间、采取的措施。
- 大便：布里斯托 1–7 型。汇总中只有异常性状（1–2 型、5–7 型）计为症状；报告中单独显示分布情况。

**日记视图。** 默认只展开今天（如果今天没有记录，则展开最近的一天）；其他日期显示一行摘要，点击即可展开。“展开所有日期”的选择会由浏览器记住。

**汇总。** 表格显示“出现症状次数 / 总次数”（例如 `4 / 6`），并与所有饮食的平均值对比。只有出现至少 5 次、且 Wilson 95% 置信下限仍高于平均值的项目才会标记为“建议关注”；次数较少的项目以浅色显示。这些只是假设，不是证据：比较的项目很多，配料往往同时出现，时间窗口也会反映一天中的时段。如果症状被关联到一顿在症状之后才吃的饮食，则不会归因于那顿饮食，而是按时间窗口统计。治疗阶段的天数默认不计入统计表（可在汇总和报告中切换）。

**阶段。** 在汇总页面可以记录回避、再引入或治疗（例如抗生素）：对象、开始日期、结束日期（留空表示进行中）。日记顶部会显示正在进行的阶段及其天数。汇总和报告会将每个阶段的有症状天数与此前同等时长的时期进行对比；对于回避阶段，如果仍摄入了含有被回避成分（或其微量）的食物，会给出提示。

**档案。** 在页面顶部选择孩子；所有视图和分享链接都只显示该档案的数据。只有空档案且不是最后一个档案时才能删除。

**报告与分享。** “医生汇总”页面可打开报告：症状事件、过敏原和食物统计表、阶段、大便分布以及按天排列的完整日记。“打印 / 保存为 PDF”可按 A4 打印。“生成分享链接”会创建一个无法猜测的只读链接（`/r/<token>`，有效期 1、7 或 30 天），无需登录即可打开；服务器只保存其哈希值，任何链接都可随时撤销。报告包含整本日记（不含记录人姓名）——请只分享给医生，并在就诊后撤销。分享页面会发送 `X-Robots-Tag: noindex`。

**备份。** 在汇总页面底部：“下载完整备份（JSON）”会导出所有档案、记录和阶段（`GET /api/export`）。“从文件恢复”只会补充缺失的数据——不会覆盖或删除任何内容，因此同一个文件可以重复导入。分享链接不包含在备份中。导入文件最大 20 MB；如有需要，请提高代理的限制（nginx 默认 1 MB：`client_max_body_size`）。

在 Docker 中备份运行中的数据库：

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/backup.db');s.backup(d)"
```

## 语言

中文、英语、匈牙利语、德语、西班牙语、法语、波兰语和葡萄牙语。界面默认跟随浏览器语言（如没有对应词典则显示匈牙利语），可在页面顶部、登录页面和报告中切换；所选语言会按浏览器保存。

已存储的值（过敏原、症状、诱发因素、来源、烹饪方式、持续时间）在数据库中始终保持匈牙利语，因此切换语言不会影响已有记录，只会翻译其显示内容。

如需添加新语言，请参阅[英文 README 的 Languages 一节](README.md#languages)。

服务器生成的文本（链接过期页面、API 错误）为匈牙利语；登录页面会根据状态码翻译错误信息。

## 项目结构

请参阅[英文 README](README.md#project-layout)。

过敏原、诱发因素和来源列表在两个地方定义：`static/js/model.js` 和 `server.py`。修改时请同时修改两处。

## 测试

`sh tests/run.sh` – 每个测试使用独立的临时数据库和端口。需要 `pip install playwright opencv-python` 以及 `playwright install chromium`。

## 许可证

MIT，参见 [LICENSE](LICENSE)。内置的二维码库（`static/js/vendor/qrcode.js`，qrcode-generator，© Kazuhiko Arase）同样采用 MIT 许可证；其许可证声明保留在文件开头。
