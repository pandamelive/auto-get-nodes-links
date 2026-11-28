# node-harvest — 长期免费节点采集与订阅

定时采集公开免费节点订阅源，解析/去重/分层/测活，产出可直接导入的订阅文件，发布到 `outputs` 分支。

## 订阅地址（客户端填这个）

- 统一订阅（连通档，Clash）：`https://gh-proxy.com/https://raw.githubusercontent.com/pandamelive/auto-get-nodes-links/outputs/clash_unified.yaml`
- TLS 验证档（Clash）：`https://gh-proxy.com/https://raw.githubusercontent.com/pandamelive/auto-get-nodes-links/outputs/clash_verified.yaml`
- 全量（Clash）：`https://gh-proxy.com/https://raw.githubusercontent.com/pandamelive/auto-get-nodes-links/outputs/clash_all.yaml`
- v2ray 分享链接（连通档，base64）：`https://gh-proxy.com/https://raw.githubusercontent.com/pandamelive/auto-get-nodes-links/outputs/v2ray_connected.txt`
- 证据报告：`https://raw.githubusercontent.com/pandamelive/auto-get-nodes-links/outputs/report.json`

国内直连 `raw.githubusercontent.com` 不稳定，故订阅链接统一走 gh-proxy 镜像。

## 运行

GitHub Actions `.github/workflows/node-harvest.yml`，UTC 02:17/08:17/14:17/20:17（避开整点高峰），也可手动 `workflow_dispatch` 触发。

流水线的五段入口在 `scripts/main.py`：collect → parse → rank → probe → export。

## 证据分层（诚实口径）

- **L2_tls**：TCP + TLS 握手成功（部分证据，不等于完整代理往返）
- **L1_tcp**：仅 TCP 连通
- **L0_dead**：TCP 不通
- 测活视角 = **GitHub Actions 境外 runner**，不是用户国内网络；完整可用性需客户端导入实测。
- sevcator/5ubscrpt10n 生成式灌水源已从跨仓库佐证中排除。

## 原始项目

本仓库根目录的 `main.py` / `daily-sources.txt` / `auto.yml` 是原「发现订阅链接」项目，保留原样；本流水线在其之上新增，产物互不覆盖。
