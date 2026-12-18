#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验交付正文：九列合并表结构、22 条官方链接/日期覆盖、六类齐备、AR-01 行与专项段，返修口径齐备，
并把正文内嵌的 python 块原样抽出来 compile + 用 python - 实跑，要求输出契约行。

用法:
  python scripts/check_body_repro.py ../../../solutions/AsterCode/2509-v1.md [--out docs/checks/body-repro.txt]

退出码：0 通过；1 有问题；2 输入错误。
"""

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

HEAD = ("编号+能力名", "接口路径", "所需权限", "频率限制", "后台配置", "个人信息字段", "对接点", "官方文档链接", "复核日期")
COLS = len(HEAD)
MAIN_ROWS = 21
EXPECT = "rows=21 cells=9 links=21 dates=21 cats=6 grp_in_ec=2 ar_row=1 ar_section=1 result=PASS"
MAX_CHARS = 9900
ID_RE = re.compile(r"^([A-Z]+-[0-9]{2})\s+(.+)$")
DOC_RE = re.compile(r"^https://developer\.work\.weixin\.qq\.com/document/path/([0-9]{5,6})$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
BLOCK_RE = re.compile(r"^```([A-Za-z0-9_+-]*)\s*$([\s\S]*?)^```\s*$", re.M)
CATEGORY = {"AUTH": "AUTH", "CT": "CT", "EC": "EC", "GRP": "EC", "MSG": "MSG", "TB": "TB", "CB": "CB", "AR": "AR"}
CATS = ("AUTH", "CT", "EC", "MSG", "TB", "CB")
SECRET_RE = re.compile(r"(?i)(corpsecret|sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})")


def split_row(line):
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def main(argv=None):
    parser = argparse.ArgumentParser(description="交付正文结构与可复现校验")
    parser.add_argument("body")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    path = Path(args.body)
    if not path.is_file():
        sys.stderr.write("[check_body_repro] body not found: " + str(path) + "\n")
        return 2
    text = path.read_text(encoding="utf-8-sig")
    problems = []
    chars = len(text)
    if chars > MAX_CHARS:
        problems.append("正文字符数超限: " + str(chars) + " > " + str(MAX_CHARS))

    lines = text.splitlines()
    header = None
    start = None
    for index, line in enumerate(lines):
        if line.strip().startswith("|") and "官方文档链接" in line and "复核日期" in line:
            header = split_row(line)
            start = index
            break
    rows = []
    if start is not None:
        index = start + 1
        while index < len(lines) and lines[index].strip().startswith("|"):
            cells = split_row(lines[index])
            if not all(set(cell) <= set("-: ") for cell in cells):
                rows.append(cells)
            index += 1
    if header is None:
        problems.append("未找到九列合并表头")
    elif tuple(header) != HEAD:
        problems.append("表头不是 9 格标准列")
    if len(rows) != MAIN_ROWS + 1:
        problems.append("表体行数应为 22，实为 " + str(len(rows)))

    ids = []
    links = 0
    dates = 0
    cats = set()
    grp = 0
    ar_row = 0
    ar_link_ok = 0
    today = datetime.date.today()
    for cells in rows:
        if len(cells) != COLS:
            problems.append("行格数不是 9: " + (cells[0] if cells else "空行"))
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
        link = cells[7]
        if DOC_RE.match(link):
            links += 1
        else:
            problems.append("链接列不合格: " + row_id + "（" + link + "）")
        if DATE_RE.match(cells[8]):
            dates += 1
            parsed = datetime.date(*(int(part) for part in cells[8].split("-")))
            if parsed > today:
                problems.append("日期列晚于今天: " + row_id)
        else:
            problems.append("日期列不合格: " + row_id)
        if row_id == "AR-01":
            ar_row = 1
            if DOC_RE.match(link) and link.endswith("/91774"):
                ar_link_ok = 1
            if not all(cell for cell in cells[1:7]):
                problems.append("AR-01 六栏存在空值")

    main_ids = [item for item in ids if item != "AR-01"]
    if len(main_ids) != MAIN_ROWS:
        problems.append("能力行应为 21，实为 " + str(len(main_ids)))
    if ar_row != 1:
        problems.append("AR-01 未在表内")
    if ar_link_ok != 1:
        problems.append("AR-01 链接不是 91774")
    if links != MAIN_ROWS + 1:
        problems.append("官方文档链接应为 22 条，实为 " + str(links))
    if dates != MAIN_ROWS + 1:
        problems.append("日期列应为 22 个，实为 " + str(dates))
    if len(set(ids)) != len(ids):
        problems.append("编号重复")
    for cat in CATS:
        if cat not in cats:
            problems.append("缺能力类: " + cat)
    if grp != 2:
        problems.append("客户群行应为 2，实为 " + str(grp))

    ar_section = 1 if "会话内容存档专项" in text else 0
    ar_parts = sum(1 for word in ("开通前提", "员工知情同意", "可撤回", "合规与解密链路", "二期决策") if word in text)
    if not ar_section or ar_parts < 5:
        problems.append("会话存档专项段不完整: ar_section=" + str(ar_section) + " parts=" + str(ar_parts))
    cb_parts = sum(1 for word in ("msg_signature", "300", "nonce", "AES-256-CBC", "403") if word in text)
    if cb_parts < 5:
        problems.append("回调安全段不完整: 命中 " + str(cb_parts) + "/5")
    if not all(word in text for word in ("OAuth2", "2022-06-20", "管理员", "员工本人", "手机号", "邮箱")):
        problems.append("缺通讯录敏感字段 OAuth2 授权说明")
    if "90312" not in text:
        problems.append("缺官方频率限制 90312 引用")
    if "100746" not in text:
        problems.append("缺 TB-02 官方文档 100746 链接")
    if "客户联系 可调用接口的应用" not in text:
        problems.append("缺客户联系可调用接口的应用配置说明")
    if re.search(r"见\s*仓库|参见\s*scripts", text):
        problems.append("正文出现外链依赖表述")
    entities = len(re.findall(r"&#|&quot;|&amp;", text))
    if entities:
        problems.append("正文含 HTML 实体: " + str(entities))
    sha40 = len(re.findall(r"(?<![0-9a-fA-F])[0-9a-fA-F]{40}(?![0-9a-fA-F])", text))
    if sha40:
        problems.append("正文含 40 位 sha: " + str(sha40))
    secrets = len(SECRET_RE.findall(text))
    if secrets:
        problems.append("正文含密钥/令牌字面量: " + str(secrets))

    blocks = BLOCK_RE.findall(text)
    compiled = 0
    ran = 0
    stdout_line = ""
    for index, (lang, body) in enumerate(blocks, 1):
        if (lang or "").strip() != "python":
            continue
        try:
            compile(body, "<body-block-%d>" % index, "exec")
            compiled += 1
        except SyntaxError as exc:
            problems.append("python 块 %d 编译失败: %s" % (index, exc))
            continue
        result = subprocess.run([sys.executable, "-X", "utf8", "-"],
                                input=body.encode("utf-8"), capture_output=True)
        out = result.stdout.decode("utf-8", "replace").strip()
        err = result.stderr.decode("utf-8", "replace").strip()
        if result.returncode != 0:
            problems.append("python 块 %d 运行失败 rc=%d: %s" % (index, result.returncode, err[-200:]))
        else:
            ran += 1
            stdout_line = out.splitlines()[-1] if out else ""
    py_count = sum(1 for lang, _ in blocks if (lang or "").strip() == "python")
    if py_count == 0:
        problems.append("正文没有 python 自检块")
    if stdout_line != EXPECT:
        problems.append("自检块 stdout 与契约不符: " + stdout_line)
    text_block_ok = 1 if EXPECT in text else 0
    if not text_block_ok:
        problems.append("正文未贴真实 stdout（缺契约行文本块）")

    summary = ("chars={0} rows={1} cells={2} links={3} dates={4} cats={5} grp_in_ec={6} ar_row={7} ar_section={8} "
               "blocks={9} py_compile={10} run={11} entities={12} sha40={13} stdout={14} result={15}").format(
        chars, len(rows), COLS, links, dates, len([c for c in CATS if c in cats]), grp, ar_row,
        ar_section, len(blocks), compiled, ran, entities, sha40,
        "match" if text_block_ok else "mismatch",
        "PASS" if not problems else "FAIL")
    lines_out = ["交付正文结构与可复现校验", "正文: " + str(path), "字符数: " + str(chars), ""]
    for problem in problems:
        lines_out.append("[bad] " + problem)
    lines_out.extend(["", "摘要: " + summary])
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines_out) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.write("[check_body_repro] " + summary + "\n")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
