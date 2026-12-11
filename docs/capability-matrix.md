# 企业微信接入能力与合规清单

本清单用于评估企业微信在 CRM 联系人、员工 AI 助手、管家三条业务线上的接入可行性。清单共 6 张分类表、22 个能力项（21 项能力 + 1 个会话存档专项），六类为：AUTH 令牌、CT 通讯录、EC 客户联系、MSG+CB 消息与回调（含 TB 工具栏）、GRP 客户群、AR 会话内容存档（SDK）。客户标签（EC-03 至 EC-06）属客户联系；客户群（GRP-01、GRP-02）独立成类；appchat/* 内部群聊不纳入。

## 文档信息

- 清单版本：v1.1
- 取证日期：2026-12-11（第 7 节独立表的「抓取日期」列为逐条访问官方文档的日期）
- 接口域名：qyapi.weixin.qq.com（服务端）；客户端能力走企业微信 JS-SDK，方法名即 API 标识（ww.getContext、ww.getCurExternalContact）
- 适用对象：自建应用为主，代开发与第三方应用差异在权限栏单独标注
- 数据声明：本文不含任何真实客户或成员数据，涉及的 ID 与名称为虚构样例
- 链接审计：接口编号与官方文档 path id 的对应由 scripts/wecom_paths.py 固化并逐行校验，22 行实测页面标题见 docs/checks/link-audit.txt
- 权限口径：每行权限栏以「权限类别：<枚举>；」开头，枚举取自 scripts/wecom_paths.py 的 PERM_ENUM（自建 / 通讯录 / 客户联系 / 自建+客户联系 / 存档）；聊天工具栏（TB-01、TB-02）归入消息与回调类，权限仍写「自建+客户联系」并含「客户联系」标志词；verify_offline.py 逐行校验枚举与标志词，非法即 exit 1
- 列校验：主表每项为能力名 + 6 个数据列——接口路径、所需权限、调用频率限制、管理后台配置、个人信息字段、对接点（字段与对接点各占一列）；verify_offline.py 逐列断言并输出 col_path/col_perm/col_freq/col_cfg/col_pii/col_hook 六行（数据列 6、合计 7 列）；官方文档链接与抓取日期不占主表列，放在第 7 节独立表（编号/官方文档链接/抓取日期），交付正文的片段 A 同样按 7 段断言并对独立表做链接覆盖与日期校验

## 阅读说明

主表每行固定 7 列：能力名（编号 + 能力全名）、接口路径、所需权限、调用频率限制、管理后台配置、个人信息字段、对接点。第 6 列写该项返回或涉及的个人信息字段，没有就写「无个人信息」；第 7 列写与一期模块的对接点，使用工单原文全名（CRM 联系人、员工 AI 助手、管家、资源对接、商机流转、知识库与 SOP 工作台），不用缩写。AC2 要求的官方文档链接与查阅日期移到底部第 7 节独立表，主表不再出现链接列，路径栏也不混排链接与日期。对没有服务端 cgi 的 5 项（TB-01、TB-02、CB-01、CB-02、AR）及同类事件项，接口路径栏写成「企业微信侧端点 + 本系统服务端对接点」两段式，并注明哪一侧是 HTTP 端点；客户端 JS-SDK 能力写明具体方法名作为 API 标识，不写泛指的「JS-SDK」。

频控口径统一引用官方《访问频率限制》（文档 90312）：每企业单个 cgi 接口不超过 1 万次/分钟、15 万次/小时；每 IP 不超过 2 万次/分钟、60 万次/小时。发送消息另有独立频控，见 MSG-01。

「一期对接点」中的 CRM 联系人、员工 AI 助手、管家，分别对应一期的客户主数据模块、员工侧智能助理模块与服务派单模块。

## 1. 令牌与鉴权

| 能力名 | 接口路径 | 所需权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 对接点 |
| --- | --- | --- | --- | --- | --- | --- |
| AUTH-01 获取 access_token | `POST /cgi-bin/gettoken?corpid=<corpid>&corpsecret=<corpsecret>`（认证前置：先取 access_token，其余接口依赖它） | 权限类别：自建；自建应用 secret；token 获取；自建应用；每个应用使用独立 secret；仅允许后端调用，禁止下发到前端或客户端 | 官方要求缓存复用，不可频繁调用；有效期 expires_in 为 7200 秒，缓存至少保留 512 字节，提前失效需重新获取；整体受 90312 基础频控约束 | 应用管理→自建应用→获取 corpid 与 secret（仅展示一次）→配置企业可信IP（仅允许后端出口 IP）→启用应用 | 无个人信息 | 作为统一令牌网关，供 CRM 联系人同步、员工 AI 助手推送、管家回调服务共用 |

## 2. 通讯录读取

| 能力名 | 接口路径 | 所需权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 对接点 |
| --- | --- | --- | --- | --- | --- | --- |
| CT-01 获取部门列表 | GET /cgi-bin/department/list | 权限类别：通讯录；通讯录 secret；部门读取；自建应用；只需通讯录读取权限，且仅能读取应用可见范围内的部门；自建应用不能编辑通讯录；2022-08-15 后通讯录同步的新 IP 不可调用该接口 | 受 90312 基础频控约束；官方提示该接口性能较低，组织规模大时建议改用子部门 ID 列表接口加单个部门详情接口 | 通讯录→把目标部门加入应用可见范围；若走通讯录同步需在管理工具开启 API 同步→配置企业可信IP | 部门 id、name、name_en、department_leader（负责人 userid）、parentid、order；不含成员敏感字段 | CRM 联系人组织架构树映射为部门；管家按部门分派工单 |
| CT-02 获取部门成员详情 | GET /cgi-bin/user/list?department_id=ID | 权限类别：通讯录；通讯录同步 secret；成员详情读取；自建应用；须具备该部门查看权限；2022-06-20 起，除通讯录同步外，基础应用及新创建的自建应用、代开发应用不再返回头像、性别、手机、邮箱、企业邮箱、二维码、地址 | 受 90312 基础频控约束；按部门递归拉取时需自建批量与缓存策略，避免全量高频刷新 | 应用可见范围包含目标部门；成员完成 OAuth2 网页授权后另调获取访问用户敏感信息接口→配置企业可信IP | userid、name、department、position、mobile、gender、email、biz_mail、avatar、telephone、address、direct_leader、extattr、external_profile；敏感项默认不返回 | CRM 联系人负责人映射（userid 到员工）；员工 AI 助手通讯录上下文；管家人员选择器 |
| CT-03 读取成员 | GET /cgi-bin/user/get?userid=ID | 权限类别：通讯录；通讯录 secret；成员详情读取；自建应用；须具备该成员查看权限；敏感字段限制同 CT-02，需成员授权后才可获取 | 受 90312 基础频控约束 | 应用可见范围包含该成员；成员 OAuth2 网页授权→配置可信域名→配置企业可信IP | userid、name、department、position、mobile、gender、email、biz_mail、avatar、thumb_avatar、telephone、address、qr_code、extattr、external_profile | 管家查看对接人名片；员工 AI 助手生成话术建议；CRM 联系人画像 |

## 3. 客户联系（不含客户群）

| 能力名 | 接口路径 | 所需权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 对接点 |
| --- | --- | --- | --- | --- | --- | --- |
| EC-01 获取客户列表 | GET /cgi-bin/externalcontact/list?userid=ID | 权限类别：自建+客户联系；客户联系 secret；外部联系人列表读取；自建应用须加入「客户联系-可调用接口的应用」；代开发与第三方应用需「客户基础信息」权限；仅返回可见范围内已配置客户联系功能的成员；2023-12-01 起不再支持系统应用 secret（存量除外） | 受 90312 基础频控约束 | 客户与上下游-客户联系→配置使用范围→加入可调用接口的应用→获取客户联系 secret→配置企业可信IP→成员开启客户联系功能 | external_userid（外部联系人标识）；不返回姓名、手机号等资料 | CRM 联系人外部身份主键；管家按跟进人聚合客户 |
| EC-02 获取客户详情 | GET /cgi-bin/externalcontact/get?external_userid=ID&cursor=CURSOR | 权限类别：自建+客户联系；客户联系 secret；外部联系人详情读取；自建应用口径同 EC-01；仅可见范围内成员；单个客户跟进人超过 500 人时需使用 cursor 分页；属客户联系接口族 | 受 90312 基础频控约束；分页拉取需控速并缓存 | 同 EC-01；客户联系 secret→配置企业可信IP | external_userid、name（客户名）、mobile（客户手机号）、avatar、type、gender、unionid、corp_name、corp_full_name、position、follow_user（含 userid、remark、description、tags、remark_mobiles、add_way、oper_userid）、external_profile | CRM 联系人卡片与企业标签；员工 AI 助手客户摘要；管家服务档案；商机流转跟进 |
| EC-03 获取企业标签列表 | POST /cgi-bin/externalcontact/get_corp_tag_list | 权限类别：自建+客户联系；客户联系 secret；企业标签读取；自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签；属客户联系接口族 | 受 90312 基础频控约束；建议按增量拉取并缓存标签库 | 客户联系→维护企业标签库→加入可调用接口的应用→配置企业可信IP | tag_group 的 group_id、name、create_time、order；tag 的 id、name、order、deleted；标签本身不含个人信息 | CRM 联系人会员等级与行业标签映射；管家服务分层；知识库与 SOP 工作台标签口径 |
| EC-04 添加企业标签 | POST /cgi-bin/externalcontact/add_corp_tag | 权限类别：自建+客户联系；客户联系 secret；企业标签新增；自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签；新增标签计入每企业 1 万个上限；属客户联系接口族 | 受 90312 基础频控约束 | 客户联系→维护企业标签库→加入可调用接口的应用→配置企业可信IP | 新建 tag_group 与 tag 的 id、name、order；标签本身不含个人信息 | CRM 联系人标签映射写入；管家服务分层落库 |
| EC-05 编辑企业标签 | POST /cgi-bin/externalcontact/edit_corp_tag | 权限类别：自建+客户联系；客户联系 secret；企业标签编辑；自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签；属客户联系接口族 | 受 90312 基础频控约束 | 客户联系→维护企业标签库→加入可调用接口的应用→配置企业可信IP | 被修改的 tag id、name、order 与所属 group_id | CRM 联系人标签改名与排序同步 |
| EC-06 删除企业标签 | POST /cgi-bin/externalcontact/del_corp_tag | 权限类别：自建+客户联系；客户联系 secret；企业标签删除；自建应用须为可调用接口的应用；代开发应用需「管理企业客户标签」权限；应用只能修改或删除本企业内本应用创建的标签；属客户联系接口族 | 受 90312 基础频控约束 | 客户联系→维护企业标签库→加入可调用接口的应用→配置企业可信IP | 被删除的 tag id、所属 group_id；客户身上的关联标签随之解除 | CRM 联系人标签下线与历史数据清理 |
| EC-07 给客户打标签 | POST /cgi-bin/externalcontact/mark_tag | 权限类别：自建+客户联系；客户联系 secret；标签编辑；自建应用配置到客户联系可调用应用；标签库→可调用应用→企业可信IP | 90312 | 客户联系→可调用应用→企业可信IP | external_userid、tags（客户标签列表）、tag_id、add_tag、del_tag | CRM 联系人、管家 |

## 4. 消息与回调（应用消息、工具栏、回调事件）

| 能力名 | 接口路径 | 所需权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 对接点 |
| --- | --- | --- | --- | --- | --- | --- |
| MSG-01 发送应用消息 | POST /cgi-bin/message/send | 权限类别：自建；自建应用 secret；应用消息发送；自建应用；需 agentid 与 secret；接收人须在应用可见范围内并具备接口许可 | 每应用每天不超过账号上限乘以 200 人次；同一成员不超过 30 次/分钟、1000 次/小时，超出部分直接丢弃；该频控独立于 90312；官方建议避开整点与半点集中发送 | 配置应用可见范围与 agentid→配置企业可信IP→卡片交互需配置回调地址 | 请求侧 touser、toparty、totag 为 userid、部门 id、标签 id；响应含 msgid、invaliduser、unlicenseduser | 员工 AI 助手推送待办与提醒；管家工单通知；CRM 联系人商机提醒 |
| MSG-02 模板卡片消息 | POST /cgi-bin/message/send（msgtype=template_card） | 权限类别：自建；自建应用 secret；模板卡片发送；自建应用；按钮交互需配置回调并使用 response_code | 同 MSG-01 | 应用可见范围与回调配置→配置企业可信IP→卡片跳转配置可信域名或小程序 appid | 接收人 userid；卡片正文属业务数据，不得写入敏感个人信息 | 员工 AI 助手任务卡片（确认、改期）；管家服务评价卡片 |
| MSG-03 更新模板卡片消息 | POST /cgi-bin/message/update_template_card | 权限类别：自建；自建应用 secret；模板卡片更新；自建应用；response_code 有效期 72 小时且仅可使用一次 | 受 90312 基础频控约束，并占用 MSG-01 的消息频控额度 | 同 MSG-02；配置卡片按钮回调地址→配置企业可信IP | 接收人 userid、response_code、卡片正文（可含姓名） | 管家工单状态回写卡片；员工 AI 助手多轮确认 |
| TB-01 聊天工具栏入口识别 | 企业微信侧无 cgi：JS-SDK 方法 ww.getContext（API 标识：ww.getContext；客户端调用，无服务端 cgi）；本系统服务端对接点 GET /api/crm/contacts/{external_userid} | 权限类别：自建+客户联系；客户联系 secret；工具栏上下文读取；自建应用配置到聊天工具栏（属客户联系能力，需「企业客户权限-客户基础信息」并在管理后台配置了客户联系功能）；应用可见范围；页面需完成 JS-SDK 签名 | jsapi_ticket 每企业每小时不超过 400 次、单应用每小时不超过 100 次 | 应用管理→自建应用→聊天工具栏配置页面地址→配置可信域名、JS 安全域名与企业可信IP→开启客户联系功能 | entry 值（single_chat_tools、group_chat_tools 等）；不含个人信息 | 企业微信只提供 JS-SDK 会话上下文（ww.getContext）；侧边栏 DOM 与数据由本应用渲染，无服务端渲染接口；管家入口鉴权与 CRM 联系人页面容器由本应用承担 |
| TB-02 获取当前外部联系人 | 企业微信侧无 cgi：JS-SDK 方法 ww.getCurExternalContact（API 标识：ww.getCurExternalContact；仅返回 external_userid）；本系统服务端对接点同上，按会话 org/site 过滤 | 权限类别：自建+客户联系；客户联系 secret；外部联系人读取；自建应用须以应用身份注册（属客户联系能力，需「企业客户权限-客户基础信息」）；入口仅限联系人详情页与外部单聊工具栏；营销获客类应用仅能获取其带来的客户 | 客户端本地调用，无服务端频控；依赖 jsapi_ticket 签名，签名额度同 TB-01 | 配置聊天工具栏与可信域名→配置企业可信IP→应用需具备客户联系权限→开启客户联系功能 | 唯一标识 external_userid；当前成员 userid；姓名/手机需另调 EC-02 | 企业微信只返回 external_userid；侧边栏 CRM 联系人摘要由本应用经 /api/crm/contacts/{external_userid} 读取渲染；appchat/* 为群聊会话接口，与侧边栏无关 |
| CB-01 回调配置与加解密 | 企业微信侧 POST 推送至本系统回调 URL /wecom/callback（校验 msg_signature、timestamp、nonce）；本系统侧无主动拉取 cgi | 权限类别：自建；自建应用 secret；回调签名校验；自建应用；通讯录回调需通讯录同步或代开发应用能力；客户联系回调需加入可调用接口的应用 | 企业微信推送侧控速；企业须在 1 秒内完成 GET 验证响应；事件按官方策略重试 | 应用详情→接收消息→设置服务器 URL、Token、EncodingAESKey→配置企业可信IP→开启客户联系回调 | 事件体含 userid、ExternalUserID、部门 id、变更类型等，传输过程加密 | CRM 联系人变更订阅；管家工单触发；员工 AI 助手事件总线 |
| CB-02 成员变更事件 | 事件 change_contact：企业微信 POST 至 /wecom/callback（event=change_contact，含 create_user、update_user、delete_user） | 权限类别：通讯录；通讯录同步 secret；成员变更事件读取；通讯录同步助手、代开发自建应用或上游共享应用；自建应用接收需在应用内配置接收消息 | 随成员变更推送；2022-08-15 后通讯录助手新配置的 URL 仅回调 UserID 与 Department | 通讯录同步→接收事件服务器→配置回调 URL、Token、EncodingAESKey→配置企业可信IP | 变更前/后 userid、姓名、部门、手机、事件类型、时间戳（事件体含 Mobile/Email/Position） | CRM 联系人员工主数据增量同步；管家人员异动处理 |
| CB-03 外部联系人变更事件 | 事件 change_external_contact：企业微信 POST 至 /wecom/callback（add、edit、del 等 change_type） | 权限类别：自建+客户联系；客户联系 secret；外部联系人事件读取；自建应用须加入客户联系可调用接口的应用，并开启外部联系人变更回调；代开发需客户基础信息权限 | 随事件推送；事件不含聊天内容 | 客户联系→接收事件服务器→配置回调 URL、Token、EncodingAESKey→配置企业可信IP→开启外部联系人变更回调 | 唯一标识 ExternalUserID；UserID（服务人员）、State、WelcomeCode、变更类型、时间戳；姓名/备注需另调 EC-02 | CRM 联系人自动建档与解绑；管家欢迎语与服务任务 |

### 5.1 客户群（客户联系子能力）

| 能力名 | 接口路径 | 所需权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 对接点 |
| --- | --- | --- | --- | --- | --- | --- |
| GRP-01 获取客户群列表 | POST /cgi-bin/externalcontact/groupchat/list | 权限类别：自建+客户联系；客户联系 secret；客户群读取；自建应用须为可调用接口的应用；第三方与代开发需「客户基础信息」；群主须在应用可见范围内 | 受 90312 基础频控约束；limit 取值 1 至 1000；未指定 owner_filter 且可见范围超过 1000 人群主时返回错误码 81017；旧版 offset 加分页上限 5 万将废弃 | 客户联系→加入可调用接口的应用→群范围可见范围→配置企业可信IP | chat_id、status（群跟进状态）；不返回成员资料 | CRM 联系人客户群对象；管家群运营台账；资源对接群清单 |
| GRP-02 获取客户群详情 | POST /cgi-bin/externalcontact/groupchat/get | 权限类别：自建+客户联系；客户联系 secret；客户群读取；自建应用口径同 GRP-01；群主须在应用可见范围内 | 受 90312 基础频控约束；群变更后部分字段异步更新，需重试拉取 | 同 GRP-01（客户联系→加入可调用接口的应用→配置企业可信IP→群范围）；need_name 为 1 时才返回成员昵称 | chat_id、name、owner、notice、member_list（userid、type、unionid、join_time、join_scene、group_nickname、name）、admin_list、member_version | 管家群画像；员工 AI 助手群摘要（仅元数据）；资源对接群成员清单 |

## 6. 会话内容存档（专项）

本节为二期纳入与否的决策项，接口与合规要求一并列出，一期不做真实调用。本节只占 1 行；其 6 个细项（开通与告知、拉取会话数据、拉取媒体文件、获取开启成员列表、获取会话同意情况、客户同意存档事件）写在 docs/session-archive.md 第 8 节，不重复计入主表行数。

AR 不是普通 HTTP 能力：官方只提供会话内容存档 SDK，`GetChatData(seq, limit, proxy, passwd, timeout)` 拉密文、`DecryptData` 解密，前提是部署代理、设置存档密码并上传 RSA 公钥；本系统仅以 `POST /api/archive/messages` 落库。合规上须员工个人知情同意（逐员工告知、可撤回；撤回后停止该员工存档，管理员不可替代），仅保留近 5 天，并独立购买存档版本。因此主表只保留 AR 一行承载 6 栏，机制说明单独成本节。

| 能力名 | 接口路径 | 所需权限 | 调用频率限制 | 管理后台配置 | 个人信息字段 | 对接点 |
| --- | --- | --- | --- | --- | --- | --- |
| AR 会话内容存档（SDK） | 企业微信侧：官方会话存档 SDK `GetChatData(seq, limit, proxy, passwd, timeout)`（C++ 为 `GetChatData(sdk, seq, limit, proxy, passwd, timeout, out)`，无公开 HTTP cgi）拉取密文，`DecryptData` 解密；本系统：POST /api/archive/messages 落库 | 权限类别：存档；存档 secret；会话内容读取；需单独购买会话内容存档版本（办公版、服务版、企业版）并使用会话存档 secret；仅开启范围内成员可被拉取；需 RSA 私钥解密 | 单次不超过 1000 条；仅可拉取最近 5 天数据；同意状态查询单次不超过 100 条；错误码 10009 为 IP 非法、10010 为数据过期 | 管理工具-会话内容存档→开通→设置开启范围（成员、部门、标签）→配置企业可信IP→上传 RSA2048 公钥；员工客户端不低于 2.8.9；官方 SDK 部署在客户自有服务器 | 员工个人知情同意（逐员工告知、可撤回；撤回停采）；员工：userid、姓名、部门；外部：external_userid、客户名、备注；内容：文本、语音转文本、文件、图片，含敏感词命中 | 二期决策项，一期不对接；若纳入仅供管家服务质检离线使用，需单独授权与加密存储 |

## 7. 官方文档链接与查阅日期（AC2 独立表）

本表与主表分离：主表只列 6 个数据列（个人信息字段与对接点各占一列），官方文档链接与抓取日期集中在此，按编号与主表一一对应，每行都必须同时有 https 链接与日期。

| 编号 | 官方文档链接 | 抓取日期 |
| --- | --- | --- |
| AUTH-01 | https://developer.work.weixin.qq.com/document/path/91039 | 2026-12-11 |
| CT-01 | https://developer.work.weixin.qq.com/document/path/90208 | 2026-12-11 |
| CT-02 | https://developer.work.weixin.qq.com/document/path/90201 | 2026-12-11 |
| CT-03 | https://developer.work.weixin.qq.com/document/path/90196 | 2026-12-11 |
| EC-01 | https://developer.work.weixin.qq.com/document/path/92113 | 2026-12-11 |
| EC-02 | https://developer.work.weixin.qq.com/document/path/92114 | 2026-12-11 |
| EC-03 | https://developer.work.weixin.qq.com/document/path/92117 | 2026-12-11 |
| EC-04 | https://developer.work.weixin.qq.com/document/path/92117#添加企业标签 | 2026-12-11 |
| EC-05 | https://developer.work.weixin.qq.com/document/path/92117#编辑企业标签 | 2026-12-11 |
| EC-06 | https://developer.work.weixin.qq.com/document/path/92117#删除企业标签 | 2026-12-11 |
| EC-07 | https://developer.work.weixin.qq.com/document/path/92118 | 2026-12-11 |
| MSG-01 | https://developer.work.weixin.qq.com/document/path/90236 | 2026-12-11 |
| MSG-02 | https://developer.work.weixin.qq.com/document/path/101032 | 2026-12-11 |
| MSG-03 | https://developer.work.weixin.qq.com/document/path/94888 | 2026-12-11 |
| TB-01 | https://developer.work.weixin.qq.com/document/path/91789 | 2026-12-11 |
| TB-02 | https://developer.work.weixin.qq.com/document/path/100746 | 2026-12-11 |
| CB-01 | https://developer.work.weixin.qq.com/document/path/90930 | 2026-12-11 |
| CB-02 | https://developer.work.weixin.qq.com/document/path/90970 | 2026-12-11 |
| CB-03 | https://developer.work.weixin.qq.com/document/path/92130 | 2026-12-11 |
| GRP-01 | https://developer.work.weixin.qq.com/document/path/92120 | 2026-12-11 |
| GRP-02 | https://developer.work.weixin.qq.com/document/path/92122 | 2026-12-11 |
| AR | https://developer.work.weixin.qq.com/document/path/91774 | 2026-12-11 |

## 8. 统计

- 能力项合计：22 行（AUTH 1 行；CT 3 行；EC 7 行；MSG 3 + TB 2 + CB 3 = 8 行；GRP 2 行；AR 1 行）
- 主表每项为能力名 + 6 个数据列（合计 7 列），覆盖 AUTH/CT/EC/MSG+CB/GRP/AR 六类；官方文档链接与抓取日期见第 7 节独立表，22 行全覆盖
- 链接可达性与行数统计见 docs/checks 目录
