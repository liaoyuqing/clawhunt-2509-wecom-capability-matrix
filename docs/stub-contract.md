# 接口桩与联调契约

本仓库不发起任何真实调用。为说明一期联调所需的请求与响应形态，这里定义一组接口桩（stub）与虚构样例数据（fixtures），供开发自测与契约核对使用。

## 1. 使用方式

- 桩服务由一期后端在测试环境提供，路径为本仓库约定的本地路径，不指向企业微信域名。
- 所有 fixture 均为虚构数据，ID 以 STUB 标识，姓名使用「成员甲」「客户乙」等代称。
- 环境变量只约定名称，不提供任何真实值：WECOM_CORP_ID、WECOM_AGENT_SECRET、WECOM_CONTACT_SECRET、WECOM_CUSTOMER_SECRET、WECOM_CALLBACK_TOKEN、WECOM_CALLBACK_AES_KEY。
- 生产环境由配置中心注入，禁止写入仓库、日志或前端产物。

## 2. 桩端点映射

| 桩路径 | 对应真实能力 | 样例响应 |
| --- | --- | --- |
| POST /stub/gettoken | AUTH-01 | stubs/fixtures/gettoken.json |
| GET /stub/department/list | CT-01 | stubs/fixtures/department_list.json |
| GET /stub/user/list | CT-02 | stubs/fixtures/user_list.json |
| GET /stub/externalcontact/list | EC-01 | stubs/fixtures/externalcontact_list.json |
| GET /stub/externalcontact/get | EC-02 | stubs/fixtures/externalcontact_get.json |
| POST /stub/groupchat/list | EC-07 | stubs/fixtures/groupchat_list.json |
| POST /stub/message/send | MSG-01 | stubs/fixtures/message_send.json |
| POST /stub/callback | CB-03 | stubs/fixtures/callback_event.json |

## 3. 响应约定

- 统一返回 JSON，顶层包含 errcode 与 errmsg；errcode 为 0 表示成功。
- 令牌类响应包含 access_token 与 expires_in，expires_in 固定为 7200 秒。
- 列表类响应包含分页游标字段，无更多数据时为空字符串。
- 事件类响应用 JSON 表示解密后的字段，真实环境为 XML 密文，由回调服务解密后转换。

## 4. 异常场景桩

契约核对需覆盖以下异常，桩服务通过请求头 X-Stub-Scenario 切换，不修改 fixture 文件：

| 场景值 | 行为 | 期望处理 |
| --- | --- | --- |
| rate_limited | 返回 errcode 45009 | 进入退避队列，按指数退避重试 |
| token_expired | 返回 errcode 42001 | 刷新令牌后重放一次，仍失败则告警 |
| no_permission | 返回 errcode 60011 | 记录可见范围问题，不重试 |
| duplicate_event | 重复投递同一事件 | 按事件键幂等，重复事件不产生重复数据 |

## 5. 契约核对

- 运行 python scripts/check_fixtures.py 可校验全部 fixture 是否为合法 JSON、是否包含必需字段、是否出现手机号、邮箱、身份证号等个人信息模式。
- 运行结果写入 docs/checks/fixtures-check.txt。
- 新增 fixture 时保持命名与上表一致，并在本文件补一行映射。

## 6. 侧边栏取数与 404 约定

- 侧边栏摘要接口 `GET /api/crm/contacts/{external_userid}` 不接受请求参数指定 org，调用方身份取自本系统会话。
- 不存在 / 越权（org、site 不匹配）/ 已软删除一律返回同一个 404，响应体为定长 JSON：`{"error":"not_found","request_id":"<32 位固定长度>"}`。
- 实现为恒定路径查询（参考实现 scripts/constant_path_lookup.py:22-53）：先归一化 external_userid（空值、非字符串、超长、含不可打印字符一律替换为定长占位值），再以绑参方式执行同一条 SQL（`SELECT id FROM external_contact WHERE org_id = ? AND site_id = ? AND external_userid = ? AND deleted_at IS NULL LIMIT 1`），命中与否都不提前返回、都执行同一条语句并丢弃结果；不伪造 `SELECT 1 ... WHERE id = ''` 之类的补齐查询。
- 自测 scripts/check_constant_path.py:44-82 用内存 sqlite3 与语句记录器，断言不存在/空值/超长/越权/软删除五类输入各只执行 1 条相同 SQL（3 个参数）、响应体逐字相同且长度固定；`python scripts/check_constant_path.py` 退出码 0 表示通过。
