"""检查规则、分流顺序和选择器，可选用 Mihomo 验证实际加载及切换。"""
import argparse
import ipaddress
import json
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def check_lists(config):
    counts, seen, domains, suffixes = {}, {}, [], {}
    providers = config["rule-providers"]
    files = {p.stem for p in (ROOT / "data").glob("*.list")}
    require(files == providers.keys(), f"文件和注册项不一致 {files ^ providers.keys()}")
    for key, provider in providers.items():
        expected = dict(type="file", behavior="classical", format="text", path=f"./data/{key}.list")
        require(provider == expected, f"{key} 声明或路径错误")
        path = ROOT / provider["path"]
        counts[key] = 0
        for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            where = f"{path.name}:{n} {line}"
            require(line not in seen, f"{where} 重复于 {seen.get(line)}")
            seen[line] = where
            kind, value, *flags = line.split(",")
            require(flags == (["no-resolve"] if kind.startswith("IP-") else []), where)
            if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
                require(re.fullmatch(r"[a-z0-9_-]+(?:\.[a-z0-9_-]+)*", value), where)
                require(not value.endswith(".cn") or key.endswith("-download"), where)
                domains.append((key, value, where, kind))
                if kind == "DOMAIN-SUFFIX":
                    suffixes[value] = key
            elif kind == "DOMAIN-REGEX":
                require(value, where)  # 使用 Mihomo 自身的正则引擎校验
            elif kind in {"IP-CIDR", "IP-CIDR6"}:
                network = ipaddress.ip_network(value)
                require(network.version == (6 if kind == "IP-CIDR6" else 4), where)
                if key == "openai-voice":
                    require(network.version == 4 and network.prefixlen == 32, where)
            elif kind == "IP-ASN":
                require(0 < int(value) < 2**32, where)
            else:
                raise ValueError(where)
            counts[key] += 1
        require(counts[key] > 0, f"{key} 为空")

    rules = config["rules"]
    order = {}
    for index, rule in enumerate(rules):
        for name in re.findall(r"RULE-SET,([\w-]+)", rule):
            require(name in providers and name not in order, rule)
            require(rule.endswith(",proxy-" + name), rule)
            order[name] = index
    require(order.keys() == files, f"主规则缺少 {files - order.keys()}")
    require(rules[-1] == "MATCH,proxy-fallback", "兜底必须放在末尾")
    require("AND,((NETWORK,UDP),(DST-PORT,3478),(RULE-SET,openai-voice)),proxy-openai-voice" in rules,
            "语音分流必须同时限定 UDP、端口和目标地址")
    for key, host, where, kind in domains:
        labels = host.split(".")
        for i in range(len(labels)):
            parent = ".".join(labels[i:])
            owner = suffixes.get(parent)
            if owner and (i or kind == "DOMAIN"):
                require(order[key] < order[owner], f"{where} 已被 {owner} 中的 {parent} 覆盖")

    groups = config["proxy-groups"]
    names = {g["name"] for g in groups}
    require(len(names) == len(groups), "选择器重名")
    targets = []
    for scope, items in [("main", rules), *config["sub-rules"].items()]:
        if scope != "main":
            require(items[-1] == "MATCH,PASS", scope)
        for rule in items:
            if rule.startswith("SUB-RULE,") or rule == "MATCH,PASS":
                continue
            target = rule.rsplit(",", 1)[1]
            require(target in names and target not in targets, f"{scope} 选择器缺失或复用 {rule}")
            targets.append(target)
    require(set(targets) == names, f"未使用的选择器 {names - set(targets)}")
    for group in groups:
        require(group["type"] == "select" and group.get("include-all") is True, group["name"])
    print(f"{len(counts)} 个规则集，{sum(counts.values())} 条规则，{len(names)} 个独立选择器")
    return counts


def check_kernel(config, counts, core, asn):
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        shutil.copytree(ROOT / "data", home / "data")
        if asn:
            shutil.copyfile(asn, home / "ASN.mmdb")
        args = [str(core.resolve()), "-d", temp, "-f", str(home / "config.yaml")]
        shutil.copyfile(ROOT / "mihomo.yaml", home / "config.yaml")
        subprocess.run([*args, "-t"], check=True, timeout=30)

        # 只在临时副本中添加两个回环节点，验证静态节点和订阅节点均可选。
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            address = "127.0.0.1:" + str(sock.getsockname()[1])
        token = secrets.token_hex(24)
        node = dict(type="socks5", server="127.0.0.1", port=1, udp=True)
        config["proxies"] = [dict(node, name="test-a")]
        config["proxy-providers"] = {"fixture": dict(type="inline", payload=[dict(node, name="test-b")])}
        config["external-controller"] = address
        config["secret"] = token
        (home / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def api(path, choice=None):
            data = json.dumps({"name": choice}).encode() if choice else None
            req = urllib.request.Request("http://" + address + path, data=data,
                headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                method="PUT" if choice else "GET")
            with client.open(req, timeout=3) as response:
                return json.load(response) if not choice else None

        names = [g["name"] for g in config["proxy-groups"]]
        def choices():
            proxies = api("/proxies")["proxies"]
            return {k: proxies[k]["now"] for k in names}

        with (home / "runtime.log").open("w+") as log:
            proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 60
                while proc.poll() is None and time.monotonic() < deadline:
                    try:
                        loaded = api("/providers/rules")["providers"]
                        actual = {k: v["ruleCount"] for k, v in loaded.items()}
                        if actual == counts:
                            break
                    except OSError:
                        pass
                    time.sleep(0.2)
                else:
                    raise RuntimeError("Mihomo 未能完整加载规则集")
                before = choices()
                for group in config["proxy-groups"]:
                    name = group["name"]
                    require(before[name] == group.get("proxies", ["test-a"])[0], name)
                    api("/proxies/" + name, "test-b")
                    require(choices() == {**before, name: "test-b"}, f"切换 {name} 影响了其他组")
                    api("/proxies/" + name, before[name])
                require(choices() == before, "选择器恢复失败")
                print("Mihomo 加载条数和逐组切换检查通过")
            except Exception:
                log.seek(0)
                print(log.read()[-4000:])
                raise
            finally:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mihomo", type=Path, help="Mihomo 可执行文件")
    parser.add_argument("--asn", type=Path, help="本地 ASN.mmdb")
    opts = parser.parse_args()
    config = yaml.safe_load((ROOT / "mihomo.yaml").read_text(encoding="utf-8"))
    counts = check_lists(config)
    if opts.mihomo:
        check_kernel(config, counts, opts.mihomo, opts.asn)
