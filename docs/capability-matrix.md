# 企业微信接入能力与合规清单

本清单用于评估企业微信在 CRM 联系人、员工 AI 助手、管家三条业务线上的接入可行性。清单共 7 张表、26 个能力项，覆盖 6 类接口能力与会话内容存档专项：六类是令牌、通讯录、客户联系、应用消息、聊天工具栏、回调事件；客户标签（EC-03）与客户群（EC-04、EC-05）是第 3 类「客户联系」的子项，不是独立类别，三者同属 /cgi-bin/externalcontact/* 接口族；appchat/* 内部群聊不属于客户联系，不在本清单。会话内容存档单列为合规决策项，不计入六类。

## 文档信息

- 清单版本：v1.0
- 取证日期：2026-12-11（表中「查阅日期」为逐条访问官方文档的日期）
- 接口域名：qyapi.weixin.qq.com（服务端）；客户端能力走企业微信 JS-SDK
- 适用对象：自建应用为主，代开发与第三方应用差异在权限栏单独标注
- 数据声明：本文不含任何真实客户或成员数据，涉及的 ID 与名称为虚构样例

## 阅读说明

每行固定 10 列，其中第 3 至第 8 列为 AC1 要求的 6 栏：接口路径、应用类型与权限、调用频率限制、管理后台配置、个人信息字段、一期对接点。第 9 列为官方文档链接，第 10 列为查阅日期。

频控口径统一引用官方《访问频率限制》（文档 90312）：每企业单个 cgi 接口不超过 1 万次/分钟、15 万次/小时；每 IP 不超过 2 万次/分钟、60 万次/小时。发送消息另有独立频控，见 MSG-01。

「一期对接点」列中的 CRM 联系人、员工 AI 助手、管家，分别对应一期的客户主数据模块、员工侧智能助理模块与服务派单模块。

## 1. 令牌与鉴权

| 编号 | 能力项 | 接口路径 | 应用类型与权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 一期对接点 | 官方文档 | 查阅日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AUTH-01 | 获取 access_token | `GET /cgi-bin/gettoken?corpid=<corpid>&corpsecret=<corpsecret>` | 自建应用；每个应用使用独立 secret；仅允许后端调用，禁止下发到前端或客户端 | 官方要求缓存复用，不可频繁调用；有效期 expires_in 为 7200 秒，缓存至少保留 512 字节，提前失效需重新获取；整体受 90312 基础频控约束 | 应用管理-自建应用创建应用并获取 corpid 与 secret（secret 仅展示一次）；配置企业可信 IP；启用应用 | 无个人信息；返回 access_token 与 expires_in | 作为统一令牌网关，按应用与租户分键缓存，CRM 联系人同步、员工 AI 助手推送、管家回调服务共用 | https://developer.work.weixin.qq.com/document/path/91039 | 2026-12-11 |

## 2. 通讯录读取

| 编号 | 能力项 | 接口路径 | 应用类型与权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 一期对接点 | 官方文档 | 查阅日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CT-01 | 获取部门列表 | GET /cgi-bin/department/list | 自建应用；只需通讯录读取权限，且仅能读取应用可见范围内的部门；自建应用不能编辑通讯录；2022-08-15 后通讯录同步的新 IP 不可调用该接口 | 受 90312 基础频控约束；官方提示该接口性能较低，组织规模大时建议改用子部门 ID 列表接口加单个部门详情接口 | 在通讯录中把目标部门加入应用可见范围；若走通讯录同步则需在管理工具开启 API 同步并配置可信 IP | 部门 id、name、name_en、department_leader（负责人 userid）、parentid、order；不含成员敏感字段 | CRM 组织架构树映射为 org_unit；管家按部门分派工单 | https://developer.work.weixin.qq.com/document/path/90208 | 2026-12-11 |
| CT-02 | 获取部门成员详情 | GET /cgi-bin/user/list?department_id=ID | 自建应用；须具备该部门查看权限；2022-06-20 起，除通讯录同步外，基础应用及新创建的自建应用、代开发应用不再返回头像、性别、手机、邮箱、企业邮箱、二维码、地址 | 受 90312 基础频控约束；按部门递归拉取时需自建批量与缓存策略，避免全量高频刷新 | 应用可见范围包含目标部门；敏感字段需成员完成 OAuth2 网页授权后另调获取访问用户敏感信息接口 | userid、name、department、position、mobile、gender、email、biz_mail、avatar、telephone、address、direct_leader、extattr、external_profile；敏感项默认不返回 | CRM 联系人负责人映射（userid 到员工）；员工 AI 助手通讯录上下文；管家人员选择器 | https://developer.work.weixin.qq.com/document/path/90201 | 2026-12-11 |
| CT-03 | 读取成员 | GET /cgi-bin/user/get?userid=ID | 自建应用；须具备该成员查看权限；敏感字段限制同 CT-02，需成员授权后才可获取 | 受 90312 基础频控约束 | 应用可见范围包含该成员；敏感字段走 OAuth2 网页授权，需配置可信域名并完成成员授权 | userid、name、department、position、mobile、gender、email、biz_mail、avatar、thumb_avatar、telephone、address、qr_code、extattr、external_profile | 管家查看对接人名片；员工 AI 助手按员工画像生成话术建议 | https://developer.work.weixin.qq.com/document/path/90196 | 2026-12-11 |

## 3. 客户联系

| 编号 | 能力项 | 接口路径 | 应用类型与权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 一期对接点 | 官方文档 | 查阅日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EC-01 | 获取客户列表 | GET /cgi-bin/externalcontact/list?userid=ID | 自建应用须加入「客户联系-可调用接口的应用」；代开发与第三方应用需「客户基础信息」权限；仅返回可见范围内已配置客户联系功能的成员；2023-12-01 起不再支持系统应用 secret（存量除外） | 受 90312 基础频控约束 | 客户与上下游-客户联系中配置使用范围；把应用加入可调用接口的应用；获取客户联系 secret；配置可信 IP；成员需开启客户联系功能 | external_userid（外部联系人标识）；不返回姓名、手机号等资料 | CRM 联系人外部身份主键；管家按跟进人聚合客户 | https://developer.work.weixin.qq.com/document/path/92113 | 2026-12-11 |
| EC-02 | 获取客户详情 | GET /cgi-bin/externalcontact/get?external_userid=ID&cursor=CURSOR | 同 EC-01；仅可见范围内成员；单个客户跟进人超过 500 人时需使用 cursor 分页 | 受 90312 基础频控约束；分页拉取需控速并缓存 | 同 EC-01；客户联系 secret 与可信 IP | external_userid、name、avatar、type、gender、unionid、corp_name、corp_full_name、position、follow_user（含 userid、remark、description、tags、remark_mobiles、add_way、oper_userid）、external_profile | CRM 联系人卡片与企业标签；员工 AI 助手客户摘要；管家服务档案 | https://developer.work.weixin.qq.com/document/path/92114 | 2026-12-11 |
| EC-03 | 获取企业标签列表 | POST /cgi-bin/externalcontact/get_corp_tag_list | 自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签 | 受 90312 基础频控约束；建议按增量拉取并缓存标签库 | 客户联系中维护企业标签库；把应用加入可调用接口的应用；配置可信 IP | tag_group 的 group_id、name、create_time、order；tag 的 id、name、order、deleted；标签本身不含个人信息 | CRM 会员等级与行业标签映射；管家服务分层 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-04 | 添加企业标签 | POST /cgi-bin/externalcontact/add_corp_tag | 自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签；新增标签计入每企业 1 万个上限 | 受 90312 基础频控约束 | 客户联系中维护企业标签库；把应用加入可调用接口的应用；配置可信 IP | 新建 tag_group 与 tag 的 id、name、order；标签本身不含个人信息 | CRM 标签映射写入；管家服务分层落库 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-05 | 编辑企业标签 | POST /cgi-bin/externalcontact/edit_corp_tag | 自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签 | 受 90312 基础频控约束 | 客户联系中维护企业标签库；把应用加入可调用接口的应用；配置可信 IP | 被修改的 tag id、name、order 与所属 group_id | CRM 标签改名与排序同步 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-06 | 删除企业标签 | POST /cgi-bin/externalcontact/del_corp_tag | 自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签 | 受 90312 基础频控约束 | 客户联系中维护企业标签库；把应用加入可调用接口的应用；配置可信 IP | 被删除的 tag id、所属 group_id；客户身上的关联标签随之解除 | CRM 标签下线与历史数据清理 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-07 | 获取客户群列表 | POST /cgi-bin/externalcontact/groupchat/list | 自建应用须为可调用接口的应用；第三方与代开发需「客户基础信息」；群主须在应用可见范围内 | 受 90312 基础频控约束；limit 取值 1 至 1000；未指定 owner_filter 且可见范围超过 1000 人群主时返回错误码 81017；旧版 offset 加分页上限 5 万将废弃 | 客户联系可调用应用；群主加入可见范围；配置可信 IP | chat_id、status（群跟进状态）；不返回成员资料 | CRM 客户群对象；管家群运营台账 | https://developer.work.weixin.qq.com/document/path/92120 | 2026-12-11 |
| EC-08 | 获取客户群详情 | POST /cgi-bin/externalcontact/groupchat/get | 同 EC-07；群主须在应用可见范围内 | 受 90312 基础频控约束；群变更后部分字段异步更新，需重试拉取 | 同 EC-07；need_name 为 1 时才返回成员昵称 | chat_id、name、owner、notice、member_list（userid、type、unionid、join_time、join_scene、group_nickname、name）、admin_list、member_version | 管家群画像；员工 AI 助手群摘要（仅元数据，不含聊天内容） | https://developer.work.weixin.qq.com/document/path/92122 | 2026-12-11 |

## 4. 应用消息与模板卡片

| 编号 | 能力项 | 接口路径 | 应用类型与权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 一期对接点 | 官方文档 | 查阅日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MSG-01 | 发送应用消息 | POST /cgi-bin/message/send | 自建应用；需 agentid 与 secret；接收人须在应用可见范围内并具备接口许可 | 每应用每天不超过账号上限乘以 200 人次；同一成员不超过 30 次/分钟、1000 次/小时，超出部分直接丢弃；该频控独立于 90312；官方建议避开整点与半点集中发送 | 配置应用可见范围与 agentid；配置可信 IP；如需卡片交互需配置回调地址 | 请求侧 touser、toparty、totag 为 userid、部门 id、标签 id；响应含 msgid、invaliduser、unlicenseduser | 员工 AI 助手推送待办与提醒；管家工单通知；CRM 商机提醒 | https://developer.work.weixin.qq.com/document/path/90236 | 2026-12-11 |
| MSG-02 | 模板卡片消息（与 MSG-01 同一 cgi，msgtype=template_card） | POST /cgi-bin/message/send（msgtype=template_card） | 自建应用；按钮交互需配置回调并使用 response_code | 同 MSG-01 | 应用可见范围与回调配置；卡片跳转需配置可信域名或小程序 appid | 接收人 userid；卡片正文属业务数据，不得写入敏感个人信息 | 员工 AI 助手任务卡片（确认、改期）；管家服务评价卡片 | https://developer.work.weixin.qq.com/document/path/101032 | 2026-12-11 |
| MSG-03 | 更新模板卡片消息 | POST /cgi-bin/message/update_template_card | 自建应用；response_code 有效期 72 小时且仅可使用一次 | 受 90312 基础频控约束，并占用 MSG-01 的消息频控额度 | 同 MSG-02；配置按钮回调地址 | userid、response_code（会话级凭证，仅用于更新当次卡片） | 管家工单状态回写卡片；员工 AI 助手多轮确认 | https://developer.work.weixin.qq.com/document/path/94888 | 2026-12-11 |

## 5. 聊天工具栏与侧边栏

| 编号 | 能力项 | 接口路径 | 应用类型与权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 一期对接点 | 官方文档 | 查阅日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TB-01 | 聊天工具栏入口识别 | 客户端 JS-SDK ww.getContext（官方文档 path/91789，非服务端 cgi） | 自建应用配置到聊天工具栏；应用可见范围；页面需完成 JS-SDK 签名 | jsapi_ticket 每企业每小时不超过 400 次、单应用每小时不超过 100 次 | 应用管理-自建应用-聊天工具栏配置页面地址；配置可信域名与 JS 安全域名 | entry 值（single_chat_tools、group_chat_tools 等）；不含个人信息 | 企业微信只提供 JS-SDK 会话上下文（ww.getContext）；侧边栏页面 DOM 与数据由本应用页面自行渲染，企业微信没有服务端渲染侧边栏的开放接口；管家入口鉴权与 CRM 页面容器由本应用承担 | https://developer.work.weixin.qq.com/document/path/91789 | 2026-12-11 |
| TB-02 | 获取当前外部联系人 | 客户端 JS-SDK ww.getCurExternalContact（官方文档 path/100746，非服务端 cgi） | 须以应用身份注册；入口仅限联系人详情页与外部单聊工具栏；营销获客类应用仅能获取其带来的客户 | 客户端本地调用，无服务端频控；依赖 jsapi_ticket 签名，签名额度同 TB-01 | 配置聊天工具栏与可信域名；应用需具备客户联系权限 | userId，即当前会话的 external_userid | 企业微信只返回 external_userid；侧边栏页面的 CRM 摘要由本应用页面经本系统后端 /api/crm/contacts/{external_userid} 读取并渲染；appchat/* 是群聊会话接口，与侧边栏无关 | https://developer.work.weixin.qq.com/document/path/100746 | 2026-12-11 |

## 6. 回调事件

| 编号 | 能力项 | 接口路径 | 应用类型与权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 一期对接点 | 官方文档 | 查阅日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CB-01 | 回调配置与加解密 | 管理后台配置接收事件 URL；服务端实现 GET 验证与 POST 接收（官方文档 path/90930，非业务 cgi 路径） | 自建应用；通讯录回调需通讯录同步或代开发应用能力；客户联系回调需加入可调用接口的应用 | 企业微信推送侧控速；企业须在 1 秒内完成 GET 验证响应；事件按官方策略重试 | 应用详情-接收消息中设置 URL、Token、EncodingAESKey；通讯录同步与客户联系分别配置；回调出口配置可信 IP | 事件体含 userid、ExternalUserID、部门 id、变更类型等，传输过程加密 | CRM 联系人变更订阅；管家工单触发；员工 AI 助手事件总线 | https://developer.work.weixin.qq.com/document/path/90930 | 2026-12-11 |
| CB-02 | 成员变更事件 | 回调事件 change_contact（create_user、update_user、delete_user；官方文档 path/90970，推送式无 cgi 路径） | 通讯录同步助手、代开发自建应用或上游共享应用；自建应用接收需在应用内配置接收消息 | 随成员变更推送；2022-08-15 后通讯录助手新配置的 URL 仅回调 UserID 与 Department | 通讯录同步的接收事件服务器，或应用接收消息配置；配置可信 IP | UserID、Name、Department、MainDepartment、Position、Mobile、Gender、Email、Avatar、Address、ExtAttr（字段随配置变化） | CRM 员工主数据增量同步；管家人员异动处理 | https://developer.work.weixin.qq.com/document/path/90970 | 2026-12-11 |
| CB-03 | 外部联系人添加与删除事件 | 回调事件 change_external_contact（add_external_contact、add_half_external_contact、edit_external_contact、del_external_contact、del_follow_user；官方文档 path/92130，推送式无 cgi 路径） | 自建应用须加入客户联系可调用接口的应用，并开启外部联系人变更回调；代开发需客户基础信息权限 | 随事件推送；事件不含聊天内容 | 客户联系的接收事件服务器；可调用应用配置；可信 IP | UserID（服务人员）、ExternalUserID、State、WelcomeCode | CRM 联系人自动建档与解绑；管家欢迎语与服务任务 | https://developer.work.weixin.qq.com/document/path/92130 | 2026-12-11 |

## 7. 会话内容存档（专项）

本节为二期纳入与否的决策项，接口与合规要求一并列出，一期不做真实调用。

| 编号 | 能力项 | 接口路径 | 应用类型与权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 一期对接点 | 官方文档 | 查阅日期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AR-01 | 会话存档开通与员工告知 | 管理后台开通并配置 RSA2048 公钥（官方文档 path/91361，非服务端接口）；客户端展示告知页 | 需单独购买会话存档版本（办公版、服务版、企业版）；使用会话存档 secret；由管理员在管理后台配置 | 不适用（配置项，无调用频控） | 管理工具-会话内容存档中开通，设置开启范围（成员、部门、标签）、可信 IP、RSA2048 公钥；员工客户端版本不低于 2.8.9 | 员工 userid、外部联系人 external_userid、会话内容（文本、图片、文件等，属高度敏感信息） | 二期决策项，一期不对接；若纳入，仅供 CRM 服务质检离线使用 | https://developer.work.weixin.qq.com/document/path/91361 | 2026-12-11 |
| AR-02 | 拉取会话数据 | 官方 SDK GetChatData 与 DecryptData（无公开 HTTP 路径） | 会话存档 secret；仅开启范围内成员；需用 RSA 私钥解密 | 单次不超过 1000 条；仅可拉取最近 5 天数据；错误码 10009 为 IP 非法、10010 为数据过期 | 上传公钥、配置可信 IP、设置开启范围；SDK 部署在客户自有服务器 | 消息体的 from、tolist、roomid、msgtype、seq 与文本内容，含个人信息与商业信息 | 不纳入二期首批；若纳入仅作合规审计，需单独授权与加密存储 | https://developer.work.weixin.qq.com/document/path/91774 | 2026-12-11 |
| AR-03 | 拉取会话媒体文件 | 官方 SDK GetMediaData（无公开 HTTP 路径，media_id 由 GetChatData 返回） | 同 AR-02；媒体文件仍需私钥解密 | 单条媒体按 media_id 拉取，仅在 5 天窗口内有效；拉取过快需退避 | 同 AR-02 | 图片、语音、文件等媒体二进制与文件名，属高度敏感信息 | 不纳入二期首批；若纳入需独立加密存储与访问审计 | https://developer.work.weixin.qq.com/document/path/91774 | 2026-12-11 |
| AR-04 | 获取开启成员列表 | POST /cgi-bin/msgaudit/get_permit_user_list | 会话存档应用 secret | 受 90312 基础频控约束 | 设置开启范围（成员、部门、标签）；购买人数上限 | userid 列表（仅生效成员） | 合规范围核对（与 CRM 员工名单比对） | https://developer.work.weixin.qq.com/document/path/91614 | 2026-12-11 |
| AR-05 | 获取会话同意情况 | POST /cgi-bin/msgaudit/check_single_agree | 会话存档应用 secret | 单次查询不超过 100 条；受 90312 基础频控约束 | 开启存档；外部联系人按会话粒度同意 | userid、exteranalopenid、agree_status、status_change_time | 不纳入；若纳入用于同意状态校验 | https://developer.work.weixin.qq.com/document/path/91782 | 2026-12-11 |
| AR-06 | 客户同意存档事件 | 回调事件 change_external_contact 下的 msg_audit_approved，由企业微信推送到接收事件 URL（非主动 API） | 会话存档能力加客户联系回调配置 | 随事件推送，无请求式调用频控 | 配置接收事件服务器；开启存档 | UserID、ExternalUserID、WelcomeCode | 不纳入；若纳入作为同意证据链 | https://developer.work.weixin.qq.com/document/path/92005 | 2026-12-11 |

## 8. 统计

- 能力项合计：26 行（AUTH-01 共 1 行；CT-01 至 CT-03 共 3 行；EC-01 至 EC-08 共 8 行；MSG-01 至 MSG-03 共 3 行；TB-01 至 TB-02 共 2 行；CB-01 至 CB-03 共 3 行；AR-01 至 AR-06 共 6 行）
- 覆盖 6 类能力加 1 个存档专项，每项 6 栏齐全，均附官方文档链接与查阅日期
- 链接可达性与行数统计见 docs/checks 目录
