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

1. **按层级从具体到宽泛排布**：`客户端进程 SUB-RULE` → `专项子规则（*-telemetry / *-download / amazoncom-*）` → `核心应用` → `第三方基础 SaaS（arkoselabs / confidence / datadog / fin / livekit / persona / sentry / sift / statsig / stripe / workos / zendesk）` → `云与 CDN 平台（aws / azure / cloudflare / fastly）` → `泛父级生态（amazoncom）`。
2. **多租户共享域名归位**：共享平台或公共验证/监控端点统一归入对应平台规则集；应用规则仅精确匹配专属 `DOMAIN` 或专属子域。对于桌面/CLI 客户端的共享遥测与风控流量，推荐在 [mihomo.yaml](mihomo.yaml) 中通过 `SUB-RULE` 结合 `PROCESS-NAME-REGEX` 做进程级隔离（需开启 `find-process-mode: strict` 或 `always`）。
3. **剔除海外规则中的 `.cn` 区域名**：除游戏下载直连集（`valve-download.list`、`epicgames-download.list`）外，海外应用与云平台规则集统一不包含 `.cn` 域名，避免国内可直连流量绕行代理。

## Anthropic API 分流

客户端访问 Claude API 时，`anthropic` 规则集按目标地址匹配 Anthropic 的入站网段，并按域名匹配 AWS 和 Google Cloud 的 Claude 专用端点。[规则集](data/anthropic.list) · [Anthropic 官方 IP 清单](https://platform.claude.com/docs/en/api/ip-addresses)

参考：[Mihomo rule-providers 文档](https://wiki.metacubex.one/config/rule-providers/content/)
