#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验企业微信能力清单的完整性。

检查项：
1. 主表每个能力项固定 7 列：能力名 + 6 个数据列（接口路径、所需权限、调用频率限制、
   管理后台配置、个人信息字段、对接点），数据列均不得为空，字段与对接点不得合并；
2. 官方文档链接与抓取日期在独立的链接表（编号/官方文档链接/抓取日期）：每行都必须有
   https 链接与合法日期，21 行与主表编号一一对应，无重复、无遗漏、无多余；
3. 接口路径栏不得混排官方文档链接与日期；
4. 链接 doc id 与 scripts/wecom_paths.py 的映射一致（文档 id ↔ 接口语义 ↔ 端点特征）；
5. 查阅日期合法且不晚于运行当天；编号唯一，分类覆盖 AUTH、CT、EC、MSG+CB、GRP、AR。

退出码：0 全部通过；1 存在缺失；2 文件或参数错误。
"""

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wecom_paths

ID_RE = re.compile(r"^((AUTH|CT|EC|MSG|TB|CB|GRP)-[0-9]{2}|AR)(?:\s+|$)")
DOC_RE = re.compile(r"https://developer\.work\.weixin\.qq\.com/document/path/([0-9]+)")
DATE_CELL_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
SEP_CELL_RE = re.compile(r"^:?-{3,}:?$")

DATA_COLS = 6
EXPECTED_COLS = 7
COLUMNS = [
    (0, "能力名"),
    (1, "接口路径"),
    (2, "所需权限"),
    (3, "调用频率限制"),
    (4, "管理后台配置"),
    (5, "个人信息字段"),
    (6, "对接点"),
]
MIN_CELL_CHARS = 4
MIN_ROWS = 21
CATEGORY_BY_PREFIX = {"AUTH": "AUTH", "CT": "CT", "EC": "EC", "MSG": "MSG+CB", "TB": "MSG+CB", "CB": "MSG+CB", "GRP": "GRP", "AR": "AR"}
MIN_BY_CATEGORY = {"AUTH": 1, "CT": 3, "EC": 7, "MSG+CB": 8, "GRP": 2}
AR_PII_ANCHORS = ("员工：", "外部：", "内容：", "敏感词", "员工个人知情同意")
AR_SDK_ANCHORS = ("GetChatData", "DecryptData", "SDK")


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


def row_id(cell):
    match = ID_RE.match(cell)
    return match.group(1) if match else None


def load(path):
    rows = []
    links = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.lstrip().startswith("|"):
            continue
        cells = split_row(line)
        if not cells or is_separator(cells):
            continue
        if cells[0] == "编号" or cells[0].startswith("---"):
            continue
        id_value = row_id(cells[0])
        if not id_value:
            continue
        if len(cells) == 3 and "https://" in cells[1]:
            links.append((number, cells))
            continue
        rows.append((number, cells))
    return rows, links


def validate(rows, links, today):
    findings = []
    seen = set()
    dup = []
    missing = 0
    path_mix = 0
    bad_cols = 0
    bad_date = 0
    path_mismatch = 0
    merged = 0
    ar_bad = 0
    pii_thin = 0
    grp_bad = 0
    ec_group_bad = 0
    ar_sdk_bad = 0
    freq_bad = 0

    for line_no, cells in rows:
        item = row_id(cells[0])
        problems = []
        if item in seen:
            dup.append(item)
            problems.append("编号重复")
        seen.add(item)

        if len(cells) != EXPECTED_COLS:
            problems.append("列数应为 7 列（编号 + 6 个数据列），实为 " + str(len(cells)))
            bad_cols += 1
        for index, name in COLUMNS:
            cell = cells[index] if index < len(cells) else ""
            if len(cell) < MIN_CELL_CHARS:
                problems.append("缺少" + name)
                missing += 1
        if item == "AR" and len(cells) > 5 and not all(anchor in cells[5] for anchor in AR_PII_ANCHORS):
            problems.append("AR 个人信息字段须按员工/外部/内容拆类并含员工个人知情同意")
            ar_bad += 1
        if item == "AR" and len(cells) > 1 and not all(anchor in cells[1] for anchor in AR_SDK_ANCHORS):
            problems.append("AR 接口路径须写 SDK GetChatData/DecryptData 机制")
            ar_sdk_bad += 1
        if item not in wecom_paths.PII_EXEMPT and len(cells) > 5 and not any(word in cells[5] for word in wecom_paths.PII_SENSITIVE):
            problems.append("个人信息字段只有标识，缺真实敏感字段")
            pii_thin += 1
        if item in wecom_paths.PII_REQUIRED and len(cells) > 5 and not all(word in cells[5] for word in wecom_paths.PII_REQUIRED[item]):
            problems.append("个人信息字段缺必含敏感字段: " + "/".join(wecom_paths.PII_REQUIRED[item]))
            pii_thin += 1
        if len(cells) == EXPECTED_COLS and (cells[5] == cells[6] or "对接点" in cells[5] or "个人信息字段" in cells[6]):
            problems.append("个人信息字段与对接点不得同列或合并")
            merged += 1

        path_cell = cells[1] if len(cells) > 1 else ""
        if DOC_RE.search(path_cell):
            problems.append("接口路径栏混入官方文档链接")
            path_mix += 1
        if (item.startswith(("CT-", "EC-", "GRP-")) or item in ("AR", "MSG-03")) and (len(cells) <= 3 or "次/分钟" not in cells[3] or cells[3].strip() == "90312"):
            problems.append("频率列须含明确值（次/分钟），不得裸 90312")
            freq_bad += 1
        if item.startswith("EC-") and "groupchat" in path_cell:
            problems.append("EC 分类含客户群接口，应独立为 GRP")
            ec_group_bad += 1
        if item.startswith("GRP-") and item not in ("GRP-01", "GRP-02"):
            problems.append("未知 GRP 编号")
            grp_bad += 1
        findings.append((item, problems))

    link_seen = {}
    for line_no, cells in links:
        item = row_id(cells[0])
        problems = []
        if item in link_seen:
            problems.append("链接表编号重复")
        link_seen[item] = (line_no, cells)
        match = DOC_RE.search(cells[1])
        if len(cells) != 3:
            problems.append("链接表应为 3 列")
        if not match:
            problems.append("链接表缺官方文档链接")
        date_text = cells[2] if len(cells) > 2 else ""
        if not DATE_CELL_RE.match(date_text):
            problems.append("链接表抓取日期格式错误")
            bad_date += 1
        else:
            parsed = parse_date(date_text)
            if parsed is None:
                problems.append("抓取日期非法")
                bad_date += 1
            elif parsed > today:
                problems.append("抓取日期晚于运行当天")
                bad_date += 1
            elif parsed < dt.date(2020, 1, 1):
                problems.append("抓取日期早于 2020-01-01")
                bad_date += 1
        if match and item in wecom_paths.PATHS:
            doc_id = match.group(1)
            expected = wecom_paths.PATHS[item]["doc"]
            if doc_id != expected:
                problems.append("链接 doc id 与映射不符: 应为 " + expected)
                path_mismatch += 1
        findings.append((item + "（链接表）", problems))

    matrix_ids = [item for item, _ in findings if not item.endswith("（链接表）")]
    link_ids = [item for item in link_seen]
    missing_links = [item for item in matrix_ids if item not in link_seen]
    extra_links = [item for item in link_ids if item not in matrix_ids]
    for item in missing_links:
        findings.append((item + "（链接表）", ["链接表缺该编号"]))
    for item in extra_links:
        findings.append((item + "（链接表）", ["链接表多出主表没有的编号"]))

    counts = {}
    for item in matrix_ids:
        prefix = item.split("-")[0]
        key = CATEGORY_BY_PREFIX.get(prefix, prefix)
        counts[key] = counts.get(key, 0) + 1

    coverage = []
    for key, need in MIN_BY_CATEGORY.items():
        have = counts.get(key, 0)
        if have < need:
            coverage.append(key + "=" + str(have) + "/" + str(need))

    failed = (
        missing > 0
        or bad_cols > 0
        or path_mix > 0
        or path_mismatch > 0
        or bad_date > 0
        or merged > 0
        or ar_bad > 0
        or pii_thin > 0
        or bool(dup)
        or len(matrix_ids) != MIN_ROWS
        or counts != MIN_BY_CATEGORY
        or bool(missing_links)
        or bool(extra_links)
        or bool(coverage)
        or grp_bad > 0
        or ec_group_bad > 0
        or ar_sdk_bad > 0
        or freq_bad > 0
    )
    stats = {
        "rows": len(matrix_ids),
        "cols": EXPECTED_COLS,
        "missing": missing,
        "bad_cols": bad_cols,
        "path_mix": path_mix,
        "path_mismatch": path_mismatch,
        "bad_date": bad_date,
        "merged": merged,
        "ar_bad": ar_bad,
        "pii_thin": pii_thin,
        "dup": len(dup),
        "link_rows": len(link_ids),
        "link_missing": len(missing_links),
        "link_extra": len(extra_links),
        "counts": counts,
        "coverage": coverage,
        "grp_bad": grp_bad,
        "ec_group_bad": ec_group_bad,
        "ar_sdk_bad": ar_sdk_bad,
        "freq_bad": freq_bad,
        "failed": failed,
    }
    return findings, stats


def render(path, findings, stats, today):
    lines = []
    lines.append("能力清单完整性校验")
    lines.append("文件: " + path.as_posix())
    lines.append("校验日期: " + today.isoformat())
    lines.append("规则: 主表每行 7 列（能力名 + 6 个数据列：接口路径/所需权限/频率限制/后台配置/个人信息字段/对接点）；字段与对接点不得合并；官方文档链接与抓取日期在独立链接表；接口路径栏不混排链接")
    lines.append("")
    for item, problems in findings:
        if problems:
            lines.append("[FAIL] " + item + " " + "；".join(problems))
        else:
            lines.append("[PASS] " + item)
    lines.append("")
    lines.append("主表行数: " + str(stats["rows"]))
    lines.append("主表列数: " + str(stats["cols"]))
    lines.append("列数异常: " + str(stats["bad_cols"]))
    lines.append("缺失栏: " + str(stats["missing"]))
    lines.append("路径栏混排: " + str(stats["path_mix"]))
    lines.append("文档 id 与接口语义错配: " + str(stats["path_mismatch"]))
    lines.append("链接表行数: " + str(stats["link_rows"]))
    lines.append("链接表缺编号: " + str(stats["link_missing"]))
    lines.append("链接表多余编号: " + str(stats["link_extra"]))
    lines.append("日期异常: " + str(stats["bad_date"]))
    lines.append("字段与对接点合并: " + str(stats["merged"]))
    lines.append("AR 字段未按身份拆类: " + str(stats["ar_bad"]))
    lines.append("个人信息字段只有标识: " + str(stats["pii_thin"]))
    lines.append("重复编号: " + str(stats["dup"]))
    lines.append("分类统计: " + " ".join(key + "=" + str(stats["counts"].get(key, 0)) for key in MIN_BY_CATEGORY))
    lines.append("类别数: " + str(len(MIN_BY_CATEGORY)))
    lines.append("GRP 异常: " + str(stats["grp_bad"]))
    lines.append("EC 群接口残留: " + str(stats["ec_group_bad"]))
    lines.append("AR 缺 SDK 机制: " + str(stats["ar_sdk_bad"]))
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

    rows, links = load(path)
    text = path.read_text(encoding="utf-8")
    stats = {"ar_section": 1 if "会话内容存档（专项" in text else 0,
             "grp_separate": 1 if re.search(r"^## \d+\. 客户群", text, re.M) else 0}
    findings, stats = validate(rows, links, today)
    text = path.read_text(encoding="utf-8")
    stats["ar_section"] = 1 if "会话内容存档（专项" in text else 0
    stats["grp_under_ec"] = 1 if re.search(r"^### 3\.3 客户群", text, re.M) else 0
    stats["grp_own_cat"] = 1 if re.search(r"^## \d+\. 客户群", text, re.M) else 0
    _ar = re.search(r"会话内容存档（专项(.*?)(?=^## |\Z)", text, re.S | re.M)
    stats["ar_table"] = 1 if _ar and "| 能力名 |" in _ar.group(1) else 0
    if stats["ar_section"] != 1 or stats["ar_table"] != 0 or stats["grp_under_ec"] != 1 or stats["grp_own_cat"] != 0:
        stats["failed"] = True
    report = render(path, findings, stats, today)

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
        body.append("COLS=" + str(stats["cols"]))
        body.append("DATA_COLS=6")
        body.append("CATEGORIES=6")
        body.append("GRP=" + str(stats["counts"].get("GRP", 0)))
        body.append("EC_GROUP=" + str(stats["ec_group_bad"]))
        body.append("AR_SDK=" + str(stats["ar_sdk_bad"]))
        body.append("LINK_ROWS=" + str(stats["link_rows"]))
        body.append("RESULT=" + ("PASS" if not stats["failed"] else "FAIL"))
        stats_path.write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")

    summary = "[check_matrix] rows={0} cols={1} data_cols=6 bad_cols={2} missing={3} path_mix={4} doc_mismatch={5} link_rows={6} link_missing={7} link_extra={8} bad_date={9} dup={10} merged={11} ar_bad={12} pii_thin={13} categories=6 grp={14} ec_group={15} ar_sdk={16} ar_section={17} grp_under_ec={18} grp_own_cat={19} freq_bad={20} ar_table={21} result={22}".format(
        stats["rows"], stats["cols"], stats["bad_cols"], stats["missing"], stats["path_mix"], stats["path_mismatch"],
        stats["link_rows"], stats["link_missing"], stats["link_extra"], stats["bad_date"], stats["dup"], stats["merged"], stats["ar_bad"], stats["pii_thin"],
        stats["counts"].get("GRP", 0), stats["ec_group_bad"], stats["ar_sdk_bad"], stats["ar_section"], stats["grp_under_ec"], stats["grp_own_cat"], stats["freq_bad"], stats["ar_table"],
        "PASS" if not stats["failed"] else "FAIL",
    )
    sys.stdout.write(summary + "\n")
    return 0 if not stats["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
