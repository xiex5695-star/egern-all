#!/usr/bin/env python3
"""自动同步上游规则并校验转换为 Egern 原生 YAML 与 Loon .list 格式。"""

from __future__ import annotations

import pathlib
import re
import sys
import urllib.request
from datetime import datetime, timezone
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "rules"
RULES_DIR.mkdir(parents=True, exist_ok=True)
LOON_DIR = ROOT / "loon"
LOON_DIR.mkdir(parents=True, exist_ok=True)

VALIUMLOVE_BASE = "https://raw.githubusercontent.com/Valiumlove/MultiClientProxyCore/release/rules/Egern"

# 原生 Egern YAML 规则清单：(本地文件名, 上游 URL, 最少条目数阈值)
YAML_SOURCES = [
    ("OpenAI.yaml", f"{VALIUMLOVE_BASE}/OpenAI.yaml", 20),
    ("Gemini.yaml", f"{VALIUMLOVE_BASE}/Gemini.yaml", 20),
    ("Anthropic.yaml", f"{VALIUMLOVE_BASE}/Anthropic.yaml", 15),
    ("Grok.yaml", f"{VALIUMLOVE_BASE}/Grok.yaml", 3),
    ("YouTube.yaml", f"{VALIUMLOVE_BASE}/YouTube.yaml", 50),
    ("Google.yaml", f"{VALIUMLOVE_BASE}/Google.yaml", 100),
    ("Telegram.yaml", f"{VALIUMLOVE_BASE}/Telegram.yaml", 20),
    ("Twitter.yaml", f"{VALIUMLOVE_BASE}/Twitter.yaml", 15),
    ("TikTok.yaml", f"{VALIUMLOVE_BASE}/TikTok.yaml", 15),
    ("Instagram.yaml", f"{VALIUMLOVE_BASE}/Instagram.yaml", 3),
    ("Facebook.yaml", f"{VALIUMLOVE_BASE}/Facebook.yaml", 50),
    ("GitHub.yaml", f"{VALIUMLOVE_BASE}/GitHub.yaml", 10),
    ("Microsoft.yaml", f"{VALIUMLOVE_BASE}/Microsoft.yaml", 100),
    ("Amazon.yaml", f"{VALIUMLOVE_BASE}/Amazon.yaml", 50),
    ("Line.yaml", f"{VALIUMLOVE_BASE}/Line.yaml", 10),
    ("Spotify.yaml", f"{VALIUMLOVE_BASE}/Spotify.yaml", 10),
    ("OKX.yaml", f"{VALIUMLOVE_BASE}/OKX.yaml", 5),
    ("PayPal.yaml", f"{VALIUMLOVE_BASE}/PayPal.yaml", 50),
    ("DouYin.yaml", f"{VALIUMLOVE_BASE}/DouYin.yaml", 20),
    ("WeChat.yaml", f"{VALIUMLOVE_BASE}/WeChat.yaml", 10),
    ("AppStore.yaml", f"{VALIUMLOVE_BASE}/AppStore.yaml", 2),
    ("Apple.yaml", f"{VALIUMLOVE_BASE}/Apple.yaml", 200),
    ("China.yaml", f"{VALIUMLOVE_BASE}/China.yaml", 3000),
]

# 仅生成 Loon .list 的额外上游清单（Egern 未订阅但 Loon 使用）
LOON_EXTRA_SOURCES = [
    ("Pixiv.yaml", f"{VALIUMLOVE_BASE}/Pixiv.yaml", 5),
    ("Binance.yaml", f"{VALIUMLOVE_BASE}/Binance.yaml", 20),
]

V2FLY_DLC_BASE = "https://raw.githubusercontent.com/v2fly/domain-list-community/master/data"
BM7_LOON_BASE = "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon"
JM_CRAWLER_CONFIG_URL = "https://raw.githubusercontent.com/hect0x7/JMComic-Crawler-Python/master/src/jmcomic/jm_config.py"

# 多上游合并生成 Loon 原生 .list（核心子源任一失败则保留旧文件，防止漏站）
LOON_MERGED_SOURCES = [
    {
        "name": "ACG_Extra",
        "min_count": 80,
        "v2fly_urls": [
            f"{V2FLY_DLC_BASE}/18comic",
            f"{V2FLY_DLC_BASE}/ehentai",
            f"{V2FLY_DLC_BASE}/missav",
            f"{V2FLY_DLC_BASE}/javdb",
            f"{V2FLY_DLC_BASE}/javbus",
        ],
        "list_urls": [
            f"{BM7_LOON_BASE}/Picacg/Picacg.list",
            f"{BM7_LOON_BASE}/EHGallery/EHGallery.list",
        ],
        "jm_config_url": JM_CRAWLER_CONFIG_URL,
        "extra_rules": {
            "domain_set": [
                "surrit.com",
            ],
            "domain_suffix_set": [
                # 真机实抓禁漫最新 API / 分流域 + 发布页
                "cdnbtd.net",
                "cdngwc.cc",
                "cdngwc.club",
                "cdngwc.net",
                "cdnhjk.net",
                "cdnutc.cc",
                "cdnutc.club",
                "cdnutc.me",
                "jmcomicgo.org",
                "jmdanjonproxy.vip",
                "jmdanjonproxy.xyz",
                # Hitomi.la 与 nhentai
                "gold-usergeneratedcontent.net",
                "hitomi.la",
                "nhentai.net",
                "nhentai.to",
                "nhentai.xxx",
                # 原测试组项
                "cheqiao.cc",
            ],
            "domain_keyword_set": [
                "18comic",
                "cdn-msp",
                "javdb",
                "jmapibranch",
                "jmapinode",
                "jmapiproxy",
                "jmcomic",
                "jmdanjonproxy",
                "picacomic",
            ],
        },
    },
]

# 补齐 Amazon 可能缺失的官方短链后缀
AMAZON_EXTRA_SUFFIXES = [
    "a.co",
]

# 补齐 China.yaml 可能缺失的主流国内/小红书海外号(RedNote)/字节 CDN 常用后缀
CHINA_EXTRA_SUFFIXES = [
    "bytedtos.com",
    "fengkongbao.com",
    "fengkongcloud.com",
    "rednote.com",
    "rednote.life",
    "rednotecdn.com",
    "xhscdn.com",
    "xhscdn.net",
    "xhslink.com",
    "xiaohongshu-mycdn.com",
    "xiaohongshu.com",
    "xiaohongshu.net",
]

DNS_DOMAIN_KEYS = (
    "domain_set",
    "domain_suffix_set",
    "domain_keyword_set",
    "domain_wildcard_set",
)

# 需要从 Surge/Loon .list/.conf 自动转换为 Egern 原生 YAML 的源
CONVERT_SOURCES = [
    ("AI_Common.yaml", "https://ruleset.skk.moe/List/non_ip/ai.conf", 20, "SukkaW AIGC Ruleset (Clean)"),
    ("AntiReqStorm.yaml", "https://raw.githubusercontent.com/luoxmc/loon/main/surge/Rules/anti_req_storm.txt", 10, "luoxmc Anti Request Storm"),
]

VALID_EGERN_KEYS = {
    "no_resolve",
    "domain_set",
    "domain_suffix_set",
    "domain_keyword_set",
    "domain_wildcard_set",
    "ip_cidr_set",
    "ip_cidr6_set",
    "asn_set",
    "domain_regex_set",
    "url_regex_set",
    "user_agent_set",
    "dest_port_set",
    "geoip_set",
}



# 禁止在非 China 规则集的 domain_suffix_set 中出现两字母国家顶级裸后缀 (ccTLD，如 hk/tw/sg/co/ph/pe)
BARE_CCTLD_RE = re.compile(r"^[a-z]{2}$")
ALLOW_CCTLD_FILES = {"China.yaml", "China_Domain.yaml"}

# 针对特定规则集的精确剔除项（防止跨服务抢占）
PER_FILE_REMOVE: dict[str, dict[str, set[str]]] = {
    "AI_Common.yaml": {
        "domain_set": {"api.github.com"},
        "domain_suffix_set": {"api.github.com"},
    },
}


def sanitize_egern_doc(filename: str, parsed: dict) -> tuple[dict, int]:
    """清理误收录的 2 字母裸国家顶级后缀与跨服务冲突域名，返回 (清洗后文档, 移除条数)。"""
    removed = 0
    if filename not in ALLOW_CCTLD_FILES and isinstance(parsed.get("domain_suffix_set"), list):
        orig = parsed["domain_suffix_set"]
        cleaned = []
        for item in orig:
            s = str(item).strip().lower()
            if BARE_CCTLD_RE.match(s):
                removed += 1
                continue
            cleaned.append(item)
        parsed["domain_suffix_set"] = cleaned

    remove_map = PER_FILE_REMOVE.get(filename)
    if remove_map:
        for key, bad_vals in remove_map.items():
            if isinstance(parsed.get(key), list):
                orig = parsed[key]
                cleaned = []
                for item in orig:
                    if str(item).strip().lower() in bad_vals:
                        removed += 1
                        continue
                    cleaned.append(item)
                if cleaned:
                    parsed[key] = cleaned
                else:
                    parsed.pop(key, None)
    return parsed, removed


def validate_egern_doc(filename: str, parsed: dict) -> None:
    """防污染校验：确保非 China 规则集不含 2 字母裸后缀，且冲突项已清除。"""
    if filename not in ALLOW_CCTLD_FILES:
        bad = [
            str(x)
            for x in (parsed.get("domain_suffix_set") or [])
            if BARE_CCTLD_RE.match(str(x).strip().lower())
        ]
        if bad:
            raise ValueError(f"{filename} failed anti-pollution check: bare ccTLDs {bad[:10]}")
    remove_map = PER_FILE_REMOVE.get(filename)
    if remove_map:
        for key, bad_vals in remove_map.items():
            hits = [
                str(x)
                for x in (parsed.get(key) or [])
                if str(x).strip().lower() in bad_vals
            ]
            if hits:
                raise ValueError(f"{filename} failed conflict check in {key}: {hits}")


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "egern-all-sync/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}")
        return resp.read().decode("utf-8")


def count_egern_entries(data: dict) -> int:
    total = 0
    for k, v in data.items():
        if isinstance(v, list):
            total += len(v)
    return total


def strip_comments(text: str) -> str:
    return "\n".join(
        line.rstrip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )


def write_if_changed(path: pathlib.Path, content: str) -> bool:
    if path.exists():
        old_body = strip_comments(path.read_text(encoding="utf-8"))
        new_body = strip_comments(content)
        if old_body == new_body:
            return False
    path.write_text(content, encoding="utf-8")
    return True


def egern_doc_to_loon_list(parsed: dict, name: str, source_url: str) -> tuple[str, int]:
    """将已清洗校验的 Egern 规则字典转换为 Loon 原生 .list 格式。"""
    key_map = (
        ("domain_set", "DOMAIN", False),
        ("domain_suffix_set", "DOMAIN-SUFFIX", False),
        ("domain_keyword_set", "DOMAIN-KEYWORD", False),
        ("domain_wildcard_set", "DOMAIN-WILDCARD", False),
        ("user_agent_set", "USER-AGENT", False),
        ("url_regex_set", "URL-REGEX", False),
        ("dest_port_set", "DEST-PORT", False),
        ("ip_cidr_set", "IP-CIDR", True),
        ("ip_cidr6_set", "IP-CIDR6", True),
        ("asn_set", "IP-ASN", True),
        ("geoip_set", "GEOIP", False),
    )
    lines: list[str] = []
    seen: set[str] = set()
    for key, rtype, no_resolve in key_map:
        items = parsed.get(key)
        if not isinstance(items, list):
            continue
        for raw_val in items:
            val = str(raw_val).strip()
            if not val:
                continue
            line = f"{rtype},{val},no-resolve" if no_resolve else f"{rtype},{val}"
            if line not in seen:
                seen.add(line)
                lines.append(line)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    header = (
        f"# NAME: {name}\n"
        f"# FORMAT: Loon\n"
        f"# SOURCE: {source_url}\n"
        f"# TOTAL: {len(lines)}\n"
        f"# SYNCED: {now}\n"
    )
    return header + "\n".join(lines) + "\n", len(lines)


def convert_list_to_egern_yaml(raw: str, name: str, source_url: str, desc: str) -> tuple[str, dict, int]:
    buckets: dict[str, list[str]] = {
        "domain_set": [],
        "domain_suffix_set": [],
        "domain_keyword_set": [],
        "domain_wildcard_set": [],
        "ip_cidr_set": [],
        "ip_cidr6_set": [],
        "asn_set": [],
    }
    seen: dict[str, set[str]] = {k: set() for k in buckets}

    def add(key: str, val: str) -> None:
        val = val.strip()
        if val and val not in seen[key]:
            seen[key].add(val)
            buckets[key].append(val)

    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            continue
        rtype = parts[0].upper()
        val = parts[1]
        if rtype == "DOMAIN":
            add("domain_set", val)
        elif rtype == "DOMAIN-SUFFIX":
            add("domain_suffix_set", val)
        elif rtype == "DOMAIN-KEYWORD":
            add("domain_keyword_set", val)
        elif rtype == "DOMAIN-WILDCARD":
            add("domain_wildcard_set", val)
        elif rtype == "IP-CIDR":
            add("ip_cidr_set", val)
        elif rtype == "IP-CIDR6":
            add("ip_cidr6_set", val)
        elif rtype == "IP-ASN":
            add("asn_set", val)

    doc: dict[str, object] = {}
    if buckets["ip_cidr_set"] or buckets["ip_cidr6_set"] or buckets["asn_set"]:
        doc["no_resolve"] = True
    for k, items in buckets.items():
        if items:
            doc[k] = items
    filename = f"{name}.yaml"
    doc, _ = sanitize_egern_doc(filename, doc)
    validate_egern_doc(filename, doc)
    total = count_egern_entries(doc)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    header = (
        f"# NAME: {name}\n"
        f"# DESC: {desc}\n"
        f"# SOURCE: {source_url}\n"
        f"# SYNCED: {now}\n"
    )
    body = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)
    return header + body, doc, total


def parse_v2fly_dlc_into_buckets(raw: str, add_fn) -> None:
    """解析 v2fly/domain-list-community 单文件规则（跳过 regexp:/include:，剥离 @attr）。"""
    for raw_line in raw.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        # 去掉末尾属性标签（如 @cn / @ads）
        token = line.split()[0].strip()
        if not token:
            continue
        lower = token.lower()
        if lower.startswith(("include:", "regexp:")):
            continue
        if lower.startswith("full:"):
            add_fn("domain_set", token[5:].strip())
        elif lower.startswith("keyword:"):
            add_fn("domain_keyword_set", token[8:].strip())
        elif lower.startswith("domain:"):
            add_fn("domain_suffix_set", token[7:].strip())
        elif ":" not in token:
            add_fn("domain_suffix_set", token)


def parse_jm_config_into_buckets(raw: str, add_fn) -> int:
    """从 JMComic-Crawler-Python 的 jm_config.py 提取 DOMAIN_API_LIST / DOMAIN_IMAGE_LIST 根域名。"""
    added = 0
    for block_name in ("DOMAIN_API_LIST", "DOMAIN_IMAGE_LIST"):
        m = re.search(rf"{block_name}\s*=\s*shuffled\(\s*'''(.*?)'''\s*\)", raw, re.S)
        if not m:
            continue
        for raw_line in m.group(1).splitlines():
            host = raw_line.strip().lower()
            if not host or host.startswith("#"):
                continue
            host = re.sub(r"^https?://", "", host).split("/", 1)[0]
            # 去掉 www. 或 cdn-msp*. 子域前缀，保留根域（至少两段）
            host = re.sub(r"^(?:www\.|cdn-msp\d*\.)", "", host)
            if "." in host and re.fullmatch(r"[a-z0-9.-]+", host):
                add_fn("domain_suffix_set", host)
                added += 1
    return added


def build_merged_loon_source(spec: dict) -> tuple[str, int]:
    """合并多个 v2fly / Loon .list 上游与自定义兜底项，经统一防污染校验生成 Loon .list。"""
    buckets: dict[str, list[str]] = {
        "domain_set": [],
        "domain_suffix_set": [],
        "domain_keyword_set": [],
        "domain_wildcard_set": [],
        "ip_cidr_set": [],
        "ip_cidr6_set": [],
        "asn_set": [],
    }
    seen: dict[str, set[str]] = {k: set() for k in buckets}

    def add(key: str, val: str) -> None:
        val = val.strip()
        if val and val not in seen[key]:
            seen[key].add(val)
            buckets[key].append(val)

    for url in spec.get("v2fly_urls", []):
        parse_v2fly_dlc_into_buckets(fetch_text(url), add)

    for url in spec.get("list_urls", []):
        raw = fetch_text(url)
        for raw_line in raw.splitlines():
            line = raw_line.strip()
            if not line or line.startswith(("#", ";", "//")):
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 2:
                continue
            rtype, val = parts[0].upper(), parts[1]
            if rtype == "DOMAIN":
                add("domain_set", val)
            elif rtype == "DOMAIN-SUFFIX":
                add("domain_suffix_set", val)
            elif rtype == "DOMAIN-KEYWORD":
                add("domain_keyword_set", val)
            elif rtype == "DOMAIN-WILDCARD":
                add("domain_wildcard_set", val)
            elif rtype == "IP-CIDR":
                add("ip_cidr_set", val)
            elif rtype == "IP-CIDR6":
                add("ip_cidr6_set", val)
            elif rtype == "IP-ASN":
                add("asn_set", val)

    jm_url = spec.get("jm_config_url")
    if jm_url:
        try:
            parse_jm_config_into_buckets(fetch_text(jm_url), add)
        except Exception as e:
            print(f"[WARN]    optional jm_config skipped: {e}", file=sys.stderr)

    for key, vals in (spec.get("extra_rules") or {}).items():
        for val in vals:
            add(key, val)

    doc: dict[str, object] = {}
    for k, items in buckets.items():
        if items:
            doc[k] = sorted(items)
    name = spec["name"]
    filename = f"{name}.yaml"
    doc, _ = sanitize_egern_doc(filename, doc)
    validate_egern_doc(filename, doc)
    src_desc = "merged(" + ", ".join(spec.get("v2fly_urls", []) + spec.get("list_urls", [])) + ")"
    return egern_doc_to_loon_list(doc, name, src_desc)


def main() -> int:
    updated = 0
    failed = 0

    for filename, url, min_count in YAML_SOURCES:
        dest = RULES_DIR / filename
        try:
            raw = fetch_text(url)
            parsed = yaml.safe_load(raw)
            if not isinstance(parsed, dict):
                raise ValueError("YAML root is not a mapping")
            unknown = set(parsed.keys()) - VALID_EGERN_KEYS
            if unknown:
                raise ValueError(f"Unsupported keys: {unknown}")
            parsed, removed = sanitize_egern_doc(filename, parsed)
            validate_egern_doc(filename, parsed)
            count = count_egern_entries(parsed)
            if count < min_count:
                raise ValueError(f"Entry count {count} < threshold {min_count}")

            if removed > 0:
                now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                out_text = (
                    f"# NAME: {filename[:-5]}\n"
                    f"# SOURCE: {url}\n"
                    f"# SANITIZED: removed {removed} polluted/conflicting entries\n"
                    f"# SYNCED: {now}\n"
                    + yaml.safe_dump(parsed, allow_unicode=True, sort_keys=False)
                )
            else:
                out_text = raw if raw.endswith("\n") else raw + "\n"
            if filename == "Amazon.yaml":
                suffixes = list(parsed.get("domain_suffix_set") or [])
                seen_suf = set(suffixes)
                added = []
                for s in AMAZON_EXTRA_SUFFIXES:
                    if s not in seen_suf:
                        suffixes.append(s)
                        seen_suf.add(s)
                        added.append(s)
                if added:
                    suffixes.sort()
                    parsed["domain_suffix_set"] = suffixes
                    count = count_egern_entries(parsed)
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                    out_text = (
                        f"# NAME: Amazon\n"
                        f"# SOURCE: {url}\n"
                        f"# EXTRA: Official short link suffixes merged\n"
                        f"# SYNCED: {now}\n"
                        + yaml.safe_dump(parsed, allow_unicode=True, sort_keys=False)
                    )
            if filename == "China.yaml":
                suffixes = list(parsed.get("domain_suffix_set") or [])
                seen_suf = set(suffixes)
                added = []
                for s in CHINA_EXTRA_SUFFIXES:
                    if s not in seen_suf:
                        suffixes.append(s)
                        seen_suf.add(s)
                        added.append(s)
                if added:
                    suffixes.sort()
                    parsed["domain_suffix_set"] = suffixes
                    count = count_egern_entries(parsed)
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                    out_text = (
                        f"# NAME: China\n"
                        f"# SOURCE: {url}\n"
                        f"# EXTRA: Xiaohongshu / RedNote / ByteDance CDN suffixes merged\n"
                        f"# SYNCED: {now}\n"
                        + yaml.safe_dump(parsed, allow_unicode=True, sort_keys=False)
                    )

                dns_doc = {k: parsed[k] for k in DNS_DOMAIN_KEYS if parsed.get(k)}
                dns_count = count_egern_entries(dns_doc)
                now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                dns_text = (
                    f"# NAME: China_Domain\n"
                    f"# DESC: Domain-only subset of China.yaml for Egern DNS forward\n"
                    f"# SOURCE: {url}\n"
                    f"# SYNCED: {now}\n"
                    + yaml.safe_dump(dns_doc, allow_unicode=True, sort_keys=False)
                )
                dns_dest = RULES_DIR / "China_Domain.yaml"
                if write_if_changed(dns_dest, dns_text):
                    updated += 1
                    print(f"[UPDATED] China_Domain.yaml ({dns_count} rules, dns-only)")
                else:
                    print(f"[SAME]    China_Domain.yaml ({dns_count} rules, dns-only)")

            if write_if_changed(dest, out_text):
                updated += 1
                print(f"[UPDATED] {filename} ({count} rules)")
            else:
                print(f"[SAME]    {filename} ({count} rules)")

            # 同步生成对应 Loon .list
            loon_name = filename[:-5]
            loon_text, loon_count = egern_doc_to_loon_list(parsed, loon_name, url)
            if loon_count < min_count:
                raise ValueError(f"Loon entry count {loon_count} < threshold {min_count}")
            loon_dest = LOON_DIR / f"{loon_name}.list"
            if write_if_changed(loon_dest, loon_text):
                updated += 1
                print(f"[UPDATED] loon/{loon_name}.list ({loon_count} rules)")
            else:
                print(f"[SAME]    loon/{loon_name}.list ({loon_count} rules)")
        except Exception as e:
            failed += 1
            print(f"[WARN]    {filename} skipped: {e}", file=sys.stderr)

    for filename, url, min_count in LOON_EXTRA_SOURCES:
        loon_name = filename[:-5]
        try:
            raw = fetch_text(url)
            parsed = yaml.safe_load(raw)
            if not isinstance(parsed, dict):
                raise ValueError("YAML root is not a mapping")
            unknown = set(parsed.keys()) - VALID_EGERN_KEYS
            if unknown:
                raise ValueError(f"Unsupported keys: {unknown}")
            parsed, _ = sanitize_egern_doc(filename, parsed)
            validate_egern_doc(filename, parsed)
            loon_text, loon_count = egern_doc_to_loon_list(parsed, loon_name, url)
            if loon_count < min_count:
                raise ValueError(f"Loon entry count {loon_count} < threshold {min_count}")
            loon_dest = LOON_DIR / f"{loon_name}.list"
            if write_if_changed(loon_dest, loon_text):
                updated += 1
                print(f"[UPDATED] loon/{loon_name}.list ({loon_count} rules)")
            else:
                print(f"[SAME]    loon/{loon_name}.list ({loon_count} rules)")
        except Exception as e:
            failed += 1
            print(f"[WARN]    loon/{loon_name}.list skipped: {e}", file=sys.stderr)

    for filename, url, min_count, desc in CONVERT_SOURCES:
        dest = RULES_DIR / filename
        try:
            raw = fetch_text(url)
            content, doc, count = convert_list_to_egern_yaml(raw, filename[:-5], url, desc)
            if count < min_count:
                raise ValueError(f"Entry count {count} < threshold {min_count}")
            if write_if_changed(dest, content):
                updated += 1
                print(f"[UPDATED] {filename} ({count} rules, converted)")
            else:
                print(f"[SAME]    {filename} ({count} rules, converted)")

            loon_name = filename[:-5]
            loon_text, loon_count = egern_doc_to_loon_list(doc, loon_name, url)
            if loon_count < min_count:
                raise ValueError(f"Loon entry count {loon_count} < threshold {min_count}")
            loon_dest = LOON_DIR / f"{loon_name}.list"
            if write_if_changed(loon_dest, loon_text):
                updated += 1
                print(f"[UPDATED] loon/{loon_name}.list ({loon_count} rules)")
            else:
                print(f"[SAME]    loon/{loon_name}.list ({loon_count} rules)")
        except Exception as e:
            failed += 1
            print(f"[WARN]    {filename} skipped: {e}", file=sys.stderr)

    for spec in LOON_MERGED_SOURCES:
        loon_name = spec["name"]
        min_count = spec["min_count"]
        try:
            loon_text, loon_count = build_merged_loon_source(spec)
            if loon_count < min_count:
                raise ValueError(f"Loon merged entry count {loon_count} < threshold {min_count}")
            loon_dest = LOON_DIR / f"{loon_name}.list"
            if write_if_changed(loon_dest, loon_text):
                updated += 1
                print(f"[UPDATED] loon/{loon_name}.list ({loon_count} rules, merged)")
            else:
                print(f"[SAME]    loon/{loon_name}.list ({loon_count} rules, merged)")
        except Exception as e:
            failed += 1
            print(f"[WARN]    loon/{loon_name}.list skipped: {e}", file=sys.stderr)

    print(f"Summary: updated={updated}, failed={failed}")
    # 只要不是全部失败，就允许保留已有成功同步的文件
    if failed == len(YAML_SOURCES) + len(LOON_EXTRA_SOURCES) + len(CONVERT_SOURCES) + len(LOON_MERGED_SOURCES):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
