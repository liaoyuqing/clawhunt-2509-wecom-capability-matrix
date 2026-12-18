#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线一致性校验（九列合并表口径，返修1）：逐列断言六栏、22 条官方链接、日期、权限口径、个人信息字段、对接点全名，
并校验 docs/matrix.json 与 Markdown 主表同源、回调安全段与会话存档专项段齐备、旧口径无残留。

用法:
  python scripts/verify_offline.py --root . --out docs/checks/offline-verify.txt

退出码：0 通过；1 有问题；2 输入错误。
"""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wecom_paths

HEAD = ("编号+能力名", "接口路径", "所需权限", "频率限制", "后台配置", "个人信息字段", "对接点", "官方文档链接", "复核日期")
COLS = len(HEAD)
EXPECTED_ROWS = 22
ID_RE = re.compile(r"^([A-Z]+-[0-9]{2})\s+(.+)$")
DOC_RE = re.compile(r"^https://developer\.work\.weixin\.qq\.com/document/path/([0-9]{5,6})$")
DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
CATEGORY = {"AUTH": "AUTH", "CT": "CT", "EC": "EC", "GRP": "EC", "MSG": "MSG", "TB": "TB", "CB": "CB", "AR": "AR"}
CATS = ("AUTH", "CT", "EC", "MSG", "TB", "CB")
LEGACY_PHRASES = ("客户联系 secret", "600 次/分钟", "通讯录同步开 API", "应用管理→权限", "手机号/邮箱字段权限", "单独勾选", "勾选手机号/邮箱", "无官方文档", "自研接口桩", "占位")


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
        rows.append(cells)
        index += 1
    return header, rows


def parse_date(text):
    match = DATE_RE.match(text or "")
    if not match:
        return None
    try:
        return datetime.date(*(int(part) for part in match.groups()))
    except ValueError:
        return None


def check_hook(cell):
    residue = cell
    for name in wecom_paths.HOOK_NAMES:
        residue = residue.replace(name, "")
    return re.sub(r"[；;、,，/\s]", "", residue) == ""


def main(argv=None):
    parser = argparse.ArgumentParser(description="九列合并表离线一致性校验")
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default="docs/checks/offline-verify.txt")
    parser.add_argument("--today", default=None)
    args = parser.parse_args(argv)

    root = Path(args.root)
    matrix_md = root / "docs/capability-matrix.md"
    matrix_json = root / "docs/matrix.json"
    for path in (matrix_md,):
        if not path.is_file():
            sys.stderr.write("[verify_offline] matrix not found: " + str(path) + "\n")
            return 2
    today = datetime.date.today()
    if args.today:
        today = parse_date(args.today)
        if today is None:
            sys.stderr.write("[verify_offline] invalid --today\n")
            return 2

    header, rows = parse_table(matrix_md)
    if header is None:
        sys.stderr.write("[verify_offline] 未找到九列合并主表\n")
        return 1
    text = matrix_md.read_text(encoding="utf-8")
    problems = []
    if tuple(header) != HEAD:
        problems.append("表头不是 9 格标准列")
    if len(rows) != EXPECTED_ROWS:
        problems.append("行数应为 " + str(EXPECTED_ROWS) + "，实为 " + str(len(rows)))

    col_names = ("col_path", "col_perm", "col_freq", "col_cfg", "col_pii", "col_hook")
    counters = {name: [0, 0] for name in col_names}
    links = 0
    link_none = 0
    doc_mismatch = 0
    bad_date = 0
    pii_thin = 0
    hook_bad = 0
    ids = []
    cats = set()
    grp = 0
    cfg_ip = 0
    cfg_domain = 0
    field_rows = 0
    base_freq_ok = 0
    base_freq_bad = 0
    for cells in rows:
        if len(cells) != COLS:
            problems.append("行格数不是 9: " + "|".join(cells[:2]))
            continue
        head = ID_RE.match(cells[0])
        if not head:
            problems.append("编号格式不对: " + cells[0])
            continue
        row_id = head.group(1)
        ids.append(row_id)
        prefix = row_id.split("-")[0]
        cats.add(CATEGORY.get(prefix, prefix))
        if prefix == "GRP":
            grp += 1
        meta = wecom_paths.PATHS.get(row_id)
        if meta is None:
            problems.append("未登记编号: " + row_id)
            continue
        path_cell, perm, freq, cfg, pii, hook, link, date_cell = cells[1:9]
        # col_path
        ok = bool(path_cell) and "http" not in path_cell and meta["token"] in path_cell
        counters["col_path"][0 if ok else 1] += 1
        if not ok:
            problems.append("col_path 不合格: " + row_id)
        # col_perm
        ok = bool(perm) and all(token in perm for token in wecom_paths.PERM_TOKENS.get(meta["perm"], ()))
        counters["col_perm"][0 if ok else 1] += 1
        if not ok:
            problems.append("col_perm 不合格: " + row_id)
        # col_freq
        ok = bool(re.search(r"[0-9]|事件|无固定", freq or ""))
        counters["col_freq"][0 if ok else 1] += 1
        if not ok:
            problems.append("col_freq 不合格: " + row_id)
        if row_id in wecom_paths.BASE_FREQ_ROWS:
            if all(token in (freq or "") for token in wecom_paths.BASE_FREQ_TOKENS):
                base_freq_ok += 1
            else:
                base_freq_bad += 1
                problems.append("col_freq 缺 90312 官方基础频率数值: " + row_id)
        # col_cfg
        if row_id.startswith("TB-"):
            ok = "可信域名" in (cfg or "")
            cfg_domain += 1 if ok else 0
        elif row_id == "AR-01":
            ok = "企业可信IP" in (cfg or "") and "公钥" in (cfg or "")
            cfg_ip += 1 if "企业可信IP" in (cfg or "") else 0
        else:
            ok = "企业可信IP" in (cfg or "")
            cfg_ip += 1 if ok else 0
        counters["col_cfg"][0 if ok else 1] += 1
        if not ok:
            problems.append("col_cfg 不合格: " + row_id)
        # col_pii
        ok = bool(pii)
        if ok and row_id not in wecom_paths.PII_EXEMPT:
            ok = any(word in pii for word in wecom_paths.PII_SENSITIVE)
            if not ok:
                pii_thin += 1
        if ok and row_id in wecom_paths.PII_REQUIRED:
            ok = all(word in pii for word in wecom_paths.PII_REQUIRED[row_id])
        counters["col_pii"][0 if ok else 1] += 1
        if not ok:
            problems.append("col_pii 不合格: " + row_id)
        if row_id in ("CT-02", "CT-03"):
            if all("OAuth2" in (value or "") for value in (perm, cfg, pii)):
                field_rows += 1
            else:
                problems.append("通讯录敏感字段 OAuth2 授权口径缺失: " + row_id)
        # col_hook
        ok = check_hook(hook)
        counters["col_hook"][0 if ok else 1] += 1
        if not ok:
            hook_bad += 1
            problems.append("col_hook 非工单全名: " + row_id + "（" + hook + "）")
        # link / date
        expected = wecom_paths.expected_doc(row_id)
        match = DOC_RE.match(link or "")
        ok = bool(match) and match.group(1) == expected
        if not ok:
            link_none += 1
            if match and match.group(1) != expected:
                doc_mismatch += 1
        else:
            links += 1
        if not ok:
            problems.append("链接列不合格: " + row_id + "（" + link + "）")
        parsed = parse_date(date_cell)
        if parsed is None or parsed > today:
            bad_date += 1
            problems.append("日期列不合格: " + row_id + "（" + date_cell + "）")

    main_ids = [item for item in ids if item != "AR-01"]
    if len(main_ids) != 21:
        problems.append("能力行应为 21，实为 " + str(len(main_ids)))
    if ids.count("AR-01") != 1:
        problems.append("AR-01 行缺失或重复: 计数=" + str(ids.count("AR-01")))
    for cat in CATS:
        if cat not in cats:
            problems.append("缺能力类: " + cat)
    if grp != 2:
        problems.append("GRP 行应为 2，实为 " + str(grp))
    if len(set(ids)) != len(ids):
        problems.append("编号重复")

    # matrix.json 与 md 同源
    json_mismatch = 0
    if not matrix_json.is_file():
        problems.append("matrix.json 缺失")
    else:
        try:
            data = json.loads(matrix_json.read_text(encoding="utf-8"))
            jrows = data.get("rows") or []
            if data.get("cols") != list(HEAD):
                problems.append("matrix.json 列名与主表不一致")
                json_mismatch += 1
            if len(jrows) != len(rows):
                problems.append("matrix.json 行数 " + str(len(jrows)) + " 与主表 " + str(len(rows)) + " 不一致")
                json_mismatch += 1
            for left, right in zip(jrows, rows):
                if left != right:
                    problems.append("matrix.json 与主表不同源: " + left[0])
                    json_mismatch += 1
                    break
        except ValueError as exc:
            problems.append("matrix.json 解析失败: " + str(exc))
            json_mismatch += 1

    # 文本段落齐备性
    sec_cb = 0
    for word in ("msg_signature", "300", "nonce", "AES-256-CBC", "403"):
        if word in text:
            sec_cb += 1
    sec_ar = 0
    for word in ("开通前提", "员工知情同意", "合规与解密链路", "二期决策"):
        if word in text:
            sec_ar += 1
    legacy_hits = [word for word in LEGACY_PHRASES if word in text]
    legacy = 0 if legacy_hits else 1
    if legacy_hits:
        problems.append("旧口径残留: " + "、".join(legacy_hits))
    field_perm = 1 if all(word in text for word in ("OAuth2", "2022-06-20", "管理员", "员工本人", "手机号", "邮箱")) and "应用管理→权限" not in text and "单独勾选" not in text and "勾选手机号/邮箱" not in text else 0
    if sec_cb < 5:
        problems.append("回调安全段缺要素: 命中 " + str(sec_cb) + "/5")
    if sec_ar < 4:
        problems.append("会话存档专项段缺要素: 命中 " + str(sec_ar) + "/4")
    if not field_perm:
        problems.append("缺通讯录敏感字段 OAuth2 授权口径或仍含旧字段权限说法")

    lines = ["九列合并主表离线一致性校验", "文件: docs/capability-matrix.md", ""]
    for problem in problems:
        lines.append("[bad] " + problem)
    parts = []
    for name in col_names:
        parts.append("{0}=ok{1}/bad{2}".format(name, counters[name][0], counters[name][1]))
    summary = "rows={0} cols={1} ".format(len(rows), COLS) + " ".join(parts) + (
        " perm_enum={0} cfg_ip={1} cfg_domain={2} pii_thin={3} hook_bad={4} links={5} link_none={6} "
        "doc_mismatch={7} bad_date={8} json_mismatch={9} sec_cb={10} sec_ar={11} field_perm={12} "
        "field_rows={13} base_freq_ok={14} base_freq_bad={15} legacy={16} result={17}"
    ).format(len(wecom_paths.PERM_ENUM), cfg_ip, cfg_domain, pii_thin, hook_bad, links, link_none,
             doc_mismatch, bad_date, json_mismatch, sec_cb, sec_ar, field_perm, field_rows,
             base_freq_ok, base_freq_bad, legacy,
             "PASS" if not problems else "FAIL")
    lines.extend(["", "合计: " + summary])
    out = Path(args.out)
    if not out.is_absolute():
        out = root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.write("[verify_offline] " + summary + "\n")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
