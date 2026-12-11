#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查文档中企业微信官方文档链接的格式与可达性。

默认联网模式：扫描 README.md 与 docs 目录下的 Markdown 文件，提取
developer.work.weixin.qq.com/document/path/ 链接，逐个发起 GET 请求，
记录 HTTP 状态码与页面标题，输出到 docs/checks/links.txt。

--offline 模式：不联网，只校验链接格式、去重结果与域名白名单，
输出到 docs/checks/links-offline.txt。

退出码：0 全部通过；1 存在失败；2 参数或输入错误。
"""

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

URL_RE = re.compile(r"https://developer\.work\.weixin\.qq\.com/document/path/[0-9]+")
BROAD_URL_RE = re.compile(r"https?://developer\.work\.weixin\.qq\.com[^\s\)\]<>，、；。]*")
STRICT_URL_RE = re.compile(r"^https://developer\.work\.weixin\.qq\.com/document/path/[0-9]+(?:#[^\s]*)?$")
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
USER_AGENT = "ClawHunt-Delivery-Link-Check/1.0"
TIMEOUT = 30


def collect_urls(paths):
    urls = []
    seen = set()
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        for url in URL_RE.findall(text):
            if url not in seen:
                seen.add(url)
                urls.append(url)
    return urls


def collect_offline(paths):
    occurrences = []
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        occurrences.extend(BROAD_URL_RE.findall(text))
    unique = list(dict.fromkeys(occurrences))
    return occurrences, unique


def target_files(root):
    targets = []
    readme = root / "README.md"
    if readme.is_file():
        targets.append(readme)
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        targets.extend(sorted(docs_dir.glob("*.md")))
    return targets


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read(200000)
            status = response.getcode()
    except urllib.error.HTTPError as exc:
        body = b""
        status = exc.code
    except Exception as exc:  # 网络异常统一记录为 0
        return 0, type(exc).__name__
    charset = "utf-8"
    text = body.decode(charset, errors="replace")
    match = TITLE_RE.search(text)
    title = ""
    if match:
        title = re.sub(r"\s+", " ", match.group(1)).strip()
    return status, title


def run_offline(targets, root, out):
    occurrences, unique = collect_offline(targets)
    bad_format = 0
    lines = ["官方文档链接离线格式检查（不联网）"]
    lines.append("扫描文件: " + " ".join(path.relative_to(root).as_posix() for path in targets))
    lines.append("链接出现次数: " + str(len(occurrences)))
    lines.append("去重后: " + str(len(unique)))
    lines.append("")
    for url in unique:
        ok = bool(STRICT_URL_RE.match(url))
        if not ok:
            bad_format += 1
        lines.append(("[" + ("ok" if ok else "bad") + "] ") + url)
    passed = bad_format == 0
    summary = "links={0} unique={1} bad_format={2} offline=1 result={3}".format(
        len(unique), len(unique), bad_format, "PASS" if passed else "FAIL"
    )
    lines.extend(["", "合计: " + summary])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.write("[check_links] " + summary + "\n")
    return 0 if passed else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="检查官方文档链接格式与可达性")
    parser.add_argument("--root", default=".", help="仓库根目录")
    parser.add_argument("--out", default=None, help="结果输出路径")
    parser.add_argument("--sleep", type=float, default=0.2, help="联网模式请求间隔秒数")
    parser.add_argument("--offline", action="store_true", help="只做离线格式校验，不联网")
    args = parser.parse_args(argv)

    root = Path(args.root)
    targets = target_files(root)
    if not targets:
        sys.stderr.write("[check_links] no markdown files found under " + str(root) + "\n")
        return 2

    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = root / out
    else:
        out = root / ("docs/checks/links-offline.txt" if args.offline else "docs/checks/links.txt")

    if args.offline:
        return run_offline(targets, root, out)

    urls = collect_urls(targets)
    lines = []
    lines.append("官方文档链接可达性检查")
    lines.append("扫描文件: " + " ".join(path.as_posix() for path in targets))
    lines.append("链接数量: " + str(len(urls)))
    lines.append("")

    ok = 0
    detail = ["官方文档链接逐条可达性（抓取时间取 UTC，状态为 HTTP 状态码）", ""]
    for url in urls:
        status, title = fetch(url)
        fetched = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if 200 <= status < 300:
            ok += 1
        suffix = (" | " + title) if title else ""
        lines.append("[" + str(status) + "] " + url + suffix)
        detail.append("[" + str(status) + "] " + url + " " + fetched)
        time.sleep(args.sleep)

    fail = len(urls) - ok
    lines.append("")
    lines.append("合计: " + str(len(urls)) + " 条，可达 " + str(ok) + " 条，失败 " + str(fail) + " 条")
    lines.append("结果: " + ("PASS" if fail == 0 else "FAIL"))

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    detail.extend(["", "合计: links={0} status_200={1} result={2}".format(
        len(urls), ok, "PASS" if ok == len(urls) else "FAIL"
    )])
    (out.parent / "check-links.txt").write_text(
        "\n".join(detail) + "\n", encoding="utf-8", newline="\n"
    )

    sys.stdout.write(
        "[check_links] urls={0} ok={1} fail={2} result={3}\n".format(
            len(urls), ok, fail, "PASS" if fail == 0 else "FAIL"
        )
    )
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
