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
"""

PATHS = {
    "AUTH-01": {"name": "获取 access_token", "doc": "91039", "token": "cgi-bin/gettoken"},
    "CT-01": {"name": "获取部门列表", "doc": "90208", "token": "department/list"},
    "CT-02": {"name": "获取部门成员详情", "doc": "90201", "token": "user/list"},
    "CT-03": {"name": "读取成员", "doc": "90196", "token": "user/get"},
    "EC-01": {"name": "获取客户列表", "doc": "92113", "token": "externalcontact/list"},
    "EC-02": {"name": "获取客户详情", "doc": "92114", "token": "externalcontact/get"},
    "EC-03": {"name": "获取企业标签列表", "doc": "92117", "token": "get_corp_tag_list"},
    "EC-04": {"name": "添加企业标签", "doc": "92117", "token": "add_corp_tag"},
    "EC-05": {"name": "编辑企业标签", "doc": "92117", "token": "edit_corp_tag"},
    "EC-06": {"name": "删除企业标签", "doc": "92117", "token": "del_corp_tag"},
    "EC-07": {"name": "获取客户群列表", "doc": "92120", "token": "groupchat/list"},
    "EC-08": {"name": "获取客户群详情", "doc": "92122", "token": "groupchat/get"},
    "MSG-01": {"name": "发送应用消息", "doc": "90236", "token": "message/send"},
    "MSG-02": {"name": "模板卡片消息", "doc": "101032", "token": "template_card"},
    "MSG-03": {"name": "更新模板卡片消息", "doc": "94888", "token": "update_template_card"},
    "TB-01": {"name": "聊天工具栏入口识别", "doc": "91789", "token": "getContext"},
    "TB-02": {"name": "获取当前外部联系人", "doc": "100746", "token": "getCurExternalContact"},
    "CB-01": {"name": "回调配置与加解密", "doc": "90930", "token": "msg_signature"},
    "CB-02": {"name": "成员变更事件", "doc": "90970", "token": "change_contact"},
    "CB-03": {"name": "外部联系人变更事件", "doc": "92130", "token": "change_external_contact"},
    "AR": {"name": "会话内容存档", "doc": "91774", "token": "GetChatData"},
}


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
