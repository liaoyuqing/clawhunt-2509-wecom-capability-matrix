#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""侧边栏取数的恒定路径查询（参考实现，无服务、仅标准库）。

两类「看不到」分别处理：
1) 不存在 / 越权（org、site 不匹配）/ 已软删除：一律同一个 404，且不论命中与否都执行同一条
   参数化语句、参数个数恒定、结果丢弃，响应体定长；
2) 非法输入：不做任何归一化（不裁剪、不补齐、不做 Unicode 折叠），在绑参之前直接拒绝并返回
   400，不执行任何 SQL，只写一条结构化告警（记原因与 request_id，不记原值）。

external_userid 合法性：须为字符串、长度 1..64、字符全部落在 ASCII 可打印区间 0x21-0x7E
（不含空白、控制符、NUL、零宽字符与非 ASCII 全角字符）。因此「不同 external_userid 归一化
到同一个 key」在本实现里不可能发生：非法值从不进入绑定，合法值原样绑定。
"""

MAX_ID_LENGTH = 64
MIN_PRINTABLE = 0x21
MAX_PRINTABLE = 0x7E

SQL_LOOKUP = (
    "SELECT id FROM external_contact "
    "WHERE org_id = ? AND site_id = ? AND external_userid = ? "
    "AND deleted_at IS NULL LIMIT 1"
)

# 结构化告警缓冲：生产实现写 logger.warning，只记原因与 request_id，不记外部联系人原始值。
AUDIT_LOG = []


def check_external_userid(raw):
    """返回 (是否合法, 原因)。合法值原样绑定，不做裁剪、补齐或 Unicode 归一化。"""
    if not isinstance(raw, str):
        return False, "not_string"
    if raw == "":
        return False, "empty"
    if len(raw) > MAX_ID_LENGTH:
        return False, "too_long"
    for ch in raw:
        code = ord(ch)
        if code < MIN_PRINTABLE or code > MAX_PRINTABLE:
            return False, "non_printable"
    return True, None


def is_valid_external_userid(raw):
    return check_external_userid(raw)[0]


def lookup_contact(conn, org_id, site_id, external_userid):
    """仅在合法性检查通过后调用：单一参数化语句，命中与否结果都丢弃。"""
    rows = conn.execute(SQL_LOOKUP, (org_id, site_id, external_userid)).fetchall()
    return bool(rows)


def not_found_body(request_id):
    """定长 404 响应体：request_id 固定 32 位，长度不随命中分支变化。"""
    return '{"error":"not_found","request_id":"' + request_id + '"}'


def invalid_body(request_id):
    """定长 400 响应体：只表达「入参格式非法」，不透露任何租户或存在性信息。"""
    return '{"error":"invalid_argument","request_id":"' + request_id + '"}'


def normalize_request_id(raw):
    """request_id 只接受 32 位字母数字，其余用定长占位值，避免长度泄漏。"""
    if isinstance(raw, str) and raw.isalnum() and len(raw) == 32:
        return raw
    return "0" * 32


def warn_invalid(reason, request_id):
    """结构化告警：只记原因与 request_id，不记原始 external_userid。"""
    AUDIT_LOG.append({"event": "invalid_external_userid", "reason": reason, "request_id": request_id})


def handle_contact_request(conn, org_id, site_id, raw_external_userid, raw_request_id):
    """返回 (HTTP 状态码, 响应体)：非法输入 400 且不查库；合法输入恒走 404 恒定路径。"""
    request_id = normalize_request_id(raw_request_id)
    ok, reason = check_external_userid(raw_external_userid)
    if not ok:
        warn_invalid(reason, request_id)
        return 400, invalid_body(request_id)
    lookup_contact(conn, org_id, site_id, raw_external_userid)
    return 404, not_found_body(request_id)


if __name__ == "__main__":
    print("参考实现：handle_contact_request(conn, org_id, site_id, external_userid, request_id) -> (status, body)")
