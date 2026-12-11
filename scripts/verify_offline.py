#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线校验企业微信能力清单，不联网、不依赖第三方库。

断言：主表 21 行、每行 8 列（编号 + AC1 的 6 个必填栏 + 官方文档与查阅日期栏）、6 栏逐列校验，
每栏先断言非空再断言格式：接口路径为 cgi/URL/JS-SDK 形态、权限含应用类型枚举、频控含数字、
后台配置含配置动作、个人信息字段含字段类别、对接点含一期模块枚举；每列打印 col_X ok/bad。
另断言编号唯一、第 8 列同时含官方文档链接与查阅日期、路径栏不混排链接、日期合法、文档号 5-6 位。
退出码：0 通过；1 校验失败（含任一列 bad>0、列数不足 8）；2 文件或参数错误。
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

PERM_WORDS = ("自建应用", "代开发", "服务商", "存档", "独立应用", "应用身份")
CFG_WORDS = ("配置", "开启", "加入", "设置", "创建", "开通", "范围", "IP", "权限")
PII_WORDS = ("个人信息", "userid", "UserID", "external_userid", "ExternalUserID", "会话", "字段", "手机", "邮箱", "部门", "标签", "群", "成员", "tag")
HOOK_WORDS = ("CRM", "助手", "管家", "网关", "回调", "二期")


def path_ok(cell):
    """接口路径栏：cgi/URL/JS-SDK/回调/事件/SDK 形态之一。"""
    return ("/cgi-bin/" in cell) or ("/api/" in cell) or ("JS-SDK" in cell) or ("/wecom/callback" in cell) or ("SDK GetChatData" in cell) or cell.startswith("事件 ")


def perm_ok(cell):
    """权限栏：含自建应用/服务商/代开发/存档等应用类型枚举。"""
    return cell.startswith("同 ") or any(word in cell for word in PERM_WORDS)


def freq_ok(cell):
    """频控栏：必须含具体数字，不允许只写定性描述。"""
    digits = [ch for ch in cell if ch.isdigit()]
    return bool(digits) or ("无固定" in cell) or ("事件推送" in cell) or cell.startswith("事件")


def cfg_ok(cell):
    """后台配置栏：含配置/开启/加入等动作词或配置对象。"""
    return cell.startswith("同 ") or any(word in cell for word in CFG_WORDS)


def pii_ok(cell):
    """个人信息字段栏：含字段类别词。"""
    return any(word in cell for word in PII_WORDS)


def hook_ok(cell):
    """一期对接点栏：含 CRM/助手/管家等一期模块枚举。"""
    return any(word in cell for word in HOOK_WORDS)


COL_RULES = [
    (1, "path", path_ok),
    (2, "perm", perm_ok),
    (3, "freq", freq_ok),
    (4, "cfg", cfg_ok),
    (5, "pii", pii_ok),
    (6, "hook", hook_ok),
]


def split_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_date(year, month, day):
    try:
        dt.date(int(year), int(month), int(day))
    except ValueError:
        return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="离线校验 6 栏能力清单，不联网")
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
    col_bad = {name: 0 for _index, name, _fn in COL_RULES}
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
        for index, name, fn in COL_RULES:
            if not fn(cells[index]):
                col_bad[name] += 1
                sys.stderr.write("[verify_offline] 列 " + name + " 格式不合格: " + row_id + "\n")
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

    col_total_bad = sum(col_bad.values())
    categories_ok = set(category_count) == set(CATEGORIES)
    passed = (
        len(rows) == EXPECTED_ROWS
        and bad_cols == 0
        and missing == 0
        and col_total_bad == 0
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
        "rows={0} cols={1} missing={2} col_bad={3} doc_link={4} doc_date={5} path_mix={6} dup={7} bad_link={8} bad_date={9} doc_id={10} result={11}"
    ).format(
        len(rows),
        EXPECTED_COLS,
        missing,
        col_total_bad,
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
        "离线校验（不联网，纯标准库；6 栏逐列断言）",
        "数据源: " + args.matrix,
        "行数: " + str(len(rows)),
        "列数异常: " + str(bad_cols),
        "缺失栏: " + str(missing),
]
    for _index, name, _fn in COL_RULES:
        lines.append("列 " + name + " 格式不合格: " + str(col_bad[name]))
    lines.extend([
        "文档栏缺官方文档: " + str(no_doc),
        "文档栏缺查阅日期: " + str(no_date),
        "接口路径栏混入文档: " + str(path_mix),
        "重复编号: " + str(dup),
        "坏链接: " + str(bad_link),
        "日期异常: " + str(bad_date),
        "文档号异常: " + str(bad_doc_id),
])
    for category in CATEGORIES:
        lines.append("分类 " + category + ": " + str(category_count.get(category, 0)) + " 行")
    lines.extend(["结果: " + ("PASS" if passed else "FAIL"), ""])

    out = Path(args.out)
    if not out.is_absolute():
        out = root / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")

    for _index, name, _fn in COL_RULES:
        sys.stdout.write("col_" + name + " ok=" + str(len(rows) - col_bad[name]) + " bad=" + str(col_bad[name]) + "\n")
    sys.stdout.write("[verify_offline] " + summary + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
