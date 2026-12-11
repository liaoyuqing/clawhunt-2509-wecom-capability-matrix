#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验接口桩样例数据。

检查 stubs/fixtures 下每个 JSON 文件：
1. 能正常解析为 JSON 对象；
2. 包含 errcode 或 Event 字段；
3. 不出现手机号、邮箱、身份证号等个人信息模式；
4. 不出现 40 位十六进制密钥样式。

退出码：0 全部通过；1 存在问题；2 输入错误。
"""

import argparse
import json
import re
import sys
from pathlib import Path

PHONE_RE = re.compile(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IDCARD_RE = re.compile(r"(?<![0-9])[0-9]{17}[0-9Xx](?![0-9])")
HEX40_RE = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{40}(?![0-9A-Fa-f])")


def walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from walk_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk_strings(item)


def check_file(path):
    problems = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return ["JSON 解析失败: " + str(exc)]
    if not isinstance(data, dict):
        problems.append("顶层不是 JSON 对象")
        return problems
    if "errcode" not in data and "Event" not in data:
        problems.append("缺少 errcode 或 Event 字段")
    for text in walk_strings(data):
        if PHONE_RE.search(text):
            problems.append("疑似手机号: " + text[:20])
        if EMAIL_RE.search(text):
            problems.append("疑似邮箱: " + text[:20])
        if IDCARD_RE.search(text):
            problems.append("疑似身份证号")
        if HEX40_RE.search(text):
            problems.append("疑似 40 位密钥")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description="校验接口桩样例数据")
    parser.add_argument("--dir", default="stubs/fixtures", help="fixture 目录")
    parser.add_argument("--out", default="docs/checks/fixtures-check.txt", help="报告输出路径")
    args = parser.parse_args(argv)

    fixture_dir = Path(args.dir)
    if not fixture_dir.is_dir():
        sys.stderr.write("[check_fixtures] dir not found: " + str(fixture_dir) + "\n")
        return 2

    files = sorted(fixture_dir.glob("*.json"))
    lines = []
    lines.append("接口桩样例数据校验")
    lines.append("目录: " + fixture_dir.as_posix())
    lines.append("文件数: " + str(len(files)))
    lines.append("")

    failed = 0
    for path in files:
        problems = check_file(path)
        if problems:
            failed += 1
            lines.append("[FAIL] " + path.name + " " + "；".join(problems))
        else:
            lines.append("[PASS] " + path.name)

    lines.append("")
    lines.append("合计: " + str(len(files)) + " 个，通过 " + str(len(files) - failed) + " 个，失败 " + str(failed) + " 个")
    lines.append("结果: " + ("PASS" if failed == 0 else "FAIL"))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.write(
        "[check_fixtures] files={0} failed={1} result={2}\n".format(
            len(files), failed, "PASS" if failed == 0 else "FAIL"
        )
    )
    return 0 if failed == 0 and files else 1


if __name__ == "__main__":
    sys.exit(main())
