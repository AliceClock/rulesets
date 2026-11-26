# rulesets

本仓库提供 Mihomo 的 YAML 规则集。所有 `data/*.yaml` 都使用 `payload` 和 `behavior: classical`。原先以 `behavior: domain` 加载 Telegram、DMM 或 Niconico 的配置需改为 `classical`。

```yaml
rule-providers:
  telegram:
    type: file
    behavior: classical
    format: yaml
    path: ./data/telegram.yaml
  steam:
    type: file
    behavior: classical
    format: yaml
    path: ./data/steam.yaml

rules:
  - RULE-SET,telegram,PROXY
  - RULE-SET,steam,PROXY
  - MATCH,DIRECT
```

`PROXY` 是示例策略组名。把 GitHub、OpenAI 等应用规则放在 AWS、Azure、Cloudflare、Fastly 等平台规则之前，可让已知应用端点优先命中应用策略。

[域名归属核对](DOMAIN-AUDIT.md)记录已有证据与待复核条目。应用依赖共享平台时，优先用 `DOMAIN` 匹配具体主机，并注明平台与用途。 [Mihomo rule-providers 文档](https://wiki.metacubex.one/en/config/rule-providers/content/)
