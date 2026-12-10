# rulesets

本仓库提供 Mihomo 的规则集。所有 `data/*.list` 均采用 `behavior: classical` 与 `format: text` 格式，完整分层引用与排序模板见 [mihomo.yaml](mihomo.yaml)。

```yaml
rule-providers:
  telegram:
    type: file
    behavior: classical
    format: text
    path: ./data/telegram.list
  valve-download:
    type: file
    behavior: classical
    format: text
    path: ./data/valve-download.list
  valve:
    type: file
    behavior: classical
    format: text
    path: ./data/valve.list

rules:
  - RULE-SET,telegram,PROXY
  - RULE-SET,valve-download,DIRECT
  - RULE-SET,valve,PROXY
  - MATCH,DIRECT
```

## 规则组织与排序原则

1. **按层级从具体到宽泛排布**：`客户端进程 SUB-RULE` → `专项子规则（*-telemetry / *-download / amazoncom-*）` → `核心应用` → `第三方基础 SaaS（arkoselabs / confidence / datadog / fin / livekit / persona / sentry / sift / statsig / stripe / workos / zendesk）` → `云与 CDN 平台（aws / azure / cloudflare / fastly）` → `厂商通用域名（amazoncom / microsoft）`。
2. **多租户共享域名归位**：共享平台或公共验证/监控端点统一归入对应平台规则集；应用规则仅精确匹配专属 `DOMAIN` 或专属子域。对于桌面/CLI 客户端的共享遥测与风控流量，推荐在 [mihomo.yaml](mihomo.yaml) 中通过 `SUB-RULE` 结合 `PROCESS-NAME-REGEX` 做进程级隔离（需开启 `find-process-mode: strict` 或 `always`）。
3. **剔除海外规则中的 `.cn` 区域名**：除游戏下载直连集（`valve-download.list`、`epicgames-download.list`）外，海外应用与云平台规则集统一不包含 `.cn` 域名，避免国内可直连流量绕行代理。

## Microsoft 分流

| 规则集 | 匹配范围 | 模板出口 |
| --- | --- | --- |
| [microsoft](data/microsoft.list) | 微软通用站点、个人账户和跨产品共享登录 | `DIRECT` |
| [bing](data/bing.list) | Bing 搜索、内容分发、商家与地图服务 | `DIRECT` |
| [microsoftdeveloper](data/microsoftdeveloper.list) | 开发者门户、Microsoft Learn、.NET、NuGet、Visual Studio、VS Code 和扩展市场 | `DIRECT` |
| [microsoft365](data/microsoft365.list) | Office、Outlook、OneDrive、SharePoint、Teams 及其专用 CDN | `DIRECT` |
| [azure](data/azure.list) | Azure 管理、托管、存储、CDN 和 Entra 管理端点 | `PROXY` |
| [windows](data/windows.list) | Windows Update、传递优化、系统联网检测、商店客户端和 Windows 365 入口 | `DIRECT` |
| [xbox](data/xbox.list) | Xbox 网站、Xbox 网络服务、Game Pass 目录和 Xbox 素材 | `DIRECT` |

模板先匹配产品，再匹配 Azure，最后匹配 Microsoft 通用域名。例如，`outlook.live.com` 归 Microsoft 365，`login.live.com` 归 Microsoft，`windows.cloud.microsoft` 归 Windows。GitHub、OpenAI 和 Valve 已列出的 Azure 专用主机优先跟随各自应用出口。Windows 的传递优化也用于商店和 PC Game Pass 下载，这类共享下载端点跟随 `windows`。[Microsoft 365 端点](https://learn.microsoft.com/en-us/microsoft-365/enterprise/urls-and-ip-address-ranges?view=o365-worldwide) · [Windows 传递优化](https://learn.microsoft.com/en-us/windows/deployment/update/waas-delivery-optimization)

Visual Studio 扩展市场的 `*.gallery.vsassets.io` 和 `*.gallerycdn.vsassets.io` 优先命中 `microsoftdeveloper`。其余 `vsassets.io` 流量继续匹配 `azure`，GitHub Packages 的 NuGet 存储主机继续匹配 `github`。[VS Code 官方网络端点](https://code.visualstudio.com/docs/setup/network)

## Anthropic API 分流

客户端访问 Claude API 时，`anthropic` 规则集按目标地址匹配 Anthropic 的入站网段，并按域名匹配 AWS 和 Google Cloud 的 Claude 专用端点。[规则集](data/anthropic.list) · [Anthropic 官方 IP 清单](https://platform.claude.com/docs/en/api/ip-addresses)

参考：[Mihomo rule-providers 文档](https://wiki.metacubex.one/config/rule-providers/content/)
