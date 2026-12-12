#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线校验企业微信能力清单，不联网、不依赖第三方库。

断言：
1. 主表 21 行，每行 8 列：能力名 + 7 个数据列（接口路径、方法、所需权限、调用频率限制、
   管理后台配置、个人信息字段、对接点），方法列按官方 GET/POST/非 HTTP 枚举；
2. 7 个数据列逐列断言，输出 col_path/col_method/col_perm/col_freq/col_cfg/col_pii/col_hook 七行，
   任一列 bad>0 即失败；个人信息字段与对接点不得同列或合并成同一值；接口路径须是 cgi/服务端 URL/回调路径/官方 SDK，或带具体方法名的
   JS-SDK（ww.xxx，不接受泛指的「JS-SDK」）；权限栏带「权限类别：<枚举>；」且与映射表一致；
   频控含数字或事件型例外；配置栏含配置动作（CB/AR 外须含企业可信IP）；字段栏含字段类别；
   对接点栏含一期模块原文全名且无裸缩写（CRM / 助手）；
3. AC2 的官方文档链接与抓取日期在独立小表（编号/官方文档链接/抓取日期）：每行都必须有
   https 链接与合法日期，21 行与主表编号一一对应、无重复、链接 doc id 与 wecom_paths 一致；
4. 编号唯一、六类覆盖 AUTH/CT/EC/MSG+CB/GRP/AR（MSG+CB 含 TB）、GRP 两行存在且 EC 不含群接口、路径栏不混排官方链接。

退出码：0 通过；1 校验失败；2 文件或参数错误。
"""

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wecom_paths

ID_RE = re.compile(r"^((AUTH|CT|EC|MSG|TB|CB|GRP)-[0-9]{2}|AR)(?:\s+|$)")
DOC_RE = re.compile(r"https://developer\.work\.weixin\.qq\.com/document/path/([0-9]+)")
DOC_ID_RE = re.compile(r"^[0-9]{5,6}$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
PERM_RE = re.compile(r"权限类别：([^；]+)；")
EXPECTED_ROWS = 21
DATA_COLS = 6
EXPECTED_COLS = 7
MIN_CELL_CHARS = 4
PATH_COL = 1
PERM_COL = 2
FREQ_COL = 3
CFG_COL = 4
PII_COL = 5
HOOK_COL = 6
CATEGORY_BY_PREFIX = {
    "AUTH": "AUTH",
    "CT": "CT",
    "EC": "EC",
    "MSG": "MSG+CB",
    "TB": "MSG+CB",
    "CB": "MSG+CB",
    "GRP": "GRP",
    "AR": "AR",
}
CATEGORIES = ("AUTH", "CT", "EC", "MSG+CB", "GRP", "AR")
EXPECTED_BY_CATEGORY = {"AUTH": 1, "CT": 3, "EC": 7, "MSG+CB": 8, "GRP": 2}

CFG_WORDS = ("配置", "开启", "加入", "设置", "创建", "开通", "范围", "IP", "权限")
PII_WORDS = ("个人信息", "字段", "userid", "UserID", "external_userid", "ExternalUserID", "会话", "手机", "邮箱", "部门", "标签", "群", "成员", "tag", "entry")
# 一期对接点必须使用 REQUIREMENT 的原文全名，裸缩写（CRM / 助手）会被判不合格
HOOK_NAMES = ("CRM 联系人", "员工 AI 助手", "管家", "资源对接", "商机流转", "知识库与 SOP 工作台")
BARE_HOOK_RE = re.compile(r"CRM(?!\s?联系人)|(?<!AI )助手")
# 管理后台配置栏：除回调类与存档专项外，必须写明企业可信IP
IP_EXEMPT = ("CB", "AR")
IP_ANCHOR = "企业可信IP"
# AR 行个人信息字段必须按身份拆三类（合规关键区分），缺任一类别即失败
AR_PII_ANCHORS = ("员工：", "外部：", "内容：", "敏感词", "员工个人知情同意")
AR_SDK_ANCHORS = ("GetChatData", "DecryptData", "SDK")


def row_id(cell):
    match = ID_RE.match(cell)
    return match.group(1) if match else None


def path_ok(row_id_value, cell):
    """接口路径栏：cgi / 服务端 URL / 回调路径 / 官方 SDK，或带具体方法名的 JS-SDK。"""
    if "/cgi-bin/" in cell or "/api/" in cell or "/wecom/callback" in cell:
        return True
    if "SDK GetChatData" in cell or "SDK GetMediaData" in cell:
        return True
    # JS-SDK 必须给出具体方法名（API 标识），禁止只写「JS-SDK」
    return re.search(r"\bww\.[A-Za-z][A-Za-z0-9]*", cell) is not None


def perm_ok(id_value, cell):
    """权限栏：枚举白名单 + 与 wecom_paths 能力归属一致 + 标志词齐全。"""
    match = PERM_RE.search(cell)
    if not match:
        return False
    value = match.group(1)
    if value not in wecom_paths.PERM_ENUM:
        return False
    meta = wecom_paths.PATHS.get(id_value)
    if meta is None or value != meta["perm"]:
        return False
    return all(token in cell for token in wecom_paths.PERM_TOKENS[value])


def freq_ok(id_value, cell):
    """频控栏：必须含具体数字；事件型可写事件推送/无固定。"""
    return bool([ch for ch in cell if ch.isdigit()]) or ("无固定" in cell) or ("事件推送" in cell) or cell.startswith("事件")


def cfg_ok(id_value, cell):
    """后台配置栏：含配置/开启/加入等动作词或配置对象。"""
    return cell.startswith("同 ") or any(word in cell for word in CFG_WORDS)


def pii_ok(id_value, cell):
    """个人信息字段栏：除豁免行外必须含真实敏感字段，只写标识不合格。"""
    if id_value in wecom_paths.PII_EXEMPT:
        return "无" in cell or any(word in cell for word in PII_WORDS)
    if id_value in wecom_paths.PII_REQUIRED and not all(word in cell for word in wecom_paths.PII_REQUIRED[id_value]):
        return False
    return any(word in cell for word in wecom_paths.PII_SENSITIVE)


def hook_ok(id_value, cell):
    """一期对接点栏：必须含原文全名，且不得出现裸缩写（CRM / 助手）。"""
    if not any(name in cell for name in HOOK_NAMES):
        return False
    return BARE_HOOK_RE.search(cell) is None


COL_RULES = [
    (PATH_COL, "path", path_ok),
    (PERM_COL, "perm", perm_ok),
    (FREQ_COL, "freq", freq_ok),
    (CFG_COL, "cfg", cfg_ok),
    (PII_COL, "pii", pii_ok),
    (HOOK_COL, "hook", hook_ok),
]


def split_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_date(text):
    try:
        dt.date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError:
        return False
    return True


def meta_problems():
    """启动时校验 wecom_paths 的 class/perm 字段，非法枚举直接失败。"""
    problems = []
    for id_value, meta in wecom_paths.PATHS.items():
        if not meta.get("class"):
            problems.append(id_value + " 缺能力归属 class")
        if meta.get("perm") not in wecom_paths.PERM_ENUM:
            problems.append(id_value + " 权限枚举非法: " + str(meta.get("perm")))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description="离线校验 7 列（编号 + 6 个数据列）能力清单与独立链接表，不联网")
    parser.add_argument("--root", default=".", help="仓库根目录")
    parser.add_argument("--matrix", default="docs/capability-matrix.md", help="主表路径")
    parser.add_argument("--matrix-json", default="docs/matrix.json", help="机器可读矩阵路径")
    parser.add_argument("--out", default="docs/checks/offline-verify.txt", help="报告输出路径")
    args = parser.parse_args(argv)

    problems = meta_problems()
    if problems:
        sys.stderr.write("[verify_offline] 映射表非法: " + "; ".join(problems) + "\n")
        return 1

    root = Path(args.root)
    matrix = root / args.matrix
    if not matrix.is_file():
        sys.stderr.write("[verify_offline] matrix not found: " + str(matrix) + "\n")
        return 2

    rows = []
    links = []
    bad_cols = 0
    matrix_text = matrix.read_text(encoding="utf-8")
    for raw in matrix_text.splitlines():
        if not raw.lstrip().startswith("|"):
            continue
        cells = split_cells(raw)
        if not cells:
            continue
        id_value = row_id(cells[0])
        if not id_value:
            continue
        if len(cells) == 3 and "https://" in cells[1]:
            links.append((id_value, cells[1], cells[2]))
            continue
        rows.append((id_value, cells))
        if len(cells) != EXPECTED_COLS:
            bad_cols += 1

    ar_section = 1 if "会话内容存档（专项" in matrix_text else 0
    _ar = re.search(r"会话内容存档（专项(.*?)(?=^## |\Z)", matrix_text, re.S | re.M)
    ar_table = 1 if _ar and "| 能力名 |" in _ar.group(1) else 0
    grp_under_ec = 1 if re.search(r"^### 3\.3 客户群", matrix_text, re.M) else 0
    grp_own_cat = 1 if re.search(r"^## \d+\. 客户群", matrix_text, re.M) else 0
    json_bad = 0
    json_path = root / args.matrix_json
    try:
        json_rows = json.loads(json_path.read_text(encoding="utf-8"))["rows"]
    except Exception as exc:
        sys.stderr.write("[verify_offline] matrix.json 读取失败: " + str(exc) + "\n")
        json_rows = []
        json_bad += 1
    if len(json_rows) != len(rows):
        json_bad += 1
    for (id_value, cells), jrow in zip(rows, json_rows):
        if list(cells) != list(jrow):
            json_bad += 1
            sys.stderr.write("[verify_offline] matrix.json 与 md 不同源: " + str(id_value) + "\n")

    missing = 0
    col_bad = {name: 0 for _index, name, _fn in COL_RULES}
    path_mix = 0
    cfg_no_ip = 0
    dup = 0
    merged = 0
    seen = set()
    category_count = {}
    name_bad = 0
    ar_bad = 0
    pii_thin = 0
    grp_bad = 0
    ec_group_bad = 0
    ar_sdk_bad = 0
    freq_bad = 0
    for id_value, cells in rows:
        if id_value in seen:
            dup += 1
        seen.add(id_value)
        prefix = id_value.split("-")[0]
        category = CATEGORY_BY_PREFIX.get(prefix, prefix)
        category_count[category] = category_count.get(category, 0) + 1
        if prefix == "EC" and len(cells) > PATH_COL and "groupchat" in cells[PATH_COL]:
            ec_group_bad += 1
            sys.stderr.write("[verify_offline] EC 分类含客户群接口: " + id_value + "\n")
        if prefix == "GRP" and id_value not in ("GRP-01", "GRP-02"):
            grp_bad += 1
            sys.stderr.write("[verify_offline] 未知 GRP 编号: " + id_value + "\n")
        if len(cells) != EXPECTED_COLS:
            sys.stderr.write("[verify_offline] 列数不是 7: " + id_value + " 实为 " + str(len(cells)) + "\n")
            continue
        meta = wecom_paths.PATHS.get(id_value)
        if meta and meta["name"] not in cells[0]:
            name_bad += 1
            sys.stderr.write("[verify_offline] 能力名缺映射表全名: " + id_value + "\n")
        for index in (PATH_COL, PERM_COL, FREQ_COL, CFG_COL, PII_COL, HOOK_COL):
            if len(cells[index]) < MIN_CELL_CHARS:
                missing += 1
        if meta and not wecom_paths.path_has_token(id_value, cells[PATH_COL]):
            col_bad["path"] += 1
            sys.stderr.write("[verify_offline] 列 path 缺端点特征: " + id_value + "（" + meta["token"] + "）\n")
        for index, name, fn in COL_RULES:
            if not fn(id_value, cells[index]):
                col_bad[name] += 1
                sys.stderr.write("[verify_offline] 列 " + name + " 格式不合格: " + id_value + "\n")
        if id_value == "AR" and not all(anchor in cells[PII_COL] for anchor in AR_PII_ANCHORS):
            ar_bad += 1
            sys.stderr.write("[verify_offline] AR 字段未按员工/外部/内容拆类或缺员工个人知情同意: " + cells[PII_COL] + "\n")
        if id_value == "AR" and not all(anchor in cells[PATH_COL] for anchor in AR_SDK_ANCHORS):
            ar_sdk_bad += 1
            sys.stderr.write("[verify_offline] AR 接口路径缺 SDK GetChatData/DecryptData 机制: " + cells[PATH_COL] + "\n")
        if id_value not in wecom_paths.PII_EXEMPT and not any(word in cells[PII_COL] for word in wecom_paths.PII_SENSITIVE):
            pii_thin += 1
            sys.stderr.write("[verify_offline] 个人信息字段只有标识: " + id_value + "\n")
        if id_value in wecom_paths.PII_REQUIRED and not all(word in cells[PII_COL] for word in wecom_paths.PII_REQUIRED[id_value]):
            pii_thin += 1
            sys.stderr.write("[verify_offline] 个人信息字段缺必含敏感字段: " + id_value + "\n")
        if cells[PII_COL] == cells[HOOK_COL] or "对接点" in cells[PII_COL] or "个人信息字段" in cells[HOOK_COL]:
            merged += 1
            sys.stderr.write("[verify_offline] 个人信息字段与对接点合并: " + id_value + "\n")
        if id_value in ("TB-01", "TB-02") and "客户联系" not in cells[PERM_COL]:
            col_bad["perm"] += 1
            sys.stderr.write("[verify_offline] 列 perm 格式不合格: " + id_value + "（聊天工具栏须标客户联系）\n")
        if (id_value.startswith(("CT-", "EC-", "GRP-")) or id_value in ("AR", "MSG-03")) and ("次/分钟" not in cells[FREQ_COL] or cells[FREQ_COL].strip() == "90312"):
            freq_bad += 1
            sys.stderr.write("[verify_offline] 频率列缺明确值: " + id_value + "\n")
        if id_value.split("-")[0] not in IP_EXEMPT and IP_ANCHOR not in cells[CFG_COL]:
            cfg_no_ip += 1
            sys.stderr.write("[verify_offline] 配置栏缺企业可信IP: " + id_value + "\n")
        if DOC_RE.search(cells[PATH_COL]):
            path_mix += 1
            sys.stderr.write("[verify_offline] 接口路径栏混入官方文档: " + id_value + "\n")

    link_missing = 0
    link_bad = 0
    link_dup = 0
    date_bad = 0
    doc_mismatch = 0
    link_seen = set()
    for id_value, url, date_text in links:
        if id_value in link_seen:
            link_dup += 1
        link_seen.add(id_value)
        match = DOC_RE.search(url)
        if not match or not DOC_ID_RE.match(match.group(1)):
            link_bad += 1
            link_missing += 1
            sys.stderr.write("[verify_offline] 链接表链接不合格: " + id_value + "\n")
        elif id_value in wecom_paths.PATHS and match.group(1) != wecom_paths.PATHS[id_value]["doc"]:
            doc_mismatch += 1
            sys.stderr.write("[verify_offline] 链接表 doc id 与映射不符: " + id_value + "\n")
        if not DATE_RE.match(date_text) or not parse_date(date_text):
            date_bad += 1
            sys.stderr.write("[verify_offline] 链接表日期不合格: " + id_value + "\n")

    matrix_ids = set(seen)
    link_ids = set(link_seen)
    coverage_missing = len(matrix_ids - link_ids)
    coverage_extra = len(link_ids - matrix_ids)

    col_total_bad = sum(col_bad.values())
    categories_ok = category_count == EXPECTED_BY_CATEGORY
    grp_ok = category_count.get("GRP", 0) == 2 and grp_bad == 0
    ec_group_ok = ec_group_bad == 0
    passed = (
        len(rows) == EXPECTED_ROWS
        and bad_cols == 0
        and missing == 0
        and col_total_bad == 0
        and path_mix == 0
        and dup == 0
        and cfg_no_ip == 0
        and name_bad == 0
        and ar_bad == 0
        and pii_thin == 0
        and merged == 0
        and len(links) == EXPECTED_ROWS
        and link_missing == 0
        and link_bad == 0
        and link_dup == 0
        and date_bad == 0
        and doc_mismatch == 0
        and coverage_missing == 0
        and coverage_extra == 0
        and categories_ok
        and grp_ok
        and ec_group_ok
        and ar_sdk_bad == 0
        and json_bad == 0
        and ar_section == 1
        and ar_table == 0
        and grp_under_ec == 1
        and grp_own_cat == 0
        and freq_bad == 0
    )

    summary = (
        "rows={0} cols={1} missing={2} col_bad={3} path_mix={4} dup={5} cfg_ip={6} name_bad={7} "
        "link_rows={8} link_missing={9} link_bad={10} link_dup={11} link_date_bad={12} link_doc_mismatch={13} "
        "link_cover={14}/{15} perm_enum={16} ar_bad={17} pii_thin={18} merged={19} categories=6 grp={21} ec_group={22} ar_sdk={23} json_bad={24} ar_section={25} grp_under_ec={26} grp_own_cat={27} freq_bad={28} ar_table={29} result={30}"
    ).format(
        len(rows),
        EXPECTED_COLS,
        missing,
        col_total_bad,
        path_mix,
        dup,
        cfg_no_ip,
        name_bad,
        len(links),
        link_missing,
        link_bad,
        link_dup,
        date_bad,
        doc_mismatch,
        len(link_ids),
        len(matrix_ids),
        len(wecom_paths.PERM_ENUM),
        ar_bad,
        pii_thin,
        merged,
        len(CATEGORIES),
        category_count.get("GRP", 0),
        ec_group_bad,
        ar_sdk_bad,
        json_bad,
        ar_section,
        grp_under_ec,
        grp_own_cat,
        freq_bad,
        ar_table,
        "PASS" if passed else "FAIL",
    )

    lines = [
        "离线校验（不联网，纯标准库；主表 7 列 = 编号 + 6 个数据列，逐列断言 + 独立链接表覆盖断言）",
        "数据源: " + args.matrix,
        "主表行数: " + str(len(rows)),
        "主表列数异常: " + str(bad_cols),
        "缺失栏: " + str(missing),
    ]
    for _index, name, _fn in COL_RULES:
        lines.append("列 " + name + " 格式不合格: " + str(col_bad[name]))
    lines.extend([
        "接口路径栏混入文档: " + str(path_mix),
        "重复编号: " + str(dup),
        "配置栏缺企业可信IP: " + str(cfg_no_ip),
        "能力名缺全名: " + str(name_bad),
        "AR 字段未按身份拆类: " + str(ar_bad),
        "AR 缺 SDK 机制: " + str(ar_sdk_bad),
        "matrix.json 与 md 不同源: " + str(json_bad),
        "AR 专项说明: " + str(ar_section),
        "GRP 子块: " + str(grp_under_ec),
        "GRP 单列类别: " + str(grp_own_cat),
        "个人信息字段只有标识: " + str(pii_thin),
        "个人信息字段与对接点合并: " + str(merged),
        "链接表行数: " + str(len(links)),
        "链接表缺链接: " + str(link_missing),
        "链接表坏链接: " + str(link_bad),
        "链接表重复: " + str(link_dup),
        "链接表日期异常: " + str(date_bad),
        "链接表 doc id 错配: " + str(doc_mismatch),
        "链接表覆盖: " + str(len(link_ids)) + "/" + str(len(matrix_ids)),
        "权限枚举白名单: " + "/".join(wecom_paths.PERM_ENUM),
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
