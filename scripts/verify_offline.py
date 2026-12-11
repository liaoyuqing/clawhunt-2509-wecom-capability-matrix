#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线校验企业微信能力清单，不联网、不依赖第三方库。

断言：主表 22 行、每行 10 列、6 个必填栏非空、编号前缀合法且唯一、
链接均为 developer.work.weixin.qq.com 的 https 文档地址、日期为合法 YYYY-MM-DD，
且「官方文档」与「查阅日期」两栏对全部 22 行均非空（缺一即失败并打印编号）。
退出码：0 通过；1 校验失败；2 文件或参数错误。
"""

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ID_RE = re.compile(r"^(AUTH|CT|EC|MSG|TB|CB|AR)-[0-9]{2}$")
URL_RE = re.compile(r"^https://developer\.work\.weixin\.qq\.com/document/path/[0-9]+$")
DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")

EXPECTED_ROWS = 22
EXPECTED_COLS = 10
MIN_CELL_CHARS = 4
REQUIRED_COLS = [
    (2, "接口路径"),
    (3, "应用类型与权限"),
    (4, "调用频率限制"),
    (5, "管理后台配置"),
    (6, "个人信息字段"),
    (7, "一期对接点"),
]
DOC_COL = 8
DATE_COL = 9
CATEGORIES = ("AUTH", "CT", "EC", "MSG", "TB", "CB", "AR")


def split_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_date(text):
    match = DATE_RE.match(text)
    if not match:
        return False
    try:
        dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="离线校验能力清单，不联网")
    parser.add_argument("--root", default=".", help="仓库根目录")
    parser.add_argument("--matrix", default="docs/capability-matrix.md", help="主表路径")
    parser.add_argument("--out", default="docs/checks/offline-verify.txt", help="报告输出路径")
    args = parser.parse_args(argv)

    root = Path(args.root)
    matrix = root / args.matrix
    if not matrix.is_file():
        sys.stderr.write("[verify_offline] matrix not found: " + str(matrix) + "\n")
        return 2

    rows = []
    bad_cols = 0
    for raw in matrix.read_text(encoding="utf-8").splitlines():
        if not raw.lstrip().startswith("|"):
            continue
        cells = split_cells(raw)
        if not cells or not ID_RE.match(cells[0]):
            continue
        rows.append(cells)
        if len(cells) != EXPECTED_COLS:
            bad_cols += 1

    missing = 0
    no_doc = 0
    no_date = 0
    bad_link = 0
    bad_date = 0
    dup = 0
    no_doc_ids = []
    no_date_ids = []
    seen = set()
    category_count = {}
    for cells in rows:
        row_id = cells[0]
        if row_id in seen:
            dup += 1
        seen.add(row_id)
        category = row_id.split("-")[0]
        category_count[category] = category_count.get(category, 0) + 1
        if len(cells) != EXPECTED_COLS:
            continue
        for index, _name in REQUIRED_COLS:
            if len(cells[index]) < MIN_CELL_CHARS:
                missing += 1
        if not cells[DOC_COL]:
            no_doc += 1
            no_doc_ids.append(row_id)
        if not cells[DATE_COL]:
            no_date += 1
            no_date_ids.append(row_id)
        if not URL_RE.match(cells[DOC_COL]):
            bad_link += 1
        if not parse_date(cells[DATE_COL]):
            bad_date += 1

    for row_id in no_doc_ids:
        sys.stderr.write("[verify_offline] 缺官方文档: " + row_id + "\n")
    for row_id in no_date_ids:
        sys.stderr.write("[verify_offline] 缺查阅日期: " + row_id + "\n")

    categories_ok = set(category_count) == set(CATEGORIES)
    passed = (
        len(rows) == EXPECTED_ROWS
        and bad_cols == 0
        and missing == 0
        and no_doc == 0
        and no_date == 0
        and dup == 0
        and bad_link == 0
        and bad_date == 0
        and categories_ok
    )

    summary = (
        "rows={0} cols={1} missing={2} no_doc={3} no_date={4} dup={5} bad_link={6} bad_date={7} result={8}"
    ).format(
        len(rows),
        EXPECTED_COLS,
        missing,
        no_doc,
        no_date,
        dup,
        bad_link,
        bad_date,
        "PASS" if passed else "FAIL",
    )

    lines = [
        "离线校验（不联网，纯标准库）",
        "数据源: " + args.matrix,
        "行数: " + str(len(rows)),
        "列数异常: " + str(bad_cols),
        "缺失栏: " + str(missing),
        "缺官方文档: " + str(no_doc),
        "缺查阅日期: " + str(no_date),
        "重复编号: " + str(dup),
        "坏链接: " + str(bad_link),
        "日期异常: " + str(bad_date),
    ]
    for category in CATEGORIES:
        lines.append("分类 " + category + ": " + str(category_count.get(category, 0)) + " 行")
    lines.extend(["结果: " + ("PASS" if passed else "FAIL"), ""])

    out = Path(args.out)
    if not out.is_absolute():
        out = root / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")

    sys.stdout.write("[verify_offline] " + summary + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
