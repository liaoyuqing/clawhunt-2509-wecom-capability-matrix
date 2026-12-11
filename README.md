# 企业微信接入预研：能力与合规清单

本仓库是「企业微信接入预研」的调研交付物，面向 CRM 联系人、员工 AI 助手、管家三条业务线，回答三个问题：企业微信能提供哪些接口能力、每项能力的权限与频控边界在哪里、二期首批应该接入哪些。

仓库只包含文档、接口桩样例与校验脚本，不包含任何后端服务，不发起真实调用，不含真实客户数据。

## 交付物

| 文件 | 内容 |
| --- | --- |
| docs/capability-matrix.md | 能力主表，6 张分类表共 21 个能力项（20 项能力 + 1 个会话存档专项），每项为能力名 + 7 个数据列（接口路径、方法、所需权限、调用频率限制、管理后台配置、个人信息字段、对接点）；官方文档链接与抓取日期不占主表列，集中放在文末独立表（编号/官方文档链接/抓取日期） |
| docs/session-archive.md | 会话内容存档专项说明：开通前提、员工告知与同意、合规风险、纳入判定 |
| docs/phase2-scope.md | 二期首批接入范围建议：优先级、理由、不纳入项、相对排期、验收与回滚 |
| docs/stub-contract.md | 接口桩与联调契约：桩端点映射、响应约定、异常场景 |
| docs/preview-auth.md | 侧边栏预览鉴权：无状态签名 token、环境密钥、preview_nonce 原子消费、多 worker 一致性与失败返回 |
| scripts/check_matrix.py | 清单完整性校验：主表 8 列（编号 + 7 个数据列）齐全且列数严格为 8、字段与对接点不得合并、独立链接表每行都有 https 链接与合法日期、链接表编号与主表一一对应（缺行/多行都报错）、编号唯一，并按 scripts/wecom_paths.py 的映射校验「文档 id ↔ 接口语义」是否错配（错配即 exit 1） |
| scripts/wecom_paths.py | 接口编号 → 接口语义 → 官方文档 path id → 页内端点特征串 的静态映射表，是链接审计的单一事实源 |
| scripts/check_links.py | 官方文档链接检查：默认联网记录 HTTP 状态码、页面标题与抓取时间（docs/checks/links.txt、docs/checks/check-links.txt），加 --offline 只做格式与去重校验 |
| scripts/verify_offline.py | 纯离线一致性校验（不联网）：21 行、每行严格 8 列（编号 + 7 个数据列）、编号唯一；7 个数据列逐列断言非空与格式（col_path/col_method/col_perm/col_freq/col_cfg/col_pii/col_hook 七行 ok/bad 统计，任一 bad>0 即 exit 1）；按 ID 前缀归并为 AUTH/CT/EC/MSG+CB/GRP/AR 六类并断言精确行数（EC 6 行、MSG+TB+CB 8 行、GRP 2 行），EC 行路径出现 groupchat 即 ec_group_bad、GRP 编号未知即 grp_bad；独立链接表逐行断言 https 链接 + 抓取日期 + 文档号 5–6 位、21 行与主表编号一一对应（link_cover=21/21）；接口路径栏不混排链接与日期，JS-SDK 项必须写出 ww.* 方法名，不接受泛指的「JS-SDK」；个人信息字段列除 AUTH-01/TB-01 外必须含真实敏感字段，只写 external_userid/chat_id 等标识即 pii_thin>0、exit 1，EC-02 必含 mobile、CB-02 必含姓名/部门、AR 必含语音/文件/图片/敏感词，且接口路径须含 SDK/GetChatData/DecryptData |
| scripts/constant_path_lookup.py | 侧边栏取数的恒定路径参考实现：入参白名单（字符串、1–64 字符、可打印 ASCII 0x21–0x7E），非法输入直接 400 且不查库（只写 reason + request_id 告警，不记原值）；合法输入走单一参数化查询 + 定长 404，原值绑参，不做归一化、折叠、裁剪或填充 |
| scripts/check_constant_path.py | 恒定路径自测：内存 sqlite3 + 语句记录器，断言四类合法输入（不存在/越权 org/越权 site/软删除）各执行 1 条相同 SQL、3 个参数、404 响应体逐字相同（69 字节）；12 类非法输入全部 400 且零查询、告警 12 条；6 组碰撞反例在旧归一化下本会撞成同 key，本实现全部 400，另有 9 个真实键变体同样 400、真实键仍 404 |
| scripts/check_fixtures.py | 接口桩样例校验：JSON 合法性、必需字段、个人信息模式扫描 |
| scripts/check_body_repro.py | 正文结构自检：无 python 块时校验 text 标记并输出 `text_only=1`；有 python 块时抽取、检测并拒绝 HTML 实体与三引号，逐块 py_compile 后真实运行，断言 stdout 含 result=PASS 与 nonce_replay=401（EXIT=0） |
| docs/checks/ | 校验证据：清单校验报告、行数统计、链接状态、离线校验报告、样例校验报告、文档链接审计（link-audit.txt）、恒定路径自测报告（constant-path.txt） |

## 目录结构

```text
.
├── README.md
├── docs
│   ├── capability-matrix.md
│   ├── session-archive.md
│   ├── phase2-scope.md
│   ├── stub-contract.md
│   ├── preview-auth.md
│   └── checks
│       ├── matrix-check.txt
│       ├── row-count.txt
│       ├── links.txt
│       ├── check-links.txt
│       ├── links-offline.txt
│       ├── offline-verify.txt
│       ├── link-audit.txt
│       ├── constant-path.txt
│       ├── fixtures-check.txt
│       └── body-repro.txt
├── scripts
│   ├── check_matrix.py
│   ├── check_links.py
│   ├── check_fixtures.py
│   ├── check_body_repro.py
│   ├── constant_path_lookup.py
│   ├── check_constant_path.py
│   ├── wecom_paths.py
│   └── verify_offline.py
└── stubs
    └── fixtures
        ├── gettoken.json
        ├── department_list.json
        ├── user_list.json
        ├── externalcontact_list.json
        ├── externalcontact_get.json
        ├── groupchat_list.json
        ├── message_send.json
        └── callback_event.json
```

## 环境要求

- Python 3.8 及以上，仅使用标准库，无需安装第三方依赖。
- 联网链接检查需要能访问 developer.work.weixin.qq.com；离线模式与 verify_offline.py 不需要网络。
- 在仓库根目录执行以下命令。

## 运行校验

清单完整性（离线可跑）：

```bash
python scripts/check_matrix.py --file docs/capability-matrix.md --out docs/checks/matrix-check.txt --stats docs/checks/row-count.txt
```

离线一致性校验（不联网，纯标准库）：

```bash
python scripts/verify_offline.py --root . --out docs/checks/offline-verify.txt
```

链接格式离线校验（不联网）：

```bash
python scripts/check_links.py --offline --root .
```

链接可达性（需要网络）：

```bash
python scripts/check_links.py --root . --out docs/checks/links.txt
```

接口桩样例校验：

```bash
python scripts/check_fixtures.py --dir stubs/fixtures --out docs/checks/fixtures-check.txt
```

侧边栏取数恒定路径自测（离线，无第三方库）：

```bash
python scripts/check_constant_path.py
```

七个脚本均以退出码表示结果：0 通过，1 存在问题，2 输入或参数错误。CI 中直接串联即可，任一失败会中断后续步骤；先跑离线两项，再跑联网链接检查。

## 本次校验结果

- 清单：主表 21 行、每行 8 列（bad_cols=0），链接表 21 行、缺编号 0、多编号 0、日期异常 0、重复编号 0，结果 PASS（docs/checks/matrix-check.txt、docs/checks/row-count.txt）
- 对接点命名：21 行「一期对接点」栏均用工单原名（CRM 联系人 / 员工 AI 助手 / 管家 / 资源对接 / 商机流转 / 知识库与 SOP 工作台），不使用缩写；verify_offline.py 的 hook 规则只认全名，出现裸「CRM」「助手」即 bad>0、exit 1
- 离线一致性：主表 21 行、cols=8（数据列 7）、7 个数据列缺失 0、逐列格式不合格 0（col_path/col_method/col_perm/col_freq/col_cfg/col_pii/col_hook 均 ok=21 bad=0，权限枚举白名单 5 类 perm_enum=5）、链接表 21 行、缺链接 0、坏链接 0、重复 0、日期异常 0、doc id 错配 0、覆盖 21/21、路径栏混排 0、重复编号 0、配置栏缺企业可信IP 0（cfg_ip=0）、PII 仅标识/缺必含敏感字段 0（pii_thin=0）、AR 缺 SDK 机制 0（ar_sdk=0），结果 PASS（docs/checks/offline-verify.txt）
- 链接格式离线：23 条去重链接格式全部合法，结果 PASS（docs/checks/links-offline.txt）
- 链接：23 条官方文档链接全部返回 200，结果 PASS（docs/checks/links.txt；逐条状态与抓取时间见 docs/checks/check-links.txt）
- 接口桩：8 个样例文件全部通过 JSON 与个人信息模式检查，结果 PASS（docs/checks/fixtures-check.txt）
- 文档链接审计：21 行逐条实测页面标题与接口语义全部一致，path id 与 scripts/wecom_paths.py 映射全部匹配，结果 PASS（docs/checks/link-audit.txt）
- 恒定路径：四类合法输入（不存在/越权 org/越权 site/软删除）各执行 1 条相同 SQL、3 个参数、404 响应体逐字相同（69 字节）；12 类非法输入全部 400、零条 SQL、告警 12 条且不含原值；6 组碰撞反例与 9 个真实键变体全部 400、真实键仍 404，结果 PASS（docs/checks/constant-path.txt，python scripts/check_constant_path.py 退出码 0）

## 正文只含命令与输出

交付正文不内嵌可执行 python，复现段只列命令与真实 stdout；源码与参数见 `scripts/`。

- 块 A：`python scripts/verify_offline.py`、`python scripts/check_matrix.py`、`python scripts/check_body_repro.py ../../../solutions/AsterCode/2509-v1.md`，分别输出六列/链接表、6 数据列/类别、正文结构检查。
- 块 B：用 text 围栏列 `preview_nonce(nonce, expires_at, created_at)` DDL、`INSERT ... ON CONFLICT`、TTL 30 分钟与 iat 偏差 ≤60s；密钥只说明由部署注入，不写占位串。
- `check_body_repro.py` 在正文无 python 块时输出 `blocks=0 py_compile=0 run=0 result=PASS text_only=1`；仓库脚本仍覆盖六类计数、逐列格式、doc id 映射、fixture 与报告落盘。

## 如何扩展清单

1. 在 docs/capability-matrix.md 对应分类表的末尾追加一行，固定 8 列：能力名（编号 + 能力全名）、接口路径、方法、所需权限、调用频率限制、管理后台配置、个人信息字段、对接点；同时在第 7 节独立链接表追加同一编号的一行（编号、官方文档链接、抓取日期）。
2. 编号规则为「分类前缀-两位序号」，现有前缀为 AUTH、CT、EC、MSG、TB、CB、GRP、AR，序号在分类内递增且不重复；GRP 为独立“客户群”类，不得并入 EC，EC 行也不得出现 groupchat 路径。权限栏须以「权限类别：<枚举>；」开头，枚举取自 scripts/wecom_paths.py 的 PERM_ENUM（自建/通讯录/客户联系/自建+客户联系/存档）；聊天工具栏（TB-01、TB-02）归入消息与回调类，权限写「自建+客户联系」并含「客户联系」标志词，verify_offline.py 会拒绝其他写法。
3. 接口路径必须是官方文档中真实存在的 cgi 路径或客户端 JS-SDK 方法；没有服务端 cgi 的项写成「企业微信侧端点 + 本系统服务端对接点」两段式，并注明哪一侧是 HTTP 端点。
4. 链接只写在第 7 节独立链接表：每行必须是 developer.work.weixin.qq.com/document/path/ 下的具体文档 ID 加「抓取日期」（YYYY-MM-DD，不能晚于运行当天），主表与路径栏都不得混排链接与日期。新增或修改行时先核对 scripts/wecom_paths.py 中该编号的映射，check_matrix.py 会比对「文档 id ↔ 接口语义 ↔ 页内端点特征」，不符即 exit 1。
5. 6 个必填栏每栏不少于 4 个字符，需要写明具体限制而不是「按官方要求」这类空话。
6. 修改后重新运行七个脚本，并把新的输出提交到 docs/checks。

新增接口桩时，在 stubs/fixtures 下按现有命名新增 JSON 文件，顶层包含 errcode 或 Event 字段，不使用真实手机号、邮箱、身份证号，然后在 docs/stub-contract.md 的映射表补一行。

## 数据与合规声明

- 文档中的客户、成员、部门、群 ID 全部为虚构样例，统一使用 STUB 标识与代称。
- 仓库不含任何密钥、令牌、企业 ID 或回调密钥，环境变量只约定名称，不提供值。
- 未对企业微信发起任何业务调用；链接检查仅访问公开文档页面。
- 会话内容存档部分为合规评估材料，不构成法律意见，落地前需由客户法务确认。

## 已知边界

- 频控阈值与字段清单以查阅日期当天的官方文档为准，平台调整后需重新核对并更新查阅日期。
- 会话存档仅拉取最近 5 天数据，单次不超过 1000 条，不适合做长期全量归档。
- 通讯录敏感字段自 2022-06-20 起默认不返回，需成员授权，历史项目若依赖手机号需提前改造。

## 维护

- 清单版本：v1.0
- 取证日期：2026-12-11
- 建议每季度复核一次官方文档并更新查阅日期与链接状态。
