#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""恒定路径查询自测：内存 sqlite3 + 语句记录器，不联网、只用标准库。

断言一（404 恒定路径）：不存在 / 越权（org 不符）/ 越权（site 不符）/ 已软删除 四类合法输入，
        各只执行 1 条相同 SQL、3 个参数、响应体逐字相同且长度固定；绑定值就是原值，不做裁剪或补齐。
断言二（非法输入直接拒绝）：空串、超长、控制符、NUL、首尾空白、制表符、零宽字符、全角字符、
        换行、非字符串、bytes 共 12 类，一律 400、不执行任何 SQL、写结构化告警，响应体定长且逐字
        相同；非法值从不进入参数绑定。
断言三（碰撞反例）：7 组在旧做法（去不可打印字符 + NFKC 折叠 + 定长填充）下会撞成同一个 key 的
        输入，在本实现里全部 400 且零查询：既不会互相碰撞，也不会借归一化命中真实键。

退出码：0 通过；1 断言失败；2 输入错误。
"""

import argparse
import sqlite3
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import constant_path_lookup as cp

PREFIX_NOT_FOUND = '{"error":"not_found","request_id":"'
PREFIX_INVALID = '{"error":"invalid_argument","request_id":"'


class Recorder:
    """包一层连接，记录每次 execute 的 SQL 文本与参数。"""

    def __init__(self, conn):
        self.conn = conn
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql, tuple(params)))
        return self.conn.execute(sql, params)


def build_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE external_contact (id TEXT, org_id TEXT, site_id TEXT, external_userid TEXT, deleted_at TEXT)"
    )
    rows = (
        ("1", "org-a", "site-1", "wm-real", None),
        ("2", "org-a", "site-1", "wm-old", "2026-12-01T00:00:00Z"),
        ("3", "org-b", "site-1", "wm-shared", None),
        ("4", "org-a", "site-2", "wm-othersite", None),
    )
    for row in rows:
        conn.execute("INSERT INTO external_contact VALUES (?, ?, ?, ?, ?)", row)
    conn.commit()
    return conn


# 合法输入：四类都必须走同一条 404 恒定路径
CASES_404 = (
    ("not_found", "wm-missing", "org-a", "site-1"),
    ("other_org", "wm-shared", "org-a", "site-1"),
    ("other_site", "wm-othersite", "org-a", "site-1"),
    ("soft_deleted", "wm-old", "org-a", "site-1"),
)

# 非法输入：一律 400、不查库
CASES_400 = (
    ("empty", ""),
    ("too_long", "x" * 80),
    ("control", "wm\x07real"),
    ("nul", "wm-real\x00"),
    ("trailing_space", "wm-real "),
    ("leading_space", " wm-real"),
    ("tab", "wm-real\t"),
    ("zero_width", "wm-real\u200b"),
    ("full_width", "\uff57\uff4d-real"),
    ("newline", "wm-real\n"),
    ("not_string", 12345),
    ("bytes", b"wm-real"),
)

# 碰撞反例：每组的两个非法输入在旧归一化下会得到同一个 key，本实现必须都 400
COLLISION_PAIRS = (
    ("nul_vs_ctrl", "wm-real\x00", "wm-real\x01"),
    ("leading_vs_trailing_space", " wm-real", "wm-real "),
    ("tab_vs_zero_width", "wm-real\t", "wm-real\u200b"),
    ("nul_vs_space", "wm-real\x00", " wm-real"),
    ("full_width_vs_space", "\uff57\uff4d-real", "wm-real "),
    ("newline_vs_tab", "wm-real\n", "wm-real\t"),
)

# 真实键的非法变体：旧做法规一化后会命中真键，本实现必须 400 且不查库
REAL_KEY = "wm-real"
REAL_KEY_ALIASES = (
    "wm-real\x00", " wm-real", "wm-real ", "wm-real\t", "wm-real\n",
    "wm-real\u200b", "wm-real\x07", "\uff57\uff4d-real", "wm-real\x00\x00",
)


def legacy_key(raw):
    """反例用：旧做法的等价演示——NFKC 折叠 + 去掉不可打印与空白 + 定长填充。"""
    text = unicodedata.normalize("NFKC", raw if isinstance(raw, str) else str(raw))
    kept = "".join(ch for ch in text if ch.isprintable() and ch not in " \t\n\r")
    return kept.ljust(cp.MAX_ID_LENGTH, "\x00")


def run_404(conn):
    bodies = []
    calls = []
    for _name, external_userid, org_id, site_id in CASES_404:
        recorder = Recorder(conn)
        status, body = cp.handle_contact_request(recorder, org_id, site_id, external_userid, "a" * 32)
        bodies.append((status, body))
        calls.append(recorder.calls)
    status_ok = int(all(s == 404 for s, _b in bodies))
    sql_same = int(all(len(c) == 1 for c in calls) and all(c[0][0] == calls[0][0][0] for c in calls))
    param_len = int(all(len(c[0][1]) == 3 for c in calls))
    body_same = int(all(b == bodies[0][1] for _s, b in bodies))
    body_len = len(bodies[0][1])
    bind_raw = int(all(c[0][1][2] == case[1] for c, case in zip(calls, CASES_404)))
    return {
        "status_ok": status_ok,
        "sql_same": sql_same,
        "param_len": param_len,
        "body_same": body_same,
        "body_len": body_len,
        "bind_raw": bind_raw,
        "sql_": calls[0][0][0],
    }


def run_400(conn):
    statuses = []
    calls = []
    bodies = []
    for _name, raw in CASES_400:
        recorder = Recorder(conn)
        status, body = cp.handle_contact_request(recorder, "org-a", "site-1", raw, "a" * 32)
        statuses.append(status)
        calls.append(recorder.calls)
        bodies.append(body)
    all_400 = int(all(s == 400 for s in statuses))
    sql_zero = int(all(len(c) == 0 for c in calls))
    body_same = int(all(b == bodies[0] for b in bodies))
    return {
        "all_400": all_400,
        "sql_zero": sql_zero,
        "body_same": body_same,
        "body_len": len(bodies[0]),
    }


def run_collisions(conn):
    legacy_collisions = 0
    rejected = 0
    illegal_404 = 0
    sql_zero = 0
    details = []
    for name, left, right in COLLISION_PAIRS:
        same_legacy = int(legacy_key(left) == legacy_key(right))
        legacy_collisions += same_legacy
        pair_rejected = 0
        for raw in (left, right):
            recorder = Recorder(conn)
            status, _body = cp.handle_contact_request(recorder, "org-a", "site-1", raw, "a" * 32)
            rejected += int(status == 400)
            pair_rejected += int(status == 400)
            illegal_404 += int(status == 404)
            sql_zero += int(len(recorder.calls) == 0)
        details.append((name, same_legacy, pair_rejected))

    alias_400 = 0
    alias_sql_zero = 0
    for raw in REAL_KEY_ALIASES:
        recorder = Recorder(conn)
        status, _body = cp.handle_contact_request(recorder, "org-a", "site-1", raw, "a" * 32)
        alias_400 += int(status == 400)
        alias_sql_zero += int(len(recorder.calls) == 0)

    recorder = Recorder(conn)
    status, _body = cp.handle_contact_request(recorder, "org-a", "site-1", REAL_KEY, "a" * 32)
    real_status = status
    real_bind = 1 if (len(recorder.calls) == 1 and recorder.calls[0][1][2] == REAL_KEY) else 0

    return {
        "legacy_collisions": legacy_collisions,
        "rejected": rejected,
        "illegal_404": illegal_404,
        "sql_zero": sql_zero,
        "alias_400": alias_400,
        "alias_sql_zero": alias_sql_zero,
        "real_status": real_status,
        "real_bind": real_bind,
        "details": details,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="恒定路径查询自测，离线运行")
    parser.add_argument("--root", default=".", help="仓库根目录")
    parser.add_argument("--out", default="docs/checks/constant-path.txt", help="报告输出路径")
    args = parser.parse_args(argv)

    conn = build_db()
    cp.AUDIT_LOG.clear()
    r404 = run_404(conn)
    audit_404 = len(cp.AUDIT_LOG)
    rescue = run_400(conn)
    audit_400 = len(cp.AUDIT_LOG) - audit_404
    coll = run_collisions(conn)
    audit_all = len(cp.AUDIT_LOG)
    audit_expected = len(CASES_400) + 2 * len(COLLISION_PAIRS) + len(REAL_KEY_ALIASES)
    audit_ok = int(
        audit_400 == len(CASES_400)
        and audit_all == audit_expected
        and all("wm-real" not in str(entry) for entry in cp.AUDIT_LOG)
        and all(entry.get("reason") for entry in cp.AUDIT_LOG)
    )
    passed = (
        r404["status_ok"] == 1
        and r404["sql_same"] == 1
        and r404["param_len"] == 1
        and r404["body_same"] == 1
        and r404["bind_raw"] == 1
        and rescue["all_400"] == 1
        and rescue["sql_zero"] == 1
        and rescue["body_same"] == 1
        and coll["legacy_collisions"] == len(COLLISION_PAIRS)
        and coll["rejected"] == 2 * len(COLLISION_PAIRS)
        and coll["illegal_404"] == 0
        and coll["sql_zero"] == 2 * len(COLLISION_PAIRS)
        and coll["alias_400"] == len(REAL_KEY_ALIASES)
        and coll["alias_sql_zero"] == len(REAL_KEY_ALIASES)
        and coll["real_status"] == 404
        and coll["real_bind"] == 1
        and audit_ok == 1
    )

    out_lines = [
        "恒定路径自测（离线，内存 sqlite3，无第三方库，无网络）",
        "404 恒定路径：cases={0} status404={1} sql_per_case=1 sql_same={2} params={3} body_len={4} body_same={5} bind_raw={6}".format(
            len(CASES_404), r404["status_ok"], r404["sql_same"], r404["param_len"],
            r404["body_len"], r404["body_same"], r404["bind_raw"],
        ),
        "非法输入拒绝：cases={0} status400={1} sql=0 sql_zero={2} body_len={3} body_same={4} audit={5} audit_no_raw={6}".format(
            len(CASES_400), rescue["all_400"], rescue["sql_zero"], rescue["body_len"],
            rescue["body_same"], audit_400, audit_ok,
        ),
        "碰撞反例：pairs={0} legacy_collisions={1} rejected_400={2} illegal_404={3} sql_zero={4}".format(
            len(COLLISION_PAIRS), coll["legacy_collisions"], coll["rejected"],
            coll["illegal_404"], coll["sql_zero"],
        ),
        "真键变体：aliases={0} rejected_400={1} sql_zero={2} real_key_status={3} real_key_bind_raw={4}".format(
            len(REAL_KEY_ALIASES), coll["alias_400"], coll["alias_sql_zero"],
            coll["real_status"], coll["real_bind"],
        ),
    ]
    for name, same_legacy, pair_rejected in coll["details"]:
        out_lines.append("  pair={0} legacy_would_collide={1} reject_400={2}".format(name, same_legacy, pair_rejected))
    out_lines.append("result=" + ("PASS" if passed else "FAIL"))

    out = Path(args.out)
    if not out.is_absolute():
        out = Path(args.root) / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(out_lines) + "\n", encoding="utf-8", newline="\n")

    for line in out_lines[:4]:
        sys.stdout.write(line + "\n")
    sys.stdout.write(out_lines[-1] + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
