#!/usr/bin/env python3
"""
华为海外营销数据 CLI —— 给客户自己的 GPT / WorkBuddy 等 AI 助手调平台数据用（只读）。

只用 Python 标准库，不用装任何包。接口地址和钥匙：
  scripts/config.json 的 base_url / secret_key，或环境变量 HW_DATA_BASE_URL / HW_DATA_SECRET_KEY（环境变量优先）。

用法（每条命令都输出 JSON）：
  python3 hw-data.py check
  python3 hw-data.py meta
  python3 hw-data.py videos search   [--keyword --country --brand --category --model --creator --days --sort-by --page --page-size]
  python3 hw-data.py accounts search [--keyword --brand --account-type --market --sort-by --page --page-size]
  python3 hw-data.py accounts get --sec-uid <sec_uid>
  python3 hw-data.py hashtags trending --country <国家代码> [--source official|app --snapshot-date --page --page-size]
  python3 hw-data.py comments get --aweme-id <视频ID>
  python3 hw-data.py insight overview|creators|sponsored   [--category --country ...]
  python3 hw-data.py insight launches
  python3 hw-data.py insight launch --id <发布会ID>
  python3 hw-data.py insight launch-data
  python3 hw-data.py insight campaign [--since]
  python3 hw-data.py insight account-report --uid <官号> [--since --until --hashtag]
  python3 hw-data.py social platforms|accounts|overview|posts|creators|sponsored|launches|launch|account-report ...

全部命令的参数说明见 references/cli-reference.md。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

# Windows 的命令行默认是 GBK，数据里的表情符号和外文会让输出崩掉：统一按 UTF-8 输出
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "config.json")
DEFAULT_BASE_URL = "https://hw-web.dso100.com"
TIMEOUT = 60

# 输出太长会撑爆 AI 的上下文：列表默认最多保留这么多条，可用 --limit 调
DEFAULT_LIMIT = 20


def load_config() -> dict:
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def base_url() -> str:
    url = os.environ.get("HW_DATA_BASE_URL", "").strip() or (load_config().get("base_url") or "").strip()
    return (url or DEFAULT_BASE_URL).rstrip("/")


def secret_key() -> str:
    return os.environ.get("HW_DATA_SECRET_KEY", "").strip() or (load_config().get("secret_key") or "").strip()


def fail(msg: str, code: int = 1):
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False))
    sys.exit(code)


def call(method: str, path: str, params: dict | None = None, body: dict | None = None):
    key = secret_key()
    if not key:
        fail("没有配置 secret_key：请在 scripts/config.json 填写，或设置环境变量 HW_DATA_SECRET_KEY")
    url = base_url() + "/api/v1" + path
    if params:
        q = {k: v for k, v in params.items() if v not in (None, "")}
        if q:
            url += "?" + urllib.parse.urlencode(q)
    data = None
    headers = {"X-API-Key": key, "Accept": "application/json", "User-Agent": "hw-data-skill/1.0"}
    if body is not None:
        data = json.dumps({k: v for k, v in body.items() if v not in (None, "")}, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        if e.code == 401:
            fail("401：secret_key 不对，或没有配置")
        if e.code == 403:
            fail("403：这个操作不对外开放")
        fail(f"HTTP {e.code}：{raw[:300]}")
    except (urllib.error.URLError, TimeoutError) as e:
        fail(f"连不上 {base_url()}：{e}")
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        fail(f"返回的不是 JSON：{raw[:200]}")
    if isinstance(obj, dict) and obj.get("code") not in (None, 0):
        # 服务器把 401/403 也放在内容里返回（HTTP 状态是 200）
        if obj.get("code") == 401:
            fail("401：secret_key 不对，或没有配置")
        if obj.get("code") == 403:
            fail("403：这个操作不对外开放")
        fail(str(obj.get("message") or obj.get("msg") or obj))
    return obj.get("data") if isinstance(obj, dict) and "data" in obj else obj


# 图片、头像、音乐的长网址和内部字段对分析没用，却占很多篇幅：去掉
NOISE_PREFIX = ("cover", "avatar", "thumb", "music_", "caption_", "author_avatar", "play_addr", "download_url")
NOISE_EXACT = {"_id", "tenants", "sources", "search_countries", "share_url", "update_time", "whatsapp_share_count", "download_count"}


def is_noise(key: str) -> bool:
    k = key.lower()
    return k in NOISE_EXACT or k.startswith(NOISE_PREFIX) or k.endswith(("_cover", "_avatar", "_cover_url", "_avatar_local", "_cover_local"))


def trim(data, limit: int):
    """去掉图片网址等噪音（任意层级）；把过长的列表截短并注明总数，免得一次返回几百条。"""
    if isinstance(data, list):
        items = data[:limit] if limit > 0 else data
        return [trim(x, limit) for x in items]
    if isinstance(data, dict):
        out = {}
        for k, v in data.items():
            if is_noise(k):
                continue
            if isinstance(v, list) and limit > 0 and len(v) > limit:
                out[k + "_shown"] = f"只显示前 {limit} 条，共 {len(v)} 条"
            out[k] = trim(v, limit)
        return out
    return data


def emit(data, limit: int):
    print(json.dumps({"ok": True, "data": trim(data, limit)}, ensure_ascii=False, separators=(",", ":")))


# ---------------------------------------------------------------------------
# 命令表：名字 -> (方法, 路径, 参数列表)。参数名对应命令行 --xxx-yyy（下划线换成横线）
# 全部只读；会花钱的「当场抓评论」「AI 评论洞察」「AI 爆款话术」不对外开放。
# ---------------------------------------------------------------------------

PAGING = ["page", "page_size"]

GET_ROUTES = {
    ("meta",): ("/tiktok/meta", []),
    ("comments", "get"): None,  # 路径带 aweme_id，单独处理
    ("insight", "overview"): ("/tiktok/insights/overview", ["category", "country"]),
    ("insight", "launches"): ("/tiktok/insights/launches", []),
    ("insight", "launch"): ("/tiktok/insights/launch", ["id"]),
    ("insight", "launch-data"): ("/tiktok/insights/launch-data", []),
    ("insight", "sponsored"): ("/tiktok/insights/sponsored", ["category", "country"]),
    ("insight", "creators"): ("/tiktok/insights/creators", ["category", "country", "origin", "brand", "focus", "sort"]),
    ("insight", "campaign"): ("/tiktok/insights/campaign", ["since"]),
    ("insight", "account-report"): ("/tiktok/insights/account-report", ["uid", "since", "until", "hashtag"]),
    ("social", "platforms"): ("/social/platforms", []),
    ("social", "accounts"): ("/social/accounts", ["platform"]),
    ("social", "overview"): ("/social/overview", ["platform", "since"]),
    ("social", "posts"): ("/social/posts", ["platform", "q", "brand", "scope", "sort", "since"] + PAGING),
    ("social", "creators"): ("/social/insights/creators", ["platform", "category", "brand", "focus", "sort"]),
    ("social", "sponsored"): ("/social/insights/sponsored", ["platform", "category"]),
    ("social", "insight-overview"): ("/social/insights/overview", ["platform", "category"]),
    ("social", "launches"): ("/social/insights/launches", []),
    ("social", "launch"): ("/social/insights/launch", ["platform", "id"]),
    ("social", "account-report"): ("/social/account-report", ["platform", "uid", "since", "until", "hashtag"]),
}

POST_ROUTES = {
    ("videos", "search"): ("/tiktok/videos/search",
                           ["keyword", "country", "brand", "category", "model", "creator", "days", "sort_by"] + PAGING),
    ("accounts", "search"): ("/tiktok/users/search", ["keyword", "brand", "account_type", "market", "sort_by"] + PAGING),
    ("hashtags", "trending"): ("/tiktok/trending-hashtags", ["source", "country", "snapshot_date"] + PAGING),
}

INT_PARAMS = {"days", "page", "page_size"}


def add_params(sp: argparse.ArgumentParser, names: list[str]):
    for n in names:
        sp.add_argument("--" + n.replace("_", "-"), dest=n, default=None)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="华为海外营销数据 CLI（只读）", formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help=f"结果里的列表最多保留几条（默认 {DEFAULT_LIMIT}，0 = 不截）")
    top = ap.add_subparsers(dest="cmd", required=True)

    top.add_parser("check", help="检查地址和钥匙是否可用")
    sp = top.add_parser("meta", help="可用的品牌、品类、关键词、最近更新时间")
    del sp

    groups: dict[str, argparse._SubParsersAction] = {}

    def group(name: str):
        if name not in groups:
            g = top.add_parser(name)
            groups[name] = g.add_subparsers(dest="sub", required=True)
        return groups[name]

    for (g, s), (path, params) in {**POST_ROUTES}.items():
        add_params(group(g).add_parser(s), params)
    for key, val in GET_ROUTES.items():
        if len(key) == 1 or val is None:
            continue
        g, s = key
        add_params(group(g).add_parser(s), val[1])

    group("accounts").add_parser("get").add_argument("--sec-uid", required=True)
    group("comments").add_parser("get").add_argument("--aweme-id", required=True)
    return ap


def pull_limit(argv: list[str]):
    """--limit 写在命令前后都行"""
    limit, rest, i = DEFAULT_LIMIT, [], 0
    while i < len(argv):
        if argv[i] == "--limit" and i + 1 < len(argv):
            limit, i = argv[i + 1], i + 2
        elif argv[i].startswith("--limit="):
            limit, i = argv[i].split("=", 1)[1], i + 1
        else:
            rest.append(argv[i])
            i += 1
    try:
        return int(limit), rest
    except ValueError:
        fail("--limit 要填数字")


def main():
    limit_arg, argv = pull_limit(sys.argv[1:])
    args = build_parser().parse_args(argv)
    ns = vars(args)
    limit = limit_arg
    ns.pop("limit", None)
    cmd = ns.pop("cmd")
    sub = ns.pop("sub", None)

    if cmd == "check":
        meta = call("GET", "/tiktok/meta")
        print(json.dumps({"ok": True, "base_url": base_url(), "last_update": (meta or {}).get("last_update")},
                         ensure_ascii=False))
        return
    if cmd == "meta":
        return emit(call("GET", "/tiktok/meta"), limit)

    if (cmd, sub) == ("accounts", "get"):
        return emit(call("GET", "/tiktok/users/" + urllib.parse.quote(ns["sec_uid"], safe="")), limit)
    if (cmd, sub) == ("comments", "get"):
        return emit(call("GET", "/tiktok/videos/" + urllib.parse.quote(ns["aweme_id"], safe="") + "/comments"), limit)

    params = {k: v for k, v in ns.items() if v is not None}
    for k in INT_PARAMS & params.keys():
        try:
            params[k] = int(params[k])
        except ValueError:
            fail(f"--{k.replace('_', '-')} 要填数字")
    if "page_size" in params and params["page_size"] > 100:
        params["page_size"] = 100  # 一次最多 100 条

    if (cmd, sub) in POST_ROUTES:
        path, _ = POST_ROUTES[(cmd, sub)]
        return emit(call("POST", path, body=params), limit)
    if (cmd, sub) in GET_ROUTES and GET_ROUTES[(cmd, sub)]:
        path, _ = GET_ROUTES[(cmd, sub)]
        return emit(call("GET", path, params=params), limit)
    fail(f"不认识的命令：{cmd} {sub}")


if __name__ == "__main__":
    main()
