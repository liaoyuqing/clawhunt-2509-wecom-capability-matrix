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
| POST /stub/groupchat/list | GRP-01 | stubs/fixtures/groupchat_list.json |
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

## 6. 侧边栏取数与 400/404 约定

- 侧边栏摘要接口 `GET /api/crm/contacts/{external_userid}` 不接受请求参数指定 org，也不用 JWT 承载身份（JWT 的 issuer/claim 由调用方自填，跨租户易被复用）。会话身份改用企业微信下发的共享密钥派生签名 token：以该租户登记的企业微信应用 secret 为密钥，对 corp_id、agent_id、org_id、site_id、userid、scope、exp 组成的载荷做 HMAC-SHA256 签名，页面每次请求携带该 token。
- 校验点按固定顺序执行，任一失败立即返回、不进入资源查询：①签名——用租户 secret 重算 HMAC，并以 hmac.compare_digest 与 token 签名段定长比较，失败返回 401 与定长体 `{"error":"invalid_credential","request_id":"<32 位固定长度>"}`；②租户绑定——token 的 corp_id、agent_id 必须等于本系统该 org_id/site_id 登记的企业微信应用凭据，任一不符即判跨租户，返回 403 与定长体 `{"error":"invalid_scope","request_id":"<32 位固定长度>"}`；③作用域——scope 必须含 crm:contact:read，且 token 的 org_id/site_id 必须等于请求解析出的会话租户，越界同样 403；④有效期——exp 过期返回 401（响应体同签名失败）。401/403 定长、不回显 token、不区分资源是否存在，且不执行任何 SQL。
- 密钥轮换：secret 按租户独立配置并支持新旧双密钥并行验签一个 token 生命周期；secret 与 token 不得写入仓库、日志或前端产物。
- 入参先做白名单校验（scripts/constant_path_lookup.py 的 check_external_userid）：必须是字符串、长度 1–64、每个字符都落在可打印 ASCII 范围 0x21–0x7E。不满足即判为非法输入，直接返回 400 与定长响应体 `{"error":"invalid_argument","request_id":"<32 位固定长度>"}`，不查库；告警只记 reason 与 request_id，不记原值。全程不做归一化、折叠、裁剪、补空白或定长填充——不可打印字符不会被「洗掉」，全角字符不会被 NFKC 折成半角，首尾空白不会被抹平，因此不存在把不同 external_userid 映射到同一 key 的可能。
- 合法输入进入恒定路径查询：不存在 / 越权（org、site 不匹配）/ 已软删除一律返回同一个 404，响应体为定长 JSON `{"error":"not_found","request_id":"<32 位固定长度>"}`；以绑参方式执行同一条 SQL（`SELECT id FROM external_contact WHERE org_id = ? AND site_id = ? AND external_userid = ? AND deleted_at IS NULL LIMIT 1`），命中与否都不提前返回、都执行同一条语句并丢弃结果；external_userid 原值直接绑参，不裁剪不补齐；不伪造 `SELECT 1 ... WHERE id = ''` 之类的补齐查询。
- 自测 scripts/check_constant_path.py 用内存 sqlite3 与语句记录器断言三组：①四类合法输入（不存在 / 越权 org / 越权 site / 软删除）各执行 1 条相同 SQL、3 个参数、响应体逐字相同且 69 字节；②12 类非法输入（空串、超长、控制符、NUL、前导空白、尾随空白、制表符、零宽字符、全角字符、换行、非字符串、bytes）全部 400、零条 SQL、告警 12 条；③6 组碰撞反例（如 `wm-real\x00` 与 `wm-real\x01`、`" wm-real"` 与 `"wm-real "`、零宽字符与制表符）在旧归一化下会撞成同 key，本实现全部 400 且零查询，另有 9 个真实键的非法变体同样 400，真实键 `wm-real` 仍返回 404 且原值绑参。`python scripts/check_constant_path.py` 退出码 0 表示通过。
