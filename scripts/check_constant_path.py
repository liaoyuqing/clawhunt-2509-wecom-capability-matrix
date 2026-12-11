#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""恒定路径查询自测：内存 sqlite3 + 语句记录器，断言各分支语句与响应一致。

断言：不存在 / 空值 / 超长 / 越权（org 不同）/ 已软删除 五种输入，
都只执行同一条 SQL、参数个数相同、响应体逐字相同且长度固定。
"""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import constant_path_lookup as cp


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
    conn.execute(
        "INSERT INTO external_contact VALUES ('1', 'org-a', 'site-1', 'wm-real', NULL)"
    )
    conn.execute(
        "INSERT INTO external_contact VALUES ('2', 'org-a', 'site-1', 'wm-old', '2026-12-01T00:00:00Z')"
    )
    conn.commit()
    return conn


CASES = (
    ("not_found", "wm-missing", "org-a"),
    ("empty", "", "org-a"),
    ("too_long", "x" * 80, "org-a"),
    ("other_org", "wm-real", "org-b"),
    ("soft_deleted", "wm-old", "org-a"),
)
PREFIX = '{"error":"not_found","request_id":"'


def main():
    conn = build_db()
    bodies = []
    calls = []
    for name, external_userid, org_id in CASES:
        recorder = Recorder(conn)
        body = cp.handle_contact_request(recorder, org_id, "site-1", external_userid, "a" * 32)
        bodies.append(body)
        calls.append(recorder.calls)
    sql_same = int(all(len(c) == 1 for c in calls) and all(c[0][0] == calls[0][0][0] for c in calls))
    param_len_same = int(all(len(c[0][1]) == 3 for c in calls))
    body_same = int(all(b == bodies[0] for b in bodies))
    request_id_ok = int(
        bodies[0].startswith(PREFIX)
        and bodies[0][len(PREFIX):len(PREFIX) + 32] == "a" * 32
        and bodies[0].endswith('"}')
    )
    passed = sql_same == 1 and param_len_same == 1 and body_same == 1 and request_id_ok == 1
    print(
        "cases={0} stmts={1} sql_same={2} params_len={3} body_len={4} identical={5} result={6}".format(
            len(CASES),
            [len(c) for c in calls],
            sql_same,
            3,
            len(bodies[0]),
            body_same,
            "PASS" if passed else "FAIL",
        )
    )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
