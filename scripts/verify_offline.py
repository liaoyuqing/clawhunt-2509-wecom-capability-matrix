#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线校验企业微信能力清单，不联网、不依赖第三方库。

断言：主表 21 行、每行 8 列（编号 + 6 个必填栏 + 官方文档与查阅日期栏）、6 栏非空、编号前缀合法且唯一、
每行第 8 列同时含企业微信官方文档链接与查阅日期（YYYY-MM-DD），接口路径栏不再混排文档与日期，
链接域名限定 developer.work.weixin.qq.com，日期合法，文档号为 5-6 位数字。
退出码：0 通过；1 校验失败；2 文件或参数错误。
"""

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ID_RE = re.compile(r"^((AUTH|CT|EC|MSG|TB|CB)-[0-9]{2}|AR)$")
DOC_RE = re.compile(r"https://developer\.work\.weixin\.qq\.com/document/path/([0-9]+)")
DOC_ID_RE = re.compile(r"^[0-9]{5,6}$")
DATE_RE = re.compile(r"查阅 ([0-9]{4})-([0-9]{2})-([0-9]{2})")
EXPECTED_ROWS = 21
EXPECTED_COLS = 8
MIN_CELL_CHARS = 4
PATH_COL = 1
DOC_COL = 7
REQUIRED_COLS = [
    (1, "接口路径"),
    (2, "应用类型与权限"),
    (3, "调用频率限制"),
    (4, "管理后台配置"),
    (5, "个人信息字段"),
    (6, "一期对接点"),
]
CATEGORIES = ("AUTH", "CT", "EC", "MSG", "TB", "CB", "AR")


def split_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_date(year, month, day):
    try:
        dt.date(int(year), int(month), int(day))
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
    path_mix = 0
    no_doc = 0
    no_date = 0
    bad_link = 0
    bad_date = 0
    bad_doc_id = 0
    dup = 0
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
        path_cell = cells[PATH_COL]
        doc_cell = cells[DOC_COL]
        if DOC_RE.search(path_cell):
            path_mix += 1
            sys.stderr.write("[verify_offline] 接口路径栏混入官方文档: " + row_id + "\n")
        doc_match = DOC_RE.search(doc_cell)
        if not doc_match:
            no_doc += 1
            bad_link += 1
            sys.stderr.write("[verify_offline] 文档栏缺官方文档: " + row_id + "\n")
        elif not DOC_ID_RE.match(doc_match.group(1)):
            bad_doc_id += 1
            bad_link += 1
            sys.stderr.write("[verify_offline] 文档号非 5-6 位数字: " + row_id + "\n")
        match = DATE_RE.search(doc_cell)
        if not match:
            no_date += 1
            bad_date += 1
            sys.stderr.write("[verify_offline] 文档栏缺查阅日期: " + row_id + "\n")
        elif not parse_date(match.group(1), match.group(2), match.group(3)):
            bad_date += 1

    categories_ok = set(category_count) == set(CATEGORIES)
    passed = (
        len(rows) == EXPECTED_ROWS
        and bad_cols == 0
        and missing == 0
        and path_mix == 0
        and no_doc == 0
        and no_date == 0
        and dup == 0
        and bad_link == 0
        and bad_date == 0
        and bad_doc_id == 0
        and categories_ok
    )

    summary = (
        "rows={0} cols={1} missing={2} doc_link={3} doc_date={4} path_mix={5} dup={6} bad_link={7} bad_date={8} doc_id={9} result={10}"
    ).format(
        len(rows),
        EXPECTED_COLS,
        missing,
        no_doc,
        no_date,
        path_mix,
        dup,
        bad_link,
        bad_date,
        bad_doc_id,
        "PASS" if passed else "FAIL",
    )

    lines = [
        "离线校验（不联网，纯标准库）",
        "数据源: " + args.matrix,
        "行数: " + str(len(rows)),
        "列数异常: " + str(bad_cols),
        "缺失栏: " + str(missing),
        "文档栏缺官方文档: " + str(no_doc),
        "文档栏缺查阅日期: " + str(no_date),
        "接口路径栏混入文档: " + str(path_mix),
        "重复编号: " + str(dup),
        "坏链接: " + str(bad_link),
        "日期异常: " + str(bad_date),
        "文档号异常: " + str(bad_doc_id),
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
