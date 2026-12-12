# 企业微信接入预研：能力与合规清单

本仓库是「企业微信接入预研」的调研交付物，面向 CRM 联系人、员工 AI 助手、管家三条业务线，回答三个问题：企业微信能提供哪些接口能力、每项能力的权限与频控边界在哪里、二期首批应该接入哪些。

仓库只包含文档、接口桩样例与校验脚本，不包含任何后端服务，不发起真实调用，不含真实客户数据。

## 交付物

| 文件 | 内容 |
| --- | --- |
| docs/capability-matrix.md | 能力主表：一张九列表共 22 行（21 个能力项 + AR-01 会话存档专项行），每行 9 格＝编号+能力名 + 六栏（接口路径、所需权限、频率限制、后台配置、个人信息字段、对接点）+ 官方文档链接 + 复核日期（2026-12-11）；官方链接与日期不再另设独立表；TB-02 为自研接口桩，链接栏写占位说明、日期照填 |
| docs/session-archive.md | 会话内容存档专项说明：开通前提、员工告知与同意、合规风险、纳入判定 |
| docs/phase2-scope.md | 二期首批接入范围建议：优先级、理由、不纳入项、相对排期、验收与回滚 |
| docs/stub-contract.md | 接口桩与联调契约：桩端点映射、响应约定、异常场景 |
| docs/preview-auth.md | 侧边栏预览鉴权：无状态签名 token、环境密钥、preview_nonce 原子消费、多 worker 一致性与失败返回 |
| scripts/check_matrix.py | 清单完整性校验：主表 22 行、每行严格 9 格（编号 + 六栏 + 链接 + 日期）、编号唯一、六类齐备、GRP 计入 EC、AR-01 在表内；21 条官方链接 + 1 条自研接口桩占位、链接 doc id 与 scripts/wecom_paths.py 映射一致、复核日期格式合法且不晚于运行当天，任一不符 exit 1 |
| scripts/wecom_paths.py | 接口编号 → 接口语义 → 官方文档 path id → 页内端点特征串 的静态映射表，是链接审计的单一事实源 |
| scripts/check_links.py | 官方文档链接检查：默认联网记录 HTTP 状态码、页面标题与抓取时间（docs/checks/links.txt、docs/checks/check-links.txt），加 --offline 只做格式与去重校验 |
| scripts/verify_offline.py | 纯离线一致性校验（不联网）：22 行、每行 9 格；六栏逐列断言非空与格式（col_path/col_perm/col_freq/col_cfg/col_pii/col_hook 各 ok/bad 统计）；权限栏须含 PERM_ENUM 对应标志词；后台配置栏须有企业可信IP（TB 行为可信域名、AR-01 另须公钥）；个人信息字段列除 AUTH-01/TB-01/EC-01/CB-01/CB-03 外必须含真实敏感字段，EC-02 必含 mobile、CB-02 必含姓名/部门、AR-01 必含员工/外部/内容三类；对接点只认工单全名；链接与日期逐行断言；docs/matrix.json 与 Markdown 主表逐格同源；回调安全段、会话存档专项段、手机号/邮箱字段权限说明齐备 |
| scripts/constant_path_lookup.py | 侧边栏取数的恒定路径参考实现：入参白名单（字符串、1–64 字符、可打印 ASCII 0x21–0x7E），非法输入直接 400 且不查库（只写 reason + request_id 告警，不记原值）；合法输入走单一参数化查询 + 定长 404，原值绑参，不做归一化、折叠、裁剪或填充 |
| scripts/check_constant_path.py | 恒定路径自测：内存 sqlite3 + 语句记录器，断言四类合法输入（不存在/越权 org/越权 site/软删除）各执行 1 条相同 SQL、3 个参数、404 响应体逐字相同（69 字节）；12 类非法输入全部 400 且零查询、告警 12 条；6 组碰撞反例在旧归一化下本会撞成同 key，本实现全部 400，另有 9 个真实键变体同样 400、真实键仍 404 |
| scripts/check_fixtures.py | 接口桩样例校验：JSON 合法性、必需字段、个人信息模式扫描 |
| scripts/check_body_repro.py | 交付正文结构与可复现校验：解析正文九列合并表（22 行、21 条官方链接 + 1 条占位、22 个日期、六类、GRP 2、AR-01 在表内）；断言正文字符数不超过 9900、HTML 实体 0、40 位 sha 0、无外链依赖表述；抽取正文内 python 块 compile 后用 python - 实跑，要求 stdout 等于契约行，并核对正文已贴该 stdout |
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

交付正文结构与自检块实跑：

```bash
python scripts/check_body_repro.py ../../../solutions/AsterCode/2509-v1.md --out docs/checks/body-repro.txt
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

七个脚本均以退出码表示结果：0 通过，1 存在问题，2 输入或参数错误。CI 中按「离线四项 → 正文检查 → 联网检查」串联，任一失败会中断后续步骤。

## 本次校验结果

- 清单：rows=22 cols=9 main=21 ar_row=1 links=21 link_none=1 doc_mismatch=0 bad_date=0 dup=0 path_mix=0 cats=6 grp=2 ar_in_table=1 result=PASS（docs/checks/matrix-check.txt、docs/checks/row-count.txt）
- 对接点命名：22 行对接点栏均用工单原名（CRM 联系人 / 员工 AI 助手 / 管家 / 资源对接 / 商机流转 / 知识库与 SOP 工作台），不写裸「CRM」「助手」；verify_offline.py 只认全名，出现缩写即 hook_bad>0、exit 1
- 离线一致性：rows=22 cols=9，col_path/col_perm/col_freq/col_cfg/col_pii/col_hook 均 ok22 bad0；perm_enum=4；cfg_ip=20 cfg_domain=2；pii_thin=0 hook_bad=0；links=21 link_none=1 doc_mismatch=0 bad_date=0；json_mismatch=0；sec_cb=5 sec_ar=4 field_perm=1；result=PASS（docs/checks/offline-verify.txt）
- 正文：chars=9577 rows=22 cells=9 links=21 dates=22 cats=6 grp_in_ec=2 ar_row=1 ar_section=1 blocks=2 py_compile=1 run=1 entities=0 sha40=0 stdout=match result=PASS（docs/checks/body-repro.txt）
- 链接格式离线：去重链接格式全部合法，result=PASS（docs/checks/links-offline.txt）
- 链接可达性：逐条状态码与抓取时间见 docs/checks/links.txt、docs/checks/check-links.txt（联网模式结果）
- 接口桩：8 个样例文件全部通过 JSON 与个人信息模式检查，result=PASS（docs/checks/fixtures-check.txt）
- 文档链接审计：22 行逐条实测页面标题与接口语义一致，path id 与 scripts/wecom_paths.py 映射全部匹配（TB-02 按自研接口桩口径，审计里记录其 JS-SDK 文档 100746 供核对），result=PASS（docs/checks/link-audit.txt）
- 恒定路径：四类合法输入（不存在/越权 org/越权 site/软删除）各执行 1 条相同 SQL、3 个参数、404 响应体逐字相同；12 类非法输入全部 400、零条 SQL、告警 12 条且不含原值；6 组碰撞反例与 9 个真实键变体全部 400、真实键仍 404，result=PASS（docs/checks/constant-path.txt）

## 正文自检口径

交付正文内嵌一个纯标准库 python 块：22 行摘要（编号 | doc | 权限类 | 个人信息锚点 | 配置锚点），抽取后 python - 可直接跑，输出 rows=21 cells=9 links=21 dates=21 cats=6 grp_in_ec=2 ar_row=1 ar_section=1 result=PASS，正文同时贴该 stdout。

仓库侧 check_body_repro.py 再读正文渲染出来的九列表，逐行断言 9 格、21 条官方链接 + 1 条自研接口桩占位、22 个日期、六类齐备、GRP 2、AR-01 在表内，并抽取正文 python 块 compile + 实跑核对 stdout，两端口径一致。

统计口径：rows / links / dates 只数 21 个能力行，AR-01 单列为 ar_row=1；仓库脚本的 dates=22 指表内全部行（含 AR-01）。

## 如何扩展清单

1. 在 docs/capability-matrix.md 主表末尾追加一行，固定 9 格：编号+能力名、接口路径、所需权限、频率限制、后台配置、个人信息字段、对接点、官方文档链接、复核日期（YYYY-MM-DD，不晚于运行当天）。链接与日期不另设独立表。
2. 编号规则为「分类前缀-两位序号」，前缀为 AUTH、CT、EC、GRP、MSG、TB、CB、AR；GRP 计入 EC 类（六类口径），序号在类内递增且不重复。权限栏写清自建应用/通讯录/客户联系/存档 secret 与字段权限，并含 scripts/wecom_paths.py 中 PERM_ENUM 对应的标志词。
3. 接口路径必须是官方文档中真实存在的 cgi 路径或 JS-SDK 方法名（ww.* 开头）；本系统服务端点写在同一格「本系统 …」之后；路径栏不得混排链接或日期。
4. 官方文档链接写 developer.work.weixin.qq.com/document/path/ 下的具体文档 ID；新增或修改前先在 scripts/wecom_paths.py 登记映射，check_matrix.py 会比对「文档 id ↔ 接口语义 ↔ 页内端点特征」，不符即 exit 1。自研接口桩行链接栏写「无官方文档（自研接口桩）」并附旁注，复核日期照填。
5. 六栏每栏不少于 4 个字符，写具体限制而不是「按官方要求」这类空话。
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

- 清单版本：v1.2（2026-12-12 第 55 轮：AC1 六栏与 AC2 链接、日期合并为同一张九列表）
- 取证日期：2026-12-11
- 建议每季度复核一次官方文档并更新查阅日期与链接状态。
