#!/usr/bin/env python3
"""从 OpenAI 官方清单生成 ChatGPT Voice 的 Mihomo 地址规则。"""

import argparse
import json
from ipaddress import IPv4Network
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


URL = "https://openai.com/chatgpt-voice.json"
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "openai-voice.list"


def parse_networks(data):
    entries = data.get("prefixes") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError("prefixes 必须是非空数组")

    networks = set()
    for index, entry in enumerate(entries):
        prefix = entry.get("ipv4Prefix") if isinstance(entry, dict) else None
        if not isinstance(prefix, str) or not prefix.endswith("/32"):
            raise ValueError(f"prefixes[{index}] 需要 IPv4 /32 地址，请检查来源格式")
        network = IPv4Network(prefix)
        if not network.is_global or network.is_multicast:
            raise ValueError(f"prefixes[{index}] 不是公网单播地址")
        networks.add(network)
    return sorted(networks)


def update(source, output):
    with source.open("rb") if source else urlopen(URL, timeout=30) as stream:
        networks = parse_networks(json.load(stream))

    lines = [f"# ChatGPT Voice ({URL})"]
    lines.extend(f"IP-CIDR,{network},no-resolve" for network in networks)
    content = ("\n".join(lines) + "\n").encode("utf-8")
    if output.exists() and output.read_bytes() == content:
        print(f"{output} 无变化，共 {len(networks)} 条")
        return

    # 所有记录通过校验后才原子替换旧文件。
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        path = Path(tmp) / output.name
        path.write_bytes(content)
        path.replace(output)
    print(f"已写入 {output}，共 {len(networks)} 条")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="从本地 JSON 文件读取")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="输出文件路径")
    args = parser.parse_args()
    try:
        update(args.source, args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"更新失败，保留原清单。{exc}\n")


if __name__ == "__main__":
    main()
