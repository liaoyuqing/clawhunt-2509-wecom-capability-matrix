#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验企业微信能力清单的完整性。

检查项：
1. 每个能力项固定 8 列：编号 + AC1 要求的 6 栏 + 第 8 列官方文档与查阅日期，且 6 栏非空；
2. 第 8 列同时包含 developer.work.weixin.qq.com 官方文档链接与查阅日期，接口路径栏不得混排链接与日期；
3. 查阅日期为合法 YYYY-MM-DD，且不晚于运行当天；
4. 编号唯一，分类覆盖 AUTH、CT、EC、MSG、TB、CB、AR。

退出码：0 全部通过；1 存在缺失；2 文件或参数错误。
"""

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wecom_paths

ID_RE = re.compile(r"^([A-Z]{2,4}-[0-9]{2}|AR)$")
DOC_RE = re.compile(r"https://developer\.work\.weixin\.qq\.com/document/path/([0-9]+)")
DATE_RE = re.compile(r"查阅 ([0-9]{4})-([0-9]{2})-([0-9]{2})")
SEP_CELL_RE = re.compile(r"^:?-{3,}:?$")

EXPECTED_COLS = 8
COLUMNS = [
    (1, "接口路径"),
    (2, "应用类型与权限"),
    (3, "调用频率限制"),
    (4, "管理后台配置"),
    (5, "个人信息字段"),
    (6, "一期对接点"),
]
DOC_COL = 7
MIN_CELL_CHARS = 4
MIN_ROWS = 21
MIN_BY_CATEGORY = {"AUTH": 1, "CT": 3, "EC": 8, "MSG": 3, "TB": 2, "CB": 3, "AR": 1}


def split_row(line):
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def is_separator(cells):
    return bool(cells) and all(SEP_CELL_RE.match(cell) for cell in cells)


def parse_date(text):
    match = re.match(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$", text.strip())
    if not match:
        return None
    try:
        return dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def load_rows(path):
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.lstrip().startswith("|"):
            continue
        cells = split_row(line)
        if not cells or is_separator(cells):
            continue
        if cells[0] == "编号" or cells[0].startswith("---"):
            continue
        if not ID_RE.match(cells[0]):
            continue
        rows.append((number, cells))
    return rows


def validate(rows, today):
    findings = []
    seen = set()
    dup = []
    missing = 0
    no_link = 0
    no_date = 0
    path_mix = 0
    bad_date = 0
    path_mismatch = 0

    for line_no, cells in rows:
        item = cells[0]
        problems = []
        if item in seen:
            dup.append(item)
            problems.append("编号重复")
        seen.add(item)

        if len(cells) != EXPECTED_COLS:
            problems.append("列数应为 8 列")
        for index, name in COLUMNS:
            cell = cells[index] if index < len(cells) else ""
            if len(cell) < MIN_CELL_CHARS:
                problems.append("缺少" + name)
                missing += 1

        path_cell = cells[1] if len(cells) > 1 else ""
        doc_cell = cells[DOC_COL] if len(cells) > DOC_COL else ""
        doc_match = DOC_RE.search(doc_cell)
        doc_id = doc_match.group(1) if doc_match else ""
        mapping_problems = wecom_paths.check_row(item, doc_id, path_cell)
        if mapping_problems:
            path_mismatch += 1
            problems.extend(mapping_problems)
        if DOC_RE.search(path_cell):
            problems.append("接口路径栏混入官方文档链接")
            path_mix += 1
        if not DOC_RE.search(doc_cell):
            problems.append("官方文档栏缺链接")
            no_link += 1
        match = DATE_RE.search(doc_cell)
        if not match:
            problems.append("官方文档栏缺查阅日期")
            no_date += 1
            bad_date += 1
        else:
            parsed = parse_date("-".join(match.groups()))
            if parsed is None:
                problems.append("查阅日期格式错误")
                bad_date += 1
            elif parsed > today:
                problems.append("查阅日期晚于运行当天")
                bad_date += 1
            elif parsed < dt.date(2020, 1, 1):
                problems.append("查阅日期早于 2020-01-01")
                bad_date += 1

        findings.append((item, problems))

    counts = {}
    for item, _ in findings:
        key = item.split("-")[0]
        counts[key] = counts.get(key, 0) + 1

    coverage = []
    for key, need in MIN_BY_CATEGORY.items():
        have = counts.get(key, 0)
        if have < need:
            coverage.append(key + "=" + str(have) + "/" + str(need))

    failed = (
        missing > 0
        or no_link > 0
        or no_date > 0
        or path_mix > 0
        or path_mismatch > 0
        or bad_date > 0
        or bool(dup)
        or len(rows) < MIN_ROWS
        or bool(coverage)
    )
    stats = {
        "rows": len(rows),
        "missing": missing,
        "no_link": no_link,
        "no_date": no_date,
        "path_mix": path_mix,
        "path_mismatch": path_mismatch,
        "bad_date": bad_date,
        "dup": len(dup),
        "counts": counts,
        "coverage": coverage,
        "failed": failed,
    }
    return findings, stats


def render(path, rows, findings, stats, today):
    lines = []
    lines.append("能力清单完整性校验")
    lines.append("文件: " + path.as_posix())
    lines.append("校验日期: " + today.isoformat())
    lines.append("规则: 每行 8 列（编号 + 6 栏 + 官方文档与查阅日期）；接口路径栏不混排链接与日期")
    lines.append("")
    for item, problems in findings:
        if problems:
            lines.append("[FAIL] " + item + " " + "；".join(problems))
        else:
            lines.append("[PASS] " + item)
    lines.append("")
    lines.append("行数: " + str(stats["rows"]))
    lines.append("缺失栏: " + str(stats["missing"]))
    lines.append("缺链接: " + str(stats["no_link"]))
    lines.append("缺日期: " + str(stats["no_date"]))
    lines.append("路径栏混排: " + str(stats["path_mix"]))
    lines.append("文档 id 与接口语义错配: " + str(stats["path_mismatch"]))
    lines.append("日期异常: " + str(stats["bad_date"]))
    lines.append("重复编号: " + str(stats["dup"]))
    lines.append("分类统计: " + " ".join(key + "=" + str(stats["counts"].get(key, 0)) for key in MIN_BY_CATEGORY))
    if stats["coverage"]:
        lines.append("覆盖不足: " + " ".join(stats["coverage"]))
    lines.append("结果: " + ("PASS" if not stats["failed"] else "FAIL"))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="校验企业微信能力清单完整性")
    parser.add_argument("--file", default="docs/capability-matrix.md", help="清单文件路径")
    parser.add_argument("--out", default="", help="报告输出路径，留空只打印摘要")
    parser.add_argument("--stats", default="", help="统计信息输出路径")
    parser.add_argument("--today", default="", help="校验日期，格式 YYYY-MM-DD，默认取运行当天")
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.is_file():
        sys.stderr.write("[check_matrix] file not found: " + str(path) + "\n")
        return 2

    if args.today:
        today = parse_date(args.today)
        if today is None:
            sys.stderr.write("[check_matrix] invalid --today value\n")
            return 2
    else:
        today = dt.date.today()

    rows = load_rows(path)
    findings, stats = validate(rows, today)
    report = render(path, rows, findings, stats, today)

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report, encoding="utf-8", newline="\n")
    if args.stats:
        stats_path = Path(args.stats)
        stats_path.parent.mkdir(parents=True, exist_ok=True)
        body = ["TOTAL=" + str(stats["rows"])]
        for key in MIN_BY_CATEGORY:
            body.append(key + "=" + str(stats["counts"].get(key, 0)))
        body.append("RESULT=" + ("PASS" if not stats["failed"] else "FAIL"))
        stats_path.write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")

    summary = "[check_matrix] rows={0} missing={1} no_link={2} no_date={3} bad_date={4} dup={5} path_mix={6} path_mismatch={7} result={8}".format(
        stats["rows"], stats["missing"], stats["no_link"], stats["no_date"], stats["bad_date"], stats["dup"], stats["path_mix"], stats["path_mismatch"],
        "PASS" if not stats["failed"] else "FAIL",
    )
    sys.stdout.write(summary + "\n")
    return 0 if not stats["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
