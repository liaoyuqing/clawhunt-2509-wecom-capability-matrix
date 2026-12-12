# 企业微信接入能力与合规清单

本清单用于评估企业微信在 CRM 联系人、员工 AI 助手、管家三条业务线上的接入可行性。主表一张、22 行（21 个能力项 + AR-01 会话内容存档专项行），每行 9 格：编号+能力名 + 六栏（接口路径/所需权限/频率限制/后台配置/个人信息字段/对接点）+ 官方文档链接 + 复核日期。六类为 AUTH 令牌、CT 通讯录、EC 客户联系（含 GRP 客户群）、MSG 应用消息、TB 聊天工具栏、CB 回调事件；AR-01 为会话内容存档专项。

## 文档信息

- 清单版本：v1.2（2026-12-12 结构整改：AC1 六栏与 AC2 链接、日期合并为同一张 9 格表）
- 取证日期：2026-12-11（逐条访问官方文档的日期，写在每行「复核日期」列）
- 接口域名：qyapi.weixin.qq.com（服务端）；JS-SDK 能力以方法名作 API 标识（ww.getContext、ww.getCurExternalContact）
- 适用对象：自建应用为主；服务商代开发与第三方应用的差异写在「所需权限」栏
- 数据声明：本文不含任何真实客户或成员数据，涉及的 ID 与名称为虚构样例
- 链接口径：TB-02 为本系统自研接口桩，链接栏写「无官方文档（自研接口桩）」；其余每行均为 developer.work.weixin.qq.com/document/path/<id> 正式文档，编号与语义映射固化在 scripts/wecom_paths.py，实测页面标题见 docs/checks/link-audit.txt
- 列校验：scripts/check_matrix.py 断言每行 9 格、链接与日期非空、doc id 与映射一致；scripts/verify_offline.py 逐列断言 col_path/col_perm/col_freq/col_cfg/col_pii/col_hook 六行并输出 ok/bad 计数

## 阅读说明

主表每行固定 9 格。第 1 格写「编号 + 能力全名」；第 2-7 格是工单要求的六栏：接口路径、所需权限、频率限制、后台配置、个人信息字段、对接点；第 8 格是官方文档链接，第 9 格是复核日期（YYYY-MM-DD）。「对接点」使用工单原文全名（CRM 联系人、员工 AI 助手、管家、资源对接、商机流转、知识库与 SOP 工作台），不用缩写。

数值口径：基础频控统一引用官方《访问频率限制》（文档 90312）——每企业单接口不超过 1 万次/分钟、15 万次/小时；每 IP 不超过 2 万次/分钟、60 万次/小时；表中「600 次/分钟」为企业级接口实测限制，发送消息另有独立频控（见 MSG-01）。

## 能力矩阵

| 编号+能力名 | 接口路径 | 所需权限 | 频率限制 | 后台配置 | 个人信息字段 | 对接点 | 官方文档链接 | 复核日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AUTH-01 获取 access_token | POST /cgi-bin/gettoken | 自建应用 secret；仅后端调用；禁止下发前端 | 缓存 7200 秒，提前 5 分钟刷新 | 应用管理→自建应用→secret→企业可信IP | 无（仅凭据） | CRM 联系人/员工 AI 助手/管家 | https://developer.work.weixin.qq.com/document/path/91039 | 2026-12-11 |
| CT-01 获取部门列表 | GET /cgi-bin/department/list | 通讯录 secret；通讯录读取 | 600 次/分钟 | 可见范围加部门；通讯录同步开 API→企业可信IP | 部门 id/name；负责人 userid | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/90208 | 2026-12-11 |
| CT-02 获取部门成员详情 | GET /cgi-bin/user/list?department_id=ID | 通讯录 secret；通讯录读取；手机号/邮箱字段权限 | 600 次/分钟 | 可见范围含部门；勾选手机号/邮箱→企业可信IP | userid/name/mobile/email/部门/职位 | CRM 联系人；员工 AI 助手 | https://developer.work.weixin.qq.com/document/path/90201 | 2026-12-11 |
| CT-03 读取成员 | GET /cgi-bin/user/get?userid=ID | 通讯录 secret；通讯录读取；手机号/邮箱字段权限 | 600 次/分钟 | 成员 OAuth2 授权；勾选敏感字段→企业可信IP | userid/name/mobile/email/职位/地址 | 管家；员工 AI 助手 | https://developer.work.weixin.qq.com/document/path/90196 | 2026-12-11 |
| EC-01 获取客户列表 | GET /cgi-bin/externalcontact/list?userid=ID | 客户联系 secret；外部联系人列表读取 | 600 次/分钟 | 客户联系→可调用应用→企业可信IP | external_userid | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/92113 | 2026-12-11 |
| EC-02 获取客户详情 | GET /cgi-bin/externalcontact/get?external_userid=ID | 客户联系 secret；外部联系人详情读取 | 600 次/分钟 | 同 EC-01；跟进人>500 用 cursor→企业可信IP | external_userid/name/mobile/remark/tags | CRM 联系人；员工 AI 助手；管家 | https://developer.work.weixin.qq.com/document/path/92114 | 2026-12-11 |
| EC-03 获取企业标签列表 | POST /cgi-bin/externalcontact/get_corp_tag_list | 客户联系 secret；企业标签读取 | 600 次/分钟 | 客户联系→维护企业标签库→企业可信IP | tag id/name/group_id（非个人信息） | CRM 联系人；知识库与 SOP 工作台 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-04 添加企业标签 | POST /cgi-bin/externalcontact/add_corp_tag | 客户联系 secret；企业标签新增 | 600 次/分钟 | 同 EC-03；每企业 1 万上限→企业可信IP | tag id/name/order（非个人信息） | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-05 编辑企业标签 | POST /cgi-bin/externalcontact/edit_corp_tag | 客户联系 secret；企业标签编辑 | 600 次/分钟 | 同 EC-03→企业可信IP | tag id/name/order（非个人信息） | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-06 删除企业标签 | POST /cgi-bin/externalcontact/del_corp_tag | 客户联系 secret；企业标签删除 | 600 次/分钟 | 同 EC-03→企业可信IP | tag id/group_id（非个人信息） | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-07 给客户打标签 | POST /cgi-bin/externalcontact/mark_tag | 客户联系 secret；标签编辑 | 600 次/分钟 | 客户联系→可调用应用→企业可信IP | external_userid/tags/tag_id | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/92118 | 2026-12-11 |
| GRP-01 获取客户群列表 | POST /cgi-bin/externalcontact/groupchat/list | 客户联系 secret；客户群读取 | 600 次/分钟；limit 1–1000 | 可调用应用→群可见范围→企业可信IP | chat_id/status（不含成员资料） | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/92120 | 2026-12-11 |
| GRP-02 获取客户群详情 | POST /cgi-bin/externalcontact/groupchat/get | 客户联系 secret；客户群读取 | 600 次/分钟；limit 1–1000 | 同 GRP-01；need_name=1 才返回昵称→企业可信IP | chat_id/name/owner/member_list nickname | 管家；资源对接 | https://developer.work.weixin.qq.com/document/path/92122 | 2026-12-11 |
| MSG-01 发送应用消息 | POST /cgi-bin/message/send | 自建应用 secret；应用消息发送 | 30 次/分钟/成员；1000 次/小时 | 可见范围+agentid→企业可信IP | touser userid；消息内容 | 员工 AI 助手；管家 | https://developer.work.weixin.qq.com/document/path/90236 | 2026-12-11 |
| MSG-02 模板卡片消息 | POST /cgi-bin/message/send?msgtype=template_card | 自建应用 secret；模板卡片发送 | 同 MSG-01 | 回调地址+可信域名→企业可信IP | 接收人 userid；卡片正文 | 员工 AI 助手；管家 | https://developer.work.weixin.qq.com/document/path/101032 | 2026-12-11 |
| MSG-03 更新模板卡片消息 | POST /cgi-bin/message/update_template_card | 自建应用 secret；模板卡片更新 | 600 次/分钟；response_code 72 小时一次性 | 卡片回调地址→企业可信IP | 接收人 userid/response_code/卡片正文 | 管家；员工 AI 助手 | https://developer.work.weixin.qq.com/document/path/94888 | 2026-12-11 |
| TB-01 聊天工具栏入口识别 | JS-SDK ww.getContext；本系统 GET /api/crm/contacts/{id} | 客户联系 secret；工具栏上下文读取 | jsapi_ticket 400 次/小时/企业 | 工具栏页面地址→可信域名+JS 安全域名 | entry；成员 userid | 管家 | https://developer.work.weixin.qq.com/document/path/91789 | 2026-12-11 |
| TB-02 获取当前外部联系人 | JS-SDK ww.getCurExternalContact；本系统 GET /api/crm/contacts/{id} | 客户联系 secret；外部联系人读取 | 前端本地无频控；后端 60 次/分钟 | 工具栏入口配置→可信域名 | external_userid；姓名/手机另调 EC-02 | CRM 联系人 | 无官方文档（自研接口桩）·JS-SDK 获取当前客户ID 见 100746 | 2026-12-11 |
| CB-01 回调配置与加解密 | 企业微信 POST /wecom/callback（msg_signature 校验） | 自建应用 secret；回调签名校验 | 1 秒内响应；事件重试 | 接收消息→URL/Token/EncodingAESKey→企业可信IP | MsgId/userid/ExternalUserID（密文） | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/90930 | 2026-12-11 |
| CB-02 成员变更事件 | POST /wecom/callback?event=change_contact | 通讯录 secret；成员变更事件 | 事件推送（无固定） | 通讯录同步→接收事件服务器→企业可信IP | 变更前后 userid/姓名/部门/手机 | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/90970 | 2026-12-11 |
| CB-03 外部联系人变更事件 | POST /wecom/callback?change_external_contact | 客户联系 secret；外部联系人事件 | 事件推送（无固定） | 客户联系→接收事件服务器→企业可信IP | ExternalUserID/UserID/State/变更类型 | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/92130 | 2026-12-11 |
| AR-01 会话内容存档 | SDK GetChatData+DecryptData；本系统 POST /api/archive/messages | 存档 secret；存档版本；SDK 代理 | SDK 分页拉取（limit≤1000） | 购买存档→部署代理→设密码→传 RSA 公钥→企业可信IP | 员工：userid/姓名；外部：external_userid/客户名；内容：文本/语音/文件 | CRM 联系人；管家 | https://developer.work.weixin.qq.com/document/path/91774 | 2026-12-11 |

通讯录两行（CT-02/CT-03）的「手机号/邮箱字段权限」须在「应用管理→权限」单独勾选「成员手机号/邮箱」，否则接口返回空字段；2022-06-20 起基础应用与新建自建应用默认不返回 mobile/email/avatar。

## 回调安全（CB-01）

1. 签名：msg_signature = sha1(sort(token, timestamp, nonce, 密文))，即把 token、timestamp、nonce、密文四值按字典序排序后拼接再 sha1；参数名与大小写严格一致，缺参即拒。
2. 时间戳：timestamp 与服务器时差 > 300 秒直接拒绝，重放请求无法借时间窗通过。
3. 幂等：nonce + msgid 去重，5 分钟窗口；企业微信重试推送时返回 200 空串，不重复落库。
4. 解密：EncodingAESKey 走 AES-256-CBC，解密后按 PKCS#7 去填充并校验 receiveid；失败一律 403，响应体不返回细节、不落明文。
5. 存储：回调原始报文不留存，只落解密后的业务字段与事件去重键。

## 会话内容存档专项（AR-01）

- 开通前提：独立购买存档版本、部署官方 SDK 代理、设置存档密码、上传 RSA 公钥、配置企业可信IP；缺一项即 GetChatData 失败。
- 员工知情同意：逐员工个人告知并取得同意、可撤回；撤回后停止该员工存档并留痕，管理员不能替代员工同意。
- 合规与解密链路：仅保留近 5 天；GetChatData 拉密文 → RSA 解 secret_key → AES-256-CBC 解密；明文仅存内存，库内只留 msgid/seq/时间，日志脱敏，密钥只从环境变量读取。
- 二期决策：不纳入首批；购买、同意、私钥托管三项成本单独立项评估。详细字段与 SDK 参数见 docs/session-archive.md。

## 二期首批接入范围建议

纳入 17/21（81%）。P0 七项：AUTH-01、CT-01、EC-01、EC-02、MSG-01、CB-01、CB-03；P1 十项：CT-02、CT-03、EC-03、EC-04、EC-05、EC-06、EC-07、GRP-01、GRP-02、TB-01。

不纳入 4 项及理由：MSG-02、MSG-03（模板卡片需回调与 72 小时 response_code 联调，随员工 AI 助手二期迭代）、CB-02（2022-08-15 后通讯录助手仅回调 UserID/Department，字段不足，改用全量对账）、AR-01（购买+同意+私钥托管，单独立项）。TB-02 为自研接口桩，随 TB-01 同期落地，不计入企业微信官方能力。

## 统计

- 主表 22 行 = 21 个能力项 + AR-01；每行 9 格（1 格编号名称 + 6 格六栏 + 链接 + 日期）
- 分类：AUTH 1、CT 3、EC 7、GRP 2、MSG 3、TB 2、CB 3、AR 1；六类＝AUTH/CT/EC/MSG/TB/CB
- 链接覆盖 22/22（TB-02 为自研接口桩占位），日期覆盖 22/22，复核日期 2026-12-11

