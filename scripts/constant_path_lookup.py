#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""侧边栏取数的恒定路径查询（参考实现，无服务、仅标准库）。

背景：不存在 / 越权 / 已软删除三种情况必须返回同一个 404。旧写法用
`SELECT 1 ... WHERE id = ''` 伪造第二条补齐查询，存在类型转换错误与逻辑
不一致风险；本实现改为单一参数化语句：空值、非字符串、超长、含不可打印
字符的 external_userid 一律归一化为定长占位值，仍以绑参方式传入，SQL 文本与
参数个数恒定不变，命中与否都执行同一条语句并丢弃结果。
"""

INVALID_EXTERNAL_USERID = "__invalid_external_userid__"
MAX_ID_LENGTH = 64

SQL_LOOKUP = (
    "SELECT id FROM external_contact "
    "WHERE org_id = ? AND site_id = ? AND external_userid = ? "
    "AND deleted_at IS NULL LIMIT 1"
)


def normalize_external_userid(raw):
    """把空值/非字符串/超长/不可打印的标识替换为定长占位值。"""
    if not isinstance(raw, str):
        return INVALID_EXTERNAL_USERID
    if raw == "" or len(raw) > MAX_ID_LENGTH or not raw.isprintable():
        return INVALID_EXTERNAL_USERID
    return raw


def lookup_contact(conn, org_id, site_id, raw_id):
    """始终执行同一条参数化查询；返回值仅供调用方丢弃。"""
    external_userid = normalize_external_userid(raw_id)
    rows = conn.execute(SQL_LOOKUP, (org_id, site_id, external_userid)).fetchall()
    return bool(rows)


def not_found_body(request_id):
    """定长 404 响应体：request_id 固定 32 位，长度不随分支变化。"""
    return "{\"error\":\"not_found\",\"request_id\":\"" + request_id + "\"}"


def normalize_request_id(raw):
    """request_id 只接受 32 位字母数字，其余用定长占位值，避免长度泄漏。"""
    if isinstance(raw, str) and raw.isalnum() and len(raw) == 32:
        return raw
    return "0" * 32


def handle_contact_request(conn, org_id, site_id, raw_external_userid, raw_request_id):
    """恒定路径：一次参数化查询 + 一份定长响应；命中结果丢弃，不改变后续路径。"""
    lookup_contact(conn, org_id, site_id, raw_external_userid)
    return not_found_body(normalize_request_id(raw_request_id))


if __name__ == "__main__":
    print("参考实现：handle_contact_request(conn, org_id, site_id, external_userid, request_id)")
