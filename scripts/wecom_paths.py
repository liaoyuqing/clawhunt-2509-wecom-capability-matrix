#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""企业微信接口编号与官方文档 path id 的静态映射表。

用途：给 check_matrix.py 提供「接口编号 → 接口语义 → 官方文档 id → 端点特征」的单一事实源，
防止文档链接与接口语义错配（2026-12-11 第 12 轮返修的 CT-02/CT-03 争议即由此类错配引起）。
映射的取值来自 2026-12-11 逐条实测的官方页面标题与页面内端点字符串，审计结果见
docs/checks/link-audit.txt。

每项字段：
  name  接口语义名（须与主表路径栏或正文对该行的称呼一致）
  doc   developer.work.weixin.qq.com/document/path/<doc> 的文档号
  token 该文档页内应出现的端点或方法特征串（JS-SDK 方法名、事件名、cgi 路径片段）
  class 能力归属（令牌/通讯录/客户联系/消息与回调/客户群/会话存档）
  perm  权限口径枚举（须在 PERM_ENUM 白名单内，verify_offline 逐行校验）
"""

PATHS = {
    "AUTH-01": {"name": "获取 access_token", "doc": "91039", "token": "cgi-bin/gettoken", "class": "令牌", "perm": "自建"},
    "CT-01": {"name": "获取部门列表", "doc": "90208", "token": "department/list", "class": "通讯录", "perm": "通讯录"},
    "CT-02": {"name": "获取部门成员详情", "doc": "90201", "token": "user/list", "class": "通讯录", "perm": "通讯录"},
    "CT-03": {"name": "读取成员", "doc": "90196", "token": "user/get", "class": "通讯录", "perm": "通讯录"},
    "EC-01": {"name": "获取客户列表", "doc": "92113", "token": "externalcontact/list", "class": "客户联系", "perm": "自建+客户联系"},
    "EC-02": {"name": "获取客户详情", "doc": "92114", "token": "externalcontact/get", "class": "客户联系", "perm": "自建+客户联系"},
    "EC-03": {"name": "获取企业标签列表", "doc": "92117", "token": "get_corp_tag_list", "class": "客户联系", "perm": "自建+客户联系"},
    "EC-04": {"name": "添加企业标签", "doc": "92117", "token": "add_corp_tag", "class": "客户联系", "perm": "自建+客户联系"},
    "EC-05": {"name": "编辑企业标签", "doc": "92117", "token": "edit_corp_tag", "class": "客户联系", "perm": "自建+客户联系"},
    "EC-06": {"name": "删除企业标签", "doc": "92117", "token": "del_corp_tag", "class": "客户联系", "perm": "自建+客户联系"},
    "EC-07": {"name": "给客户打标签", "doc": "92118", "token": "mark_tag", "class": "客户联系", "perm": "自建+客户联系"},
    "GRP-01": {"name": "获取客户群列表", "doc": "92120", "token": "groupchat/list", "class": "客户群", "perm": "自建+客户联系"},
    "GRP-02": {"name": "获取客户群详情", "doc": "92122", "token": "groupchat/get", "class": "客户群", "perm": "自建+客户联系"},
    "MSG-01": {"name": "发送应用消息", "doc": "90236", "token": "message/send", "class": "消息与回调", "perm": "自建"},
    "MSG-02": {"name": "模板卡片消息", "doc": "101032", "token": "template_card", "class": "消息与回调", "perm": "自建"},
    "MSG-03": {"name": "更新模板卡片消息", "doc": "94888", "token": "update_template_card", "class": "消息与回调", "perm": "自建"},
    "TB-01": {"name": "聊天工具栏入口识别", "doc": "91789", "token": "ww.getContext", "class": "消息与回调", "perm": "自建+客户联系"},
    "TB-02": {"name": "获取当前外部联系人", "doc": "100746", "token": "ww.getCurExternalContact", "class": "消息与回调", "perm": "自建+客户联系"},
    "CB-01": {"name": "回调配置与加解密", "doc": "90930", "token": "msg_signature", "class": "消息与回调", "perm": "自建"},
    "CB-02": {"name": "成员变更事件", "doc": "90970", "token": "change_contact", "class": "消息与回调", "perm": "通讯录"},
    "CB-03": {"name": "外部联系人变更事件", "doc": "92130", "token": "change_external_contact", "class": "消息与回调", "perm": "自建+客户联系"},
    "AR": {"name": "会话内容存档", "doc": "91774", "token": "GetChatData(", "class": "会话内容存档", "perm": "存档"},
}

PERM_ENUM = ("自建", "通讯录", "客户联系", "自建+客户联系", "存档")

# 官方请求方法（GET/POST），浏览器内 JS-SDK 与存档 SDK 为非 HTTP 方法
METHODS = {
    "AUTH-01": "GET",
    "CT-01": "GET", "CT-02": "GET", "CT-03": "GET",
    "EC-01": "GET", "EC-02": "GET",
    "EC-03": "POST", "EC-04": "POST", "EC-05": "POST", "EC-06": "POST",
    "MSG-01": "POST", "MSG-02": "POST", "MSG-03": "POST",
    "TB-01": "浏览器内（无 HTTP 方法）", "TB-02": "浏览器内（无 HTTP 方法）",
    "CB-01": "POST", "CB-02": "POST", "CB-03": "POST",
    "GRP-01": "POST", "GRP-02": "POST",
    "AR": "SDK（非 HTTP）",
}
METHOD_ENUM = ("GET", "POST", "浏览器内（无 HTTP 方法）", "SDK（非 HTTP）")

# 权限枚举到主表权限栏必须出现的标志词（用于 verify_offline 的权限口径校验）
PERM_TOKENS = {
    "自建": ("自建应用",),
    "通讯录": ("通讯录",),
    "客户联系": ("客户联系",),
    "自建+客户联系": ("自建应用", "客户联系"),
    "存档": ("存档",),
}

# 个人信息字段列必须出现的真实敏感词（标识类字段不算 PII）
PII_SENSITIVE = ("姓名", "name", "手机", "mobile", "邮箱", "email", "备注", "remark", "描述", "description", "部门", "职位", "标签", "tag", "群名", "成员", "消息内容", "正文", "语音", "文件", "图片", "敏感词", "时间戳", "事件类型", "状态")
# 仅返回标识、不返回敏感字段的行（AUTH 无 PII、TB-01 仅入口与成员标识）
PII_EXEMPT = ("AUTH-01", "TB-01")
# 关键行的必含敏感字段（评审点名的 EC-02 手机号、CB-02 姓名/部门、AR 内容类别）
PII_REQUIRED = {"EC-02": ("mobile",), "CB-02": ("姓名", "部门"), "AR": ("员工：", "外部：", "内容：", "语音", "文件", "图片", "敏感词")}


def path_has_token(row_id, path_cell):
    """校验接口路径栏是否含该编号的端点或方法特征（JS-SDK 行须含 ww.* 方法名）。"""
    expected = PATHS.get(row_id)
    if expected is None:
        return False
    return expected["token"] in (path_cell or "")


def check_row(row_id, doc_id, path_cell):
    """校验一行的文档 id 与接口路径栏是否匹配映射表，返回问题列表（空列表表示通过）。"""
    expected = PATHS.get(row_id)
    if expected is None:
        return ["未登记的接口编号: " + str(row_id)]
    problems = []
    if doc_id != expected["doc"]:
        problems.append(
            "文档 id 与接口语义不符: " + row_id + " 应为 " + expected["doc"]
            + "（" + expected["name"] + "），实为 " + str(doc_id or "空")
        )
    if expected["token"] not in (path_cell or ""):
        problems.append(
            "接口路径栏缺少端点特征 " + expected["token"] + "（" + expected["name"] + "）"
        )
    return problems


if __name__ == "__main__":
    for row_id, meta in PATHS.items():
        print(row_id + " | " + meta["name"] + " | " + meta["doc"] + " | " + meta["token"])
