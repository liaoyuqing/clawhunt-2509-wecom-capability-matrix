#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""企业微信接口编号与官方文档 path id 的静态映射表（R55 九列合并表口径，R1 返修）。

用途：给 check_matrix.py / verify_offline.py 提供「编号 → 语义 → 官方文档 id → 端点特征 → 权限类」的单一事实源。
2026-12-11 逐条实测页面标题与页内端点字符串，2026-12-18 返修复核；审计见 docs/checks/link-audit.txt。

字段：
  name   接口语义名（与主表第 1 格「编号 + 能力名」一致）
  doc    developer.work.weixin.qq.com/document/path/<doc>；22 行均为官方文档
  token  该行接口路径栏必须出现的端点或方法特征串
  class  能力归属（令牌/通讯录/客户联系/客户群/消息与回调/会话内容存档）
  perm   权限口径枚举（PERM_ENUM 白名单，verify_offline 逐行校验）
"""

PATHS = {
    "AUTH-01": {"name": "获取 access_token", "doc": "91039", "token": "cgi-bin/gettoken", "class": "令牌", "perm": "自建"},
    "CT-01": {"name": "获取部门列表", "doc": "90208", "token": "department/list", "class": "通讯录", "perm": "通讯录"},
    "CT-02": {"name": "获取部门成员详情", "doc": "90201", "token": "user/list", "class": "通讯录", "perm": "通讯录"},
    "CT-03": {"name": "读取成员", "doc": "90196", "token": "user/get", "class": "通讯录", "perm": "通讯录"},
    "EC-01": {"name": "获取客户列表", "doc": "92113", "token": "externalcontact/list", "class": "客户联系", "perm": "客户联系"},
    "EC-02": {"name": "获取客户详情", "doc": "92114", "token": "externalcontact/get", "class": "客户联系", "perm": "客户联系"},
    "EC-03": {"name": "获取企业标签列表", "doc": "92117", "token": "get_corp_tag_list", "class": "客户联系", "perm": "客户联系"},
    "EC-04": {"name": "添加企业标签", "doc": "92117", "token": "add_corp_tag", "class": "客户联系", "perm": "客户联系"},
    "EC-05": {"name": "编辑企业标签", "doc": "92117", "token": "edit_corp_tag", "class": "客户联系", "perm": "客户联系"},
    "EC-06": {"name": "删除企业标签", "doc": "92117", "token": "del_corp_tag", "class": "客户联系", "perm": "客户联系"},
    "EC-07": {"name": "给客户打标签", "doc": "92118", "token": "mark_tag", "class": "客户联系", "perm": "客户联系"},
    "GRP-01": {"name": "获取客户群列表", "doc": "92120", "token": "groupchat/list", "class": "客户群", "perm": "客户联系"},
    "GRP-02": {"name": "获取客户群详情", "doc": "92122", "token": "groupchat/get", "class": "客户群", "perm": "客户联系"},
    "MSG-01": {"name": "发送应用消息", "doc": "90236", "token": "message/send", "class": "消息与回调", "perm": "自建"},
    "MSG-02": {"name": "模板卡片消息", "doc": "101032", "token": "template_card", "class": "消息与回调", "perm": "自建"},
    "MSG-03": {"name": "更新模板卡片消息", "doc": "94888", "token": "update_template_card", "class": "消息与回调", "perm": "自建"},
    "TB-01": {"name": "聊天工具栏入口识别", "doc": "91789", "token": "ww.getContext", "class": "消息与回调", "perm": "客户联系"},
    "TB-02": {"name": "获取当前外部联系人", "doc": "100746", "token": "ww.getCurExternalContact", "class": "消息与回调", "perm": "客户联系"},
    "CB-01": {"name": "回调配置与加解密", "doc": "90930", "token": "msg_signature", "class": "消息与回调", "perm": "自建"},
    "CB-02": {"name": "成员变更事件", "doc": "90970", "token": "change_contact", "class": "消息与回调", "perm": "通讯录"},
    "CB-03": {"name": "外部联系人变更事件", "doc": "92130", "token": "change_external_contact", "class": "消息与回调", "perm": "客户联系"},
    "AR-01": {"name": "会话内容存档", "doc": "91774", "token": "GetChatData", "class": "会话内容存档", "perm": "存档"},
}

PERM_ENUM = ("自建", "通讯录", "客户联系", "存档")

# 权限枚举到权限栏必须出现的标志词
PERM_TOKENS = {
    "自建": ("自建应用",),
    "通讯录": ("通讯录",),
    "客户联系": ("自建应用", "客户联系"),
    "存档": ("存档",),
}

# 官方请求方法（JS-SDK 与存档 SDK 非 HTTP 方法）
METHODS = {
    "AUTH-01": "GET",
    "CT-01": "GET", "CT-02": "GET", "CT-03": "GET",
    "EC-01": "GET", "EC-02": "GET",
    "EC-03": "POST", "EC-04": "POST", "EC-05": "POST", "EC-06": "POST",
    "MSG-01": "POST", "MSG-02": "POST", "MSG-03": "POST",
    "TB-01": "浏览器内（无 HTTP 方法）", "TB-02": "浏览器内（无 HTTP 方法）",
    "CB-01": "POST", "CB-02": "POST", "CB-03": "POST",
    "GRP-01": "POST", "GRP-02": "POST",
    "AR-01": "SDK（非 HTTP）",
}
METHOD_ENUM = ("GET", "POST", "浏览器内（无 HTTP 方法）", "SDK（非 HTTP）")

# 个人信息字段列必须出现的真实敏感词（纯标识不算 PII）
PII_SENSITIVE = ("姓名", "name", "手机", "mobile", "邮箱", "email", "备注", "remark", "描述", "description", "部门", "职位", "标签", "tag", "群名", "成员", "消息内容", "正文", "语音", "文件", "图片", "敏感词", "时间戳", "事件类型")
# 仅返回标识或密文、不含明文字段的行（AUTH 无 PII；TB-01 仅入口标识；EC-01 仅客户标识；CB-01 载荷为密文；CB-03 仅事件标识与变更类型）
PII_EXEMPT = ("AUTH-01", "TB-01", "EC-01", "CB-01", "CB-03")
# 关键行必含的敏感字段
PII_REQUIRED = {"EC-02": ("mobile",), "CB-02": ("姓名", "部门"), "AR-01": ("员工：", "外部：", "内容：")}

# 使用 90312 官方基础频率的接口行（返修1）；校验官方四项数值与文档号
BASE_FREQ_ROWS = ("CT-01", "CT-02", "CT-03", "EC-01", "EC-02", "EC-03", "EC-04", "EC-05", "EC-06", "EC-07", "GRP-01", "GRP-02", "MSG-03")
BASE_FREQ_TOKENS = ("1 万次/分", "15 万次/小时", "2 万次/分", "60 万次/小时", "90312")

# 对接点栏允许的工单原名
HOOK_NAMES = ("CRM 联系人", "员工 AI 助手", "管家", "资源对接", "商机流转", "知识库与 SOP 工作台")


def expected_doc(row_id):
    """返回该编号应填的官方文档 id。"""
    meta = PATHS.get(row_id)
    return None if meta is None else meta["doc"]


def path_has_token(row_id, path_cell):
    """接口路径栏是否含该编号的端点或方法特征。"""
    meta = PATHS.get(row_id)
    if meta is None:
        return False
    return meta["token"] in (path_cell or "")


def check_row(row_id, doc_id, path_cell):
    """校验一行的文档 id 与接口路径栏，返回问题列表（空表示通过）。"""
    meta = PATHS.get(row_id)
    if meta is None:
        return ["未登记的接口编号: " + str(row_id)]
    problems = []
    if doc_id != meta["doc"]:
        problems.append("文档 id 与接口语义不符: " + row_id + " 应为 " + meta["doc"] + "（" + meta["name"] + "），实为 " + str(doc_id or "空"))
    if meta["token"] not in (path_cell or ""):
        problems.append("接口路径栏缺少端点特征 " + meta["token"] + "（" + meta["name"] + "）")
    return problems


if __name__ == "__main__":
    for row_id, meta in PATHS.items():
        print(row_id + " | " + meta["name"] + " | " + str(meta["doc"]) + " | " + meta["token"])
