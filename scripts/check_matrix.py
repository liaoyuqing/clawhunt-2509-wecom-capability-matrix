#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验九列合并主表：22 行（21 能力 + AR-01）、每行 9 格、链接与日期非空、编号唯一、doc id 与映射一致。

用法:
  python scripts/check_matrix.py --file docs/capability-matrix.md \
      --out docs/checks/matrix-check.txt --stats docs/checks/row-count.txt

退出码：0 通过；1 有问题；2 参数/输入错误。
"""

import argparse
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wecom_paths

HEAD = ("编号+能力名", "接口路径", "所需权限", "频率限制", "后台配置", "个人信息字段", "对接点", "官方文档链接", "复核日期")
COLS = len(HEAD)
MAIN_ROWS = 21
AR_ID = "AR-01"
PLACEHOLDER = "无官方文档（自研接口桩）"
ID_RE = re.compile(r"^([A-Z]+)-([0-9]{2})\s+(.+)$")
DOC_RE = re.compile(r"^https://developer\.work\.weixin\.qq\.com/document/path/([0-9]{5,6})$")
DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
CATEGORY = {"AUTH": "AUTH", "CT": "CT", "EC": "EC", "GRP": "EC", "MSG": "MSG", "TB": "TB", "CB": "CB", "AR": "AR"}
CATS = ("AUTH", "CT", "EC", "MSG", "TB", "CB")


def split_row(line):
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def parse_table(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip().startswith("|") and "官方文档链接" in line and "复核日期" in line:
            start = index
            break
    if start is None:
        return None, []
    header = split_row(lines[start])
    rows = []
    index = start + 1
    while index < len(lines):
        line = lines[index]
        if not line.strip().startswith("|"):
            break
        cells = split_row(line)
        if all(set(cell) <= set("-: ") for cell in cells):
            index += 1
            continue
        rows.append((index + 1, cells))
        index += 1
    return header, rows


def parse_date(text):
    match = DATE_RE.match(text)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    try:
        return datetime.date(year, month, day)
    except ValueError:
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="校验九列合并主表")
    parser.add_argument("--file", default="docs/capability-matrix.md")
    parser.add_argument("--out", default="docs/checks/matrix-check.txt")
    parser.add_argument("--stats", default="docs/checks/row-count.txt")
    parser.add_argument("--today", default=None, help="YYYY-MM-DD，默认取本机日期")
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.is_file():
        sys.stderr.write("[check_matrix] file not found: " + str(path) + "\n")
        return 2
    today = datetime.date.today()
    if args.today:
        parsed = parse_date(args.today)
        if parsed is None:
            sys.stderr.write("[check_matrix] invalid --today value\n")
            return 2
        today = parsed

    header, rows = parse_table(path)
    lines = ["九列合并主表校验（离线）", "文件: " + path.as_posix(), ""]
    problems = []
    if header is None:
        sys.stderr.write("[check_matrix] 未找到九列表头（须含官方文档链接与复核日期）\n")
        return 1
    if tuple(header) != HEAD:
        problems.append("表头不是 9 格标准列: " + "|".join(header))
    ids = []
    cats = set()
    grp = 0
    link_rows = 0
    link_none = 0
    bad_date = 0
    doc_mismatch = 0
    path_mix = 0
    for number, cells in rows:
        if len(cells) != COLS:
            problems.append("行 {0} 不是 {1} 格，实为 {2}".format(number, COLS, len(cells)))
            continue
        head = ID_RE.match(cells[0])
        if not head:
            problems.append("行 {0} 编号格式不对: {1}".format(number, cells[0]))
            continue
        row_id = head.group(1) + "-" + head.group(2)
        if row_id in ids:
            problems.append("重复编号: " + row_id)
        ids.append(row_id)
        prefix = head.group(1)
        if prefix not in CATEGORY:
            problems.append("未知分类前缀: " + prefix)
        if prefix == "GRP":
            grp += 1
        cats.add(CATEGORY.get(prefix, prefix))
        link = cells[7]
        if "http" in cells[1]:
            problems.append("接口路径栏混入链接: " + row_id)
            path_mix += 1
        expected = wecom_paths.expected_doc(row_id)
        doc_id = None
        if expected is None:
            if not link.startswith(PLACEHOLDER):
                problems.append("无官方文档行链接栏应写占位文本: " + row_id + "（" + link + "）")
            link_none += 1
        else:
            match = DOC_RE.match(link)
            if not match:
                problems.append("链接栏不是合法官方文档链接: " + row_id + "（" + link + "）")
            else:
                link_rows += 1
                doc_id = match.group(1)
                if doc_id != expected:
                    problems.append("doc id 与映射不符: " + row_id + " 应为 " + expected + "，实为 " + doc_id)
                    doc_mismatch += 1
        for problem in wecom_paths.check_row(row_id, doc_id, cells[1]):
            problems.append(problem)
        parsed = parse_date(cells[8])
        if parsed is None:
            problems.append("复核日期格式不对: " + row_id + "（" + cells[8] + "）")
            bad_date += 1
        elif parsed > today:
            problems.append("复核日期晚于今天: " + row_id + "（" + cells[8] + "）")
            bad_date += 1

    main_ids = [item for item in ids if item != AR_ID]
    if len(rows) != MAIN_ROWS + 1:
        problems.append("总行数应为 22，实为 " + str(len(rows)))
    if len(main_ids) != MAIN_ROWS:
        problems.append("能力行应为 21，实为 " + str(len(main_ids)))
    if ids.count(AR_ID) != 1:
        problems.append("AR-01 在表内出现次数应为 1，实为 " + str(ids.count(AR_ID)))
    missing = [item for item in wecom_paths.PATHS if item not in ids]
    extra = [item for item in ids if item not in wecom_paths.PATHS]
    for item in missing:
        problems.append("缺编号: " + item)
    for item in extra:
        problems.append("多编号: " + item)
    for cat in CATS:
        if cat not in cats:
            problems.append("缺能力类: " + cat)
    if grp != 2:
        problems.append("客户群行应为 2（EC 内含），实为 " + str(grp))

    for problem in problems:
        lines.append("[bad] " + problem)
    summary = ("rows={0} cols={1} main={2} ar_row={3} links={4} link_none={5} doc_mismatch={6} "
               "bad_date={7} dup={8} path_mix={9} cats={10} grp={11} ar_in_table={12} result={13}").format(
        len(rows), COLS, len(main_ids), ids.count(AR_ID), link_rows, link_none, doc_mismatch,
        bad_date, len(ids) - len(set(ids)), path_mix, len([c for c in CATS if c in cats]), grp,
        ids.count(AR_ID), "PASS" if not problems else "FAIL")
    lines.extend(["", "合计: " + summary])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    stats = Path(args.stats)
    stats.parent.mkdir(parents=True, exist_ok=True)
    stats.write_text(
        "TOTAL={0}\nCOLS={1}\nMAIN={2}\nAR_ROW={3}\nLINK_ROWS={4}\nLINK_NONE={5}\nBAD_DATE={6}\nDUP={7}\n".format(
            len(rows), COLS, len(main_ids), ids.count(AR_ID), link_rows, link_none, bad_date,
            len(ids) - len(set(ids))),
        encoding="utf-8", newline="\n")
    sys.stdout.write("[check_matrix] " + summary + "\n")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
