# rulesets

[Mihomo 分流配置](mihomo.yaml)为每个 `data/*.list` 提供独立的 `select` 策略组。组名是 `proxy-` 加文件名（去掉 `.list`）。例如，在面板中切换 `proxy-github` 不会改变 `proxy-azure` 的选择。

## 接入节点

1. 将 `data/` 放在 Mihomo 的工作目录（`-d`）下。使用 `-f` 指定配置文件时也要确认工作目录。使用 IP-ASN 规则需要 `ASN.mmdb`。
2. 在自己的配置中合并 `rule-providers`、`proxy-groups`、`sub-rules` 和 `rules`。保留原有的 `proxies` 或 `proxy-providers`，合并同名 YAML 字段并将兜底规则放在最后。请勿将个人订阅地址或凭据提交到仓库。
3. 启用规则模式。在面板中为每个组选择节点。各组通过 `include-all: true` 引入静态节点和订阅节点。可用 `profile.store-selected: true` 保存选择。

| 规则 | 选择器示例 | 首次加载时的默认选择 |
| --- | --- | --- |
| 普通应用及平台 | `proxy-github`、`proxy-spotify`、`proxy-pixiv` | 首个节点。无节点时使用 `REJECT` |
| 游戏下载 | `proxy-valve-download`、`proxy-epicgames-download` | `DIRECT` |
| 厂商专属遥测 | `proxy-openai-telemetry`、`proxy-anthropic-telemetry` | `REJECT` |
| 进程内认证、支付等 | `proxy-openai-app-stripe` | 跟随对应应用组，可改选节点 |
| 进程内共享遥测 | `proxy-anthropic-app-sentry-telemetry` | `REJECT` |
| 未匹配流量 | `proxy-fallback` | `DIRECT` |

模板不附带节点。需要特定地区的服务（例如日本站点）应单独选好对应节点。每条分流动作均有独立的选择器。同一列表内的域名、IP 和正则共用该列表的选择器。

## 单独使用列表

只使用部分列表时，可按下面的方式引用。将节点配置合并到同一个配置文件中。

```yaml
rule-providers:
  valve-download: { type: file, behavior: classical, format: text, path: ./data/valve-download.list }
  valve: { type: file, behavior: classical, format: text, path: ./data/valve.list }

proxy-groups:
  - { name: proxy-valve-download, type: select, include-all: true, proxies: [DIRECT, REJECT] }
  - { name: proxy-valve, type: select, include-all: true, empty-fallback: REJECT }
  - { name: proxy-fallback, type: select, include-all: true, proxies: [DIRECT, REJECT] }

rules:
  - RULE-SET,valve-download,proxy-valve-download
  - RULE-SET,valve,proxy-valve
  - MATCH,proxy-fallback
```

## 匹配顺序

- 优先匹配厂商专属遥测、语音、下载、Amazon 子服务和应用，再匹配进程内共享服务、全局共享服务、云与 CDN、Amazon 主站。下载规则之外的海外列表不收录 `.cn` 区域域名。
- 进程识别使用 `find-process-mode: strict`，也可使用 `always`。Claude 和 ChatGPT / Codex 的子规则各有独立选择器。`MATCH,PASS` 让未命中的流量返回主规则。浏览器或无法识别进程的连接按全局规则分流。
- 例如 Stripe 默认使用 `proxy-stripe`。Claude 客户端使用 `proxy-anthropic-app-stripe`，ChatGPT / Codex 使用 `proxy-openai-app-stripe`。这两个组默认跟随各自的应用组，手动选定节点后可独立使用。
- 进程内只拦截指定的上报端点。Sentry 和 Datadog 的 MCP 请求由各自的服务规则处理。单独引用旧版 `datadog.list` 的配置需同时引入 [datadog-telemetry.list](data/datadog-telemetry.list) 以覆盖浏览器探针与上报端点。
- [Anthropic](data/anthropic.list) 使用[官方入站网段](https://platform.claude.com/docs/en/api/ip-addresses)和 AWS、Google Cloud 专用 API 域名。[Notion](data/notionlabs.list) 使用[官方客户端目标网段](https://www.notion.com/help/allowlist-ip)。`no-resolve` 仅匹配已经取得的目标 IP。

## ChatGPT 语音

`proxy-openai-voice` 仅匹配发往[官方清单](https://openai.com/chatgpt-voice.json)中地址的 UDP 3478 流量。请选用支持 UDP 的节点。若节点不支持 UDP，Mihomo 可能继续匹配到直连兜底。`chatgpt.livekit.cloud` 仍由 `proxy-openai` 处理。[OpenAI 网络说明](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps)

在仓库根目录运行以下命令可更新清单。生成器校验公网 IPv4 /32、去重并排序，遇到空列表或格式异常时保留旧文件。

```sh
python3 scripts/update_openai_voice.py
```

## 验证

使用 Python 3.10 或更高版本和 PyYAML。第一条命令检查规则与选择器的对应关系，第二条还会使用本地 Mihomo 内核和两个临时回环节点检查加载条数并逐组切换。已使用 Mihomo v1.19.34 测试。

```sh
python3 scripts/validate.py
python3 scripts/validate.py --mihomo /path/to/mihomo --asn /path/to/ASN.mmdb
```

[Mihomo 策略组](https://wiki.metacubex.one/config/proxy-groups/) · [规则集合](https://wiki.metacubex.one/config/rule-providers/content/) · [内置策略](https://wiki.metacubex.one/config/proxies/built-in/)

## GitHub Actions

[校验工作流](.github/workflows/validate.yml) 在推送及拉取请求时运行，也可以手动触发。[语音更新工作流](.github/workflows/update-openai-voice.yml) 在默认分支每天 03:23 UTC 检查官方数据。有变化时，更新的列表会作为 `openai-voice` 构件提供下载。两个工作流均只读，不会直接修改分支。
