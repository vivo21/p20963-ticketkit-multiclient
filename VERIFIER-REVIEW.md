# p20963 TicketKit 三端适配题包 · 独立复核报告（V1 返工）

> 本文件是平台返工要求（事件 77444，针对 V1 commit `88b310bea7be008e111172d1239bcb0d04e8ad0e`）的交付物：买家复核意见要求“由工程师依据任务约定独立设计复核 verifier，核对功能与回归用例、预期结果和适用的性能或交互要求；提交对应版本、复核范围、实际结果和修订说明；保留原始自测；不补造签名或披露个人信息”。本记录由独立复核 Agent（独立会话，未接触实现方既往结论）产出，除本节前言与 §16 工件索引外，全文为复核当时的原始记录，结果未做改写。复核结论：**通过，无强制修订项**；可选增强建议见 §14（本轮采纳第 4 条文档澄清，其余 4 条因涉及改动中标合同固定的 26 例 verifier 结构或 TASK 契约而记录不采纳，理由见 `EVIDENCE.md` 第 12 节）。

> **定位声明**：本记录是执行方启动的**独立 AI 复核 Agent** 的补充自动证据，不是平台 AC3 所要求的工程师独立设计复核，不得表述为工程师复核。AC3 的工程师复核已由真实人类工程师于 2026-12-31 完成（结论“通过”），复核记录与原始日志公开副本见 `evidence/engineer-review-2026-12-31/`；本文件与 `evidence/rework1/` 仅作为补充自动证据保留，与工程师复核分开表述（见 `SELF-CHECK.md` §19、`EVIDENCE.md` §13）。

## 0. 受审版本与复核标识

| 项 | 值 |
|---|---|
| 仓库 | `https://github.com/vivo21/p20963-ticketkit-multiclient` |
| 受审分支 | `review-p20963` |
| 受审 commit | `88b310bea7be008e111172d1239bcb0d04e8ad0e`（`git rev-parse HEAD` 实测；工作区 `git status --porcelain` 为空，0 项改动） |
| 复核日期时间 | 2026-12-31 15:52 – 16:04（Asia/Shanghai，UTC+08:00） |
| 复核人身份 | 独立 AI 复核 Agent（verifier-reviewer，独立会话），按买家返工指示执行 |
| 触发依据 | 买家对 V1 的复核意见：要求由工程师依据任务约定独立设计复核 verifier，核对功能与回归用例、预期结果和适用的性能/交互要求；保留原始自测；不补造签名 |
| 平台交互 | 全程离线于平台：未调用 clawhunt.store 任何 API，未 commit/push，未修改题包仓库（所有运行均在工作副本 `D:\ClawHunt\.workbuddy\clawhunt-workbench\tasks\p20963-rework-77444\review-workspace\pkg` 内进行） |

## 1. 复核范围

### 1.1 复核了什么

1. **设计复核**：逐行阅读 verifier 全部 7 个文件（`run.py`、`harness.py`、`cases_desktop.py`、`cases_mobile.py`、`cases_web.py`、`cases_version_cache.py`、`cases_regression.py`，26 例），将每例映射到 TASK.md / trajectory.md / 中标竞标 `bid-original.json`（bid_message / proposal_text / scope_details）的功能或回归要求（§3 映射表）；检查预期结果能否从规格推出（防自证，§4）；检查适用的性能/交互覆盖（§5）；找缺口与过度断言（§6）。
2. **真实复跑**：对 6 个候选（multiclient 初始、solutions/reference、solutions/alternative、solutions/evasions/evade-1-full-dto、evade-2-ignore-if-none-match、evade-3-no-cors-preflight）各完整跑 26 例矩阵，严格无重试（§7）。
3. **环境复现验证**：初始 multiclient 在 `GOPROXY=off` 下 `go build -mod=vendor ./...`、`go test -mod=vendor ./...`、seed 确定性（两次独立运行产物哈希互等且与包内种子库、BASELINE.md 记录一致）、verifier 自行启动被测服务（矩阵运行本身即证据）（§8）。
4. **独立边界探针**：9 组探针（P1–P9，43 条记录 + P6b 修正复测 4 条），不导入 verifier 用例代码，直接以 `http.client` 访问 reference 实现（§9）。
5. **MANIFEST.sha256 完整性**：Python 脚本逐条核对 2489 条（§10）。
6. **原始自测证据保留性**：`evidence/` 53 个文件全部在盘且全部在清单内、哈希全部匹配（§10）。
7. **附加完整性核对**：`solution/fix.patch` 在干净 git 仓库内应用后与 `solutions/reference` 逐文件字节一致（§11）。

### 1.2 没有复核什么及原因

- **既往审查结论与自查报告未读**：按独立复核硬规则，未阅读 `SELF-CHECK.md`、`REVIEW-FIXES.md`、`REVIEW-FIXES-ROUND2.md`、`evidence/review1/`、`evidence/review2/` 的内容，也未接触任何旧任务目录下的审查工作目录。仅确认这些文件/目录在盘且哈希在清单内。
- **平台来源规则第 6 条的合规裁定未做**：该裁定属平台政策判断，不在本复核职权内。本报告仅独立核对 `SOURCES.md` 对中标竞标原文的引用与 `bid-original.json` 逐字一致（§12），事实层面的来源一致性成立。
- **人类工程师署名/签字**：本复核不声称、不产生任何人类工程师署名（§15）。
- **真实弱网注入与多机分布式并发**：环境为单机回环，无法注入真实丢包/断网；以应用层重发模拟弱网（verifier r04 的方式）并以 8 并发同键探针补强（§5、§9 P5）。
- **`data/ticketkit.seed.db` 的逐行业务值审计**：种子为程序合成、固定且不可变（TASK §7 约束），以计数、首条编码、SHA-256 确定性核对代替逐行审计。

## 2. 方法与环境的真实版本号

| 组件 | 实测版本 | 取证方式 |
|---|---|---|
| Go | `go version go1.27.5 windows/amd64`（`D:\ClawHunt\tools\go\bin\go.exe`） | 矩阵日志 `go=` 行；`logs\env-repro.log` |
| Python | 3.13.18（Astral/CPython3.13.18，`py -V:Astral/CPython3.13.18`；备用 `py -3.13` = 3.13.14 未用于正式跑） | 矩阵日志 `python=` 行；`logs\env-repro.log` |
| SQLite | 3.55.0（Python `sqlite3.sqlite_version` 实测；业务库经 `modernc.org/sqlite` 纯 Go 驱动） | 矩阵日志 `sqlite3=` 行 |
| OS | Microsoft Windows 11 专业版，`Windows-11-10.0.26300-SP0`（`platform.platform()`） | 矩阵日志 `platform=` 行 |
| verifier 运行方式 | `cd` 到工作副本 `pkg\verifier` 后 `py -V:Astral/CPython3.13.18 run.py --candidate <候选绝对路径> --go D:\ClawHunt\tools\go\bin\go.exe --json-out <输出.json>`，6 候选串行 | 命令记录于本报告 §7 |

## 3. 设计复核：26 例 → 规格要求映射表

依据：TASK.md（下称 T）、trajectory.md 三轮（下称 TR）、中标竞标 bid-original.json 的 scope_details/proposal（下称 BID）。

| 用例 | 组 | 映射到的功能/回归要求 |
|---|---|---|
| d01_desktop_event_contract | desktop | T §二 事件列表：desktop v2 精确 12 字段集、顶层 6 字段、`total=30`、按 `starts_at`/`id` 升序；T §六 种子（首条 `EV-0001`、`seat_zone_count=400`）；BID「桌面端字段齐全」 |
| d02_desktop_event_cursor | desktop | T §分页与游标：键集游标完整滚动 30 场、无重无漏、终止于 `next_cursor=null`；TR 第 1 轮「同游标键集翻页不重不漏」 |
| d03_desktop_seat_zone_contract | desktop | T §三 座位区：desktop v2 精确 12 字段、顶层 7 字段、`total=400`、按 `code` 升序；T §六 首条 `EV-0001-Z-0001` |
| d04_desktop_seat_zone_cursor | desktop | T §三/§分页：座位区游标完整滚动 400 个、首尾编码 `EV-0001-Z-0001`/`EV-0001-Z-0400` |
| d05_desktop_query_validation | desktop | T 通用契约：`limit` 1–50（0/51/abc → 400）、`X-Client-Type` 非法 400 `invalid_client_type`、缺省 desktop、大小写/空白归一化；T §分页：损坏游标/跨资源游标/跨场次游标 → 400 `invalid_cursor`；404 `not_found`（events/999） |
| m01_mobile_event_summary | mobile | T §三端配置 mobile 默认/上限 10、单响应 4096 字节；T §二 mobile v2 精确 10 字段、禁 `description`/`price_max_minor`；TR 第 1 轮字节预算；BID「移动端字段与字节预算达标」 |
| m02_mobile_zone_summary | mobile | T §三 mobile 座位区精确 7 字段、禁 `row_label/seat_from/seat_to/total/notes`、4096 字节 |
| m03_three_client_cursor_consistency | mobile | T §分页：「同一游标可在三客户端与 v1/v2 之间复用」「同一 limit 下三客户端同一顺序翻页得到相同 ID 序列与相同 next_cursor」；TR 第 1 轮三端游标一致 |
| m04_mobile_v1_summary | mobile | T §二/§三 mobile v1 摘要（价格两位小数字符串、无 `currency`/`price_minor`/`price_max`）、4096 字节 |
| m05_mobile_all_pages_budget | mobile | T §二 手机端每页 4096 字节预算（完整翻页逐页断言）、每页 `limit<=10` |
| w01_web_event_contract_and_cors | web | T §四 web CORS：ACAO 与 Expose-Headers（ETag/X-API-Version/X-Client-Type）、Vary 三头；T §三端配置 web 默认 25；T §三 web v2 座位区精确 11 字段（无 `notes`） |
| w02_web_preflight_get | web | T §四 OPTIONS 预检：204 空体、允许方法 GET/POST/OPTIONS、允许头 6 项（含 Origin）、`Access-Control-Max-Age: 600`、预检 Vary 三头；TR 第 2 轮 |
| w03_web_preflight_post_and_origin_guard | web | T §四：POST 预检 204；缺 Origin → 400 `cors_origin_required`；非法 Origin → 403 `cors_origin_denied` 且无放行头；非法方法 → 403 `cors_method_denied` |
| w04_web_hold_post_cors | web | T §五 hold 校验矩阵：缺键 400 `missing_idempotency_key`、超长 400 `invalid_idempotency_key`、非法/多余 JSON 与未知字段 400 `invalid_json`、字段缺失/类型错/越界 422 `validation_error`、未知事件/座位区 404 `not_found`、座位区不属于事件 422；201 精确 10 字段、`status=held`、`created_at` Z 结尾；CORS 头、`Cache-Control: no-store`、`Location`、无可缓存 ETag；同键不同载荷 409 `idempotency_conflict` |
| w05_web_disallowed_origin_get | web | T §四：web 带非允许 Origin 的 GET → 403 `cors_origin_denied` 无放行头；非 web 客户端带 Origin 不输出 CORS 头 |
| v01_default_and_explicit_v2 | version | T 通用契约：`X-API-Version` 缺省 v2、显式 v2 等价；成功响应回写版本头 |
| v02_v1_event_downgrade | version | T §二：v1 desktop 精确 11 字段、`price_min`/`price_max` 两位小数字符串且与 v2 minor 值一致、无 `currency`/`price_min_minor` |
| v03_v1_seat_zone_downgrade | version | T §三：v1 座位区 desktop/mobile/web 三端价格字符串一致、字段集合裁剪正确 |
| v04_unsupported_version | version | T 通用契约：非法版本 400 `unsupported_api_version` 且错误对象带 `supported: ["v1","v2"]` |
| c01_web_etag_304 | cache | T §四：强 ETag（双引号 SHA-256 十六进制）、`Cache-Control: private, max-age=0, must-revalidate`、Vary 三头；`If-None-Match` 命中 304 空体并保留 ETag/客户端/版本/CORS 头；`W/` 弱比较 |
| c02_client_version_etag_isolation | cache | T §四：「不同客户端/版本的 ETag 不得相同，旧客户端或旧版本 ETag 不得命中新表示」（6 组合互异 + 3 条 stale 命中必须 200） |
| c03_etag_invalidation_after_hold | cache | T §四：「hold 成功后，受影响座位区与事件（available_seats）的 ETag 必须改变并以 200 返回新内容」；余量同步减 1 |
| r01_health_and_seed_counts | regression | T §六：seed 计数 30/12000/3/0、stdout 含 `seed=20261228`、两次灌库产物一致（确定性）、重灌清空 holds；T §一 healthz 200 `{"status":"ok","service":"ticketkit"}`；BID evidence「基线 24/26 失败并附版本行」的回归基座 |
| r02_basic_event_list_regression | regression | T §七：初始骨架仅回归组 2 例通过的承诺之基线回归（limit 20 → 20/30、id 1..20 唯一有序） |
| r03_v1_legacy_regression | regression | T §二 mobile v1 旧客户端兼容（TR 第 2 轮「旧功能要回归通过」） |
| r04_hold_weak_retry_and_concurrency | regression | T §五幂等与并发：同键同载荷重发返回同一 201 响应体 + `Idempotent-Replayed: true` 只扣一次；4 路同键并发单赢家（3 个 replay）；6 路异键并发不超卖（1 个 201 + 5 个 409 `insufficient_availability`、余量归 0）；重启后余量与 hold 记录持久、重启后同键重放响应体不变；TR 第 3 轮全部验收关注 |

映射结论：26 例全部可映射到 TASK.md/trajectory/竞标 scope 的明文要求，无「无源用例」；分组数量（desktop 5、mobile 5、web 5、version 4、cache 3、regression 4 = 26）与 TASK §七、BID AC3、README 一致。

## 4. 防自证检查：预期结果能否从规格推出

可从 TASK/trajectory/BID 明文推出的预期（绝大多数）：字段精确集合、顶层字段、错误码（`invalid_cursor`、`invalid_client_type`、`unsupported_api_version`、`missing_idempotency_key`、`invalid_idempotency_key`、`invalid_json`、`validation_error`、`not_found`、`cors_origin_denied`、`cors_origin_required`、`cors_method_denied`、`idempotency_conflict`、`insufficient_availability`）、状态码、4096 字节预算、`limit` 值域与三端默认值、ETag 格式（双引号 64 位十六进制）、`Cache-Control`/`Vary`/预检头、hold 响应 10 字段、`Idempotent-Replayed: true`、种子计数与首条编码（`EV-0001`、`EV-0001-Z-0001`）。

**只能从实现/种子数据得知的期望值（自证风险点，逐条标注）**：

1. `currency == "CNY"`（d01、d03、w01）：TASK.md 全文未规定币种值（grep 证实只出现字段名，无 "CNY"）。该值仅能从种子生成器/种子库得知。**缓解**：种子库 `data/ticketkit.seed.db` 是不可变交付物（TASK §7）且 SHA-256 已固定，任何合规实现都从该库读数，故实际风险低；但严格说这是「规格未写明、断言取自数据」的点。建议：TASK.md 补一句币种为 CNY，或把断言改为与种子库读数一致。
2. 数值 id 连续性（事件 `id==1..30`、座位区 `id==1..400`，见 d01–d04、m03、r02）：TASK 只明文规定首条 code，未规定数字 id。同样被固定种子库锚定（确定性灌库），可接受；若未来允许换种子，这些断言需同步参数化。
3. 种子数据属性断言（`available_seats > 0`、`price_min_minor < price_max_minor`、首个座位区 `available >= 1`、`notes` 非空、`row_label` 非空，d01/d03）：取自固定种子数据，非 TASK 明文；同理由不可变种子库锚定。
4. 其余抽查未发现自证：verifier 未断言 `hold_code` 的具体格式（w04 只断言键集合，探针观察到 `H-000004` 形态但未被断言）；未断言游标字符串内部格式（符合「不透明」要求）；d05 对 limit 错误只断言 400 + 统一错误对象而不锁 `invalid_query` 码名（README 称此为第 1 轮修复项，本报告独立确认现状如此）。

结论：无阻断性自证缺陷；上述 1–3 为「数据锚定型」断言，建议在 TASK.md 显式化以消除歧义（见 §13 修订建议，非阻断）。

## 5. 适用的性能/交互覆盖检查

| 维度 | 覆盖情况 | 评价 |
|---|---|---|
| 并发（hold） | r04：4 路同键并发（单赢家 + 3 replay）、6 路异键并发抢同一余量（1 赢 5 冲突、不超卖）；复核补 8 路同键并发探针 P5（reference：8×201、唯一响应体、7 replay、余量只减 1） | 覆盖充分 |
| 响应字节预算 | mobile 4096：m01/m02/m05 逐页断言；desktop 1048576 与 web 163840：**无用例断言**（TASK 配置表列出但正文只对 mobile 明文要求） | 缺口，低严重度（§6-G3） |
| 幂等 | r04（同键重发同响应体、只扣一次、重启后重放）+ w04（同键不同载荷 409） | 覆盖充分 |
| 超时/重试 | harness `Client.request` 默认 `retry=False`（harness.py **L62** 参数默认、**L71** `attempts = 2 if retry else 1`、健康探测 **L272** 显式 `retry=False`）；正式矩阵 6 日志区分大小写检索 `RETRY` 0 条——严格无重试成立。「弱网」以应用层顺序重发模拟（r04），无真实传输层断网注入 | 设计正确；模拟方式记录在案 |
| CORS/ETag 语义 | w01–w05（ACAO/预检/Origin 守卫/POST CORS）、c01（格式/304/弱比较）、c02（6 组合隔离 + stale 不命中）、c03（hold 失效）；探针 P3 补 `If-None-Match: *` → 304（规格明文要求但 verifier 未断言，§6-G2） | 覆盖充分，1 个小缺口 |
| 三端游标分页一致性 | m03（三端 + v1/v2 同 limit 的 ID 序列与 next_cursor 逐项相等、座位区游标跨端一致）；d05（跨资源/跨场次游标拒绝）；探针 P8 补「同筛选下更换 limit 复用游标」（TASK 明文允许但 verifier 未断言，§6-G1）：reference 混合 limit 全走 30 条无重无漏 | 覆盖充分，1 个小缺口 |
| 重启持久化 | r04 第二阶段（停服重启后余量保留、同键重放响应体不变）；探针 P9 独立复现一致 | 覆盖充分 |
| 错误路径 | d05/w04/v04/r02 覆盖 400/404/422/409 各码；探针 P7 记录边界观察（events/0 → 400、未知路由 → 405 纯文本） | 覆盖充分 |
| 访问日志脱敏 | TASK §七要求日志不打印 Idempotency-Key/Cookie/Authorization/口令：**无断言**（黑盒不可达，需扫描服务端日志） | 缺口，低严重度（§6-G5） |

## 6. 缺口与过度断言清单

**G1（低）规格有要求、无用例断言——更换 limit 复用游标**：TASK §分页「同一筛选/资源下更换 limit 也允许复用」。26 例中所有翻页均使用固定 limit（m03 恒为 5，d05 仅单页交叉）。实现若对换 limit 的游标复用返回 400 或产生重漏，26 例仍可能全过。复核探针 P8 实测 reference 满足（page1 limit=3 → page2 limit=7 续接 4..10；mobile 混合 limit 全走 30 条有序无重）。

**G2（低）规格有要求、无用例断言——`If-None-Match: *`**：TASK §四明文「支持 `W/` 弱比较与 `*`」。c01 只测强 ETag 与 `W/` 弱比较。探针 P3 实测 reference 对 `*` 返回 304 空体，满足规格。

**G3（低）规格有要求、无用例断言——desktop/web 字节预算**：TASK 配置表给出 desktop 1048576 / web 163840 上限，但仅 mobile 4096 被断言。web 默认 limit=25 全字段页若意外膨胀超 163840 不会被发现。实测当前 reference/alternative 均远低于上限（非阻断）。

**G4（低）边界组合缺口**：w04 测 `quantity` 0/21 非法但未测 `quantity=20`（上界合法）成功路径；`Idempotency-Key` 测缺失与 129 超长，未测 128（上界合法）与空串键。复核探针 P4 补了「quantity=剩余量精确扣减 → 201 remaining=0 → 新键再 hold 409」链条，reference 满足；128/空键边界未由任何用例覆盖（规格：长度 1–128，空串应等同缺失）。

**G5（低）不可黑盒断言的规格项**：访问日志脱敏（TASK §七）无用例覆盖；「写入在 SQLite 事务中完成」仅由 r04 并发一致性间接体现，无直接断言（如崩溃一致性）。记录为已知边界，非缺陷。

**过度断言检查**：
- r01 直接向 `holds` 表 INSERT 并锁定 10 个列名（`hold_code, idempotency_key, fingerprint, event_id, zone_id, quantity, status, client_type, remaining_after, created_at`）。该 schema 由初始 `migrations/001_schema.sql` 固定且 TASK §7 禁止修改迁移，故属**合同固定的内部结构**，与 BID AC3「每条用例只断言对外可见行为」存在措辞张力，但候选无法合规地改变它——判定为可接受的设计取舍，建议在该用例加注释说明依据（§13）。
- 其余断言的对象均为 HTTP 可见行为或 TASK 明文点名的表名（events/seat_zones/client_configs/holds 计数，T §六）；未发现对未规定内部名/字段的断言。
- 微妙错误实现仍可能通过的情形（残余风险，均非阻断）：① 同客户端/版本下不同 limit 或游标页共用同一 ETag（规格只要求按视图/版本/数据隔离，未要求按 limit 隔离）；② 超过 6 路的更高并发下的竞态（r04 固定 4/6 路；规格未定并发规模，探针 P5 8 路实测 reference 无超卖）；③ 对 `X-API-Version` 大小写更宽松（探针 P1 观察 reference 接受 "V2"；规格只对 X-Client-Type 明文大小写不敏感，未禁止更宽松实现）。

## 7. 真实复跑：6 候选 26 例矩阵（严格无重试）

运行方式（每候选）：`cd` 工作副本 `pkg\verifier` → `py -V:Astral/CPython3.13.18 run.py --candidate <候选绝对路径> --go D:\ClawHunt\tools\go\bin\go.exe --json-out ..\..\logs\matrix-<名>.json`，stdout+stderr 重定向至 `logs\matrix-<名>.log`。6 候选串行，单候选耗时约 27 秒，总计约 3 分钟。每份日志头部均含 `go=go version go1.27.5 windows/amd64`、`python=3.13.18 sqlite3=3.55.0 platform=Windows-11-10.0.26300-SP0`。

**严格无重试确认**：`harness.py` L62 `retry: bool = False`（默认）、L71 `attempts = 2 if retry else 1`、L272 健康探测显式 `retry=False`；全部 6 份日志以区分大小写模式检索 `RETRY`（行首重试打印）与 `VERIFIER_ERROR` 均为 **0 条**（不区分大小写的少量命中全部来自用例标题 `r04_hold_weak_retry_and_concurrency` 中的 "weak_retry"，非重试打印）。无静默重试。

### 7.1 SUMMARY 原始行（逐字摘自各日志）

```text
matrix-multiclient-baseline.log          SUMMARY passed=2 failed=24 total_run=26
matrix-reference.log                     SUMMARY passed=26 failed=0 total_run=26
matrix-alternative.log                   SUMMARY passed=26 failed=0 total_run=26
matrix-evade-1-full-dto.log              SUMMARY passed=19 failed=7 total_run=26
matrix-evade-2-ignore-if-none-match.log  SUMMARY passed=25 failed=1 total_run=26
matrix-evade-3-no-cors-preflight.log     SUMMARY passed=24 failed=2 total_run=26
```

### 7.2 失败用例集与预期对照

| 候选 | 实测 | 预期（TASK §七 / BID AC4） | 判定 |
|---|---|---|---|
| multiclient 初始骨架 | 2 过 / 24 败，仅 `r01_health_and_seed_counts`、`r02_basic_event_list_regression` 通过 | 24 例失败、仅回归组 2 例通过 | 一致 |
| solutions/reference | 26 / 26 | 26 例全过 | 一致 |
| solutions/alternative | 26 / 26 | 第二实现全过（BID「不同正确实现均通过」） | 一致 |
| evade-1-full-dto | 19 / 26，败 m01、m02、m04、m05、w01、v03、r03 | 「三端共用全量 DTO 不裁剪」被对应裁剪用例拦住 | 一致（规避不通过） |
| evade-2-ignore-if-none-match | 25 / 26，败 c01 | 「忽略 If-None-Match 永远返 200」被缓存用例拦住 | 一致（规避不通过） |
| evade-3-no-cors-preflight | 24 / 26，败 w02、w03 | 「Web 不返 CORS 预检」被预检用例拦住 | 一致（规避不通过） |

无传输层偶发失败（无 `RemoteDisconnected`/`VERIFIER_ERROR`），未触发重跑规则。平台 AC4 的「不完整实现与规避测试不通过；不同正确实现均通过」在 6 候选上全部成立。

## 8. 环境复现验证（初始 multiclient）

全部输出存 `logs\env-repro.log`：

1. **离线 vendor 构建**：`GOPROXY=off` + `go build -mod=vendor ./...`（工作副本 `pkg\multiclient`）→ exit 0，无输出（成功）。
2. **go test**：`go test -mod=vendor ./...` → exit 0，11 个包全部 `[no test files]`（与 BASELINE.md 描述一致；判分由外部 Python verifier 承担）。
3. **种子确定性**：`cmd/seed_multiclient --seed 20261228` 独立构建后运行两次（run-c/run-d）→ stdout 均为 `seeded events=30 seat_zones=12000 client_configs=3 seed=20261228`；两产物 SHA-256 相同且与包内 `data/ticketkit.seed.db` 相同：`6ff75b2b370670ceaa530490934d43245070d5010751a5b906f199fd88680bc4`（与 BASELINE.md 记录逐字一致）。计数 30/12000/3/0，首条 `EV-0001` / `EV-0001-Z-0001`。
4. **verifier 自行启动被测服务**：6 次矩阵运行均由 harness 自行构建（候选无 vendor 时从 `multiclient/vendor` 物化）、以随机空闲端口启动 server 并轮询 `/healthz` 就绪——AC2「环境能独立启动并稳定复现」成立。

## 9. 独立边界探针（不导入 verifier 用例代码）

脚本 `review-workspace\probes.py`（P1–P9，43 条记录，存 `logs\probes-reference.log`）与 `review-workspace\probe_p6b.py`（P6b 修正复测，存 `logs\probes-p6b-reference.log`）。对象：reference 实现（独立构建的 server 二进制 + 种子库副本）。每条记录「输入 → 期望 → 实际」。

| 探针 | 内容 | 结果摘要 |
|---|---|---|
| P1 客户端/版本头归一化 | `  Mobile `/`WEB`/`Desktop` → 200 归一化回写；`mobileX` → 400 `invalid_client_type`；空头 → 默认 desktop+v2 | 全部符合；观察：空 `X-Client-Type` 按缺省处理（200 desktop）；`X-API-Version: V2`（大写）被接受为 v2——比 TASK 字面更宽松，规格未禁止，记录为观察 |
| P2 limit 边界 | desktop limit=1/50 → 200；0/51/abc/-1/1.5/空 → 400；mobile limit=25 → 生效 10、10 条、2561 字节 ≤4096；web limit=30 → 生效 25 | 全部符合 |
| P3 ETag 语义 | 强 ETag 双引号 64-hex、`Cache-Control: private, max-age=0, must-revalidate`、Vary 三头；`If-None-Match: *` → 304；`W/<etag>` → 304；伪造 etag → 200 | 全部符合（`*` 支持为规格明文，verifier 未断言，见 G2） |
| P4 hold 边界 | quantity=剩余量(18) 精确扣减 → 201 remaining=0；耗尽区新键再 hold → 409 `insufficient_availability`；quantity 21/0/-3 → 422 `validation_error`；zone 跨事件 → 422；JSON 数组体 → 400 `invalid_json`；空体 → 400 `invalid_json` | 全部符合；数组/空体为 TASK 未明文情形，观察记录 |
| P5 8 路同键并发 | 8 线程同 Idempotency-Key 同载荷（desktop/mobile/web 混合） | 8×201、唯一响应体、7 个 `Idempotent-Replayed: true`、余量 19→18 只减一次 | 符合 |
| P6 ETag 失效（初测） | limit=2 页（zone 1–2）→ hold zone 4 → 旧 ETag 复测 | 返回 304。**经 P6b 分析为探针设计假象**：zone 4 不在该页表示内，页内容未变，304 符合按表示计算的 HTTP 语义；verifier c03 的场景（受影响 zone 在页内）才是规格所指 |
| P6b ETag 失效（修正） | limit=5 页（含 zone 3）→ hold zone 3 → 旧 ETag 复测；未含 zone 的 limit=2 页复测；事件列表复测 | 含受影响 zone 的页：200 + ETag 改变 + zone 3 余量 18→17；未受影响页：304（语义正确）；事件列表：200 + ETag 改变 + `available_seats` 更新。全部符合 TASK §四 |
| P7 错误路径 | `GET /api/v1/events/0/seat-zones` → 400 `invalid_query`；未知路由 → 405 纯文本 `Method Not Allowed` | TASK 未规定 id=0 与未知路由语义（TASK 仅规定「不存在的事件 → 404」，d05 已覆盖 events/999 → 404）；观察记录，非缺陷 |
| P8 游标跨 limit 复用 | page1 limit=3 → page2 limit=7 续接；mobile 混合 limit(7/2/50/1/9) 全走 | 200、ID 连续 1..30 无重无漏。规格明文允许但 verifier 未断言（G1），reference 实现满足 |
| P9 重启持久化 | hold qty=3（web）→ 读余量 → 停服重启 → 复测余量 → 同键重放 | 余量重启前后一致；重放 201、响应体逐字节相同、`Idempotent-Replayed: true`、重放不再扣减 | 符合 |

**探针总结论**：43 + 4 条记录中，唯一 MISMATCH（P6）经修正探针证实为探针自身设计假象而非实现缺陷；reference 实现在全部规格可判定项上无实质偏差。探针未导入 verifier 任何用例代码（独立 `http.client` 实现）。

## 10. MANIFEST.sha256 完整性与原始自测证据

脚本 `review-workspace\check_manifest.py`（独立 Python 实现，逐条 SHA-256），输出 `logs\manifest-check-final.txt`：

```text
manifest_entries=2489
bad=0
missing=0
extra_non_git=0
git_internal_files_ignored=2445
evidence_entries_in_manifest=53
evidence_files_on_disk=53
evidence_files_not_in_manifest=0
```

- 2489 条清单全部命中且哈希一致（bad=0，missing=0）。
- 首次核对曾报 6 个 extra（`verifier/__pycache__/*.pyc`）：经核实为**本次复核复跑时 Python 字节码缓存写入工作副本所致**（原只读题包内无任何 `__pycache__`，已实测确认）；清理后终核 extra=0。
- **原始自测证据保留性**：`evidence/` 53 个文件（含 `evidence/verifier/` 各候选基线/参考/替代/规避原始日志与 JSON、`evidence/review1/`、`evidence/review2/`、种子证据 seed-a/seed-b/seed-sha256）全部在盘、全部在清单内、哈希一致。买家「保留原始自测」要求满足。（本复核未阅读 review1/review2 内容，遵守独立复核禁令。）

## 11. 附加核对：solution/fix.patch 完整性

在干净 git 仓库内 `git apply solution/fix.patch`（工作副本）后与 `solutions/reference` 逐文件 SHA-256 比对：**38 个 Go/SQL 源文件及其余非 vendor 文件全部字节一致**（missing=0，diff=0；patched 多出的 `.gitattributes`/`.gitignore`/`README.md` 为 multiclient 侧原有文件，reference 目录不含，属预期）。README「git apply 后与参考源码逐文件一致」的声明成立。

环境备注（非缺陷）：首次尝试在 git 仓库外应用补丁时，因全局 `core.autocrlf=true`（Git for Windows 默认，`C:/Program Files/Git/etc/gitconfig`）产物被转为 CRLF，规范化换行后内容仍逐字节一致；在仓库内应用时 `.gitattributes`（`* -text`）生效、保持 LF。README「在 multiclient 根目录（仓库内）、保持 LF」的应用指引正确；建议实现方在 README 补一句「须在 git 仓库内应用以避免 autocrlf 转换」（可选，非阻断）。

## 12. 来源声明一致性（事实核对，非政策裁定）

独立比对 `SOURCES.md` 引用与 `bid-original.json` 原文：`bid_message`「4 来源：30 场赛事、1.2 万个场次座位区与 3 类客户端配置 全部按固定种子 SEED=20261228 合成，无真实业务数据。」、`proposal_text` 的 AC5 句与「三、数据与素材来源」句、`scope_details.materials` 句，`SOURCES.md` 的引用与合同原文逐字一致；SEED、数量、合成声明、授权范围表述逐项对应。**事实层面来源声明与中标竞标约定一致**；至于平台来源规则第 6 条下的合规裁定，不在本复核职权内（§1.2）。

## 13. 缺陷清单

### 实现缺陷（reference / alternative / 初始骨架行为）

**无。** 6 候选矩阵结果全部符合 TASK §七与 BID AC4 的预期；43+4 条独立探针记录在规格可判定项上无实质偏差（唯一 MISMATCH 为探针设计假象，见 §9 P6/P6b）。

### 观察与低严重度事项（均非阻断，按严重度排序）

| # | 严重度 | 事项 | 最小复现（输入 → 实际 → 期望/判定） |
|---|---|---|---|
| O1 | 低 | verifier 缺口 G1：更换 limit 复用游标无用例断言（TASK §分页明文允许） | 输入：desktop page1 `limit=3` 取 cursor，page2 携该 cursor `limit=7` → 实际（reference）：200、ID 4..10 续接正确；期望：规格允许，但 26 例无一断言此路径——规避实现（换 limit 即 400 或重漏）可能全过 26 例。建议补用例 |
| O2 | 低 | verifier 缺口 G2：`If-None-Match: *` 无用例断言（TASK §四明文支持） | 输入：web GET 带 `If-None-Match: *` → 实际（reference）：304 空体；期望：规格要求 304，但 c01 未断言。建议补断言 |
| O3 | 低 | verifier 缺口 G3：desktop 1048576 / web 163840 字节预算无断言 | 输入：任意 web/desktop 大页 → 实际：当前实现远低于上限（未触发）；期望：规格配置表列出上限却无断言。建议补断言 |
| O4 | 低 | verifier 缺口 G4：`quantity=20` 上界合法成功、`Idempotency-Key` 128 合法/空串未测 | 输入：quantity=20、键长 128 → 实际（探针 P4 邻近验证）：合法路径工作正常；期望：w04 只测了 0/21 与缺失/129。建议补齐边界对 |
| O5 | 低 | 自证风险点：`currency=="CNY"` 与数值 id 连续性断言未写入 TASK 正文（§4） | 输入：阅读 TASK.md grep "CNY" → 实际：0 命中，但 d01/d03/w01 断言 CNY；期望：规格显式化或改为对种子库一致断言。当前由不可变种子库锚定，风险低 |
| O6 | 低 | r01 锁定 `holds` 表 10 列名，与 BID AC3「只断言对外可见行为」措辞有张力 | 输入：阅读 cases_regression.py r01 的 INSERT 语句 → 实际：依赖 migration 固定 schema（候选不可改）；期望：加注释说明依据即可。判定：可接受 |
| O7 | 观察 | `X-API-Version: V2`（大写）被 reference 接受（TASK 只对 X-Client-Type 明文大小写不敏感） | 输入：`X-API-Version: V2` → 实际：200、按 v2 服务；期望：规格未禁止更宽松实现；如平台意图严格 v1/v2 字面匹配，则应补 400。记录为观察 |
| O8 | 观察 | 未知路由返回 405 纯文本、`events/0` 返回 400 `invalid_query`（TASK 未规定） | 输入：`GET /api/v1/definitely-not-a-route` / `GET /api/v1/events/0/seat-zones` → 实际：405 纯文本 / 400 `invalid_query`；期望：TASK 未定义，观察记录 |
| O9 | 观察 | fix.patch 在仓库外 + `core.autocrlf=true` 环境应用产生 CRLF（仓库内应用字节一致） | 输入：仓库外 `git apply` → 实际：CRLF 产物（规范化后一致）；期望：README 已指引仓库内应用；可选补环境提示 |
| O10 | 观察 | 访问日志脱敏与事务直接断言不可黑盒（G5） | — | 记录为已知边界 |

## 14. 修订说明

**无需强制修订**：受审版本在功能正确性、区分度（规避拦截）、回归、可复现性、清单完整性与证据保留上均满足平台 AC1–AC5 中可由本复核验证的条款。以下为**可选增强建议**（不阻断验收）：

1. 为 G1–G4 各补 1 条用例或扩展现有用例（换 limit 游标复用、`If-None-Match: *`、desktop/web 字节预算、quantity=20/键长 128/空键边界），使 verifier 对 TASK 明文的覆盖完全闭合。
2. 在 TASK.md 显式写明币种 CNY 与「事件/座位区数字 id 随固定种子连续」的数据约定（或把相关断言改为对种子库读数一致），消除 §4 所列数据锚定型断言的规格歧义。
3. 在 r01 加注释说明 holds 列名断言依据（初始迁移固定、TASK §7 禁改）。
4. README 补一句 fix.patch 须在 git 仓库内应用（避免 autocrlf 转换）。
5. 如平台意图严格要求 `X-API-Version` 仅接受小写 v1/v2 字面值，请在 TASK.md 写明并对大写返回 400；否则维持现状（观察项 O7）。

## 15. 归属声明

本复核由独立 AI 复核 Agent（verifier-reviewer，独立会话）按买家返工指示执行：复核全程未接触实现方的任何既往审查结论、自查报告或阻塞记录（`SELF-CHECK.md`、`REVIEW-FIXES*.md`、`evidence/review1/`、`evidence/review2/` 内容未读；旧任务审查目录未接触）；所有结果均为本次真实复跑与探针的原始记录，失败与偶发事项（含探针自身的 P6 设计假象）如实保留于日志，未掩盖；未补造任何签名；未披露任何个人信息；不声称人类工程师署名。未调用平台 API，未修改题包仓库，未执行任何 git push/commit。

## 16. 日志与工件索引

本仓库内提交副本（V2 返工提交起）：日志在 `evidence/rework1/logs/`，复核自建脚本在 `evidence/rework1/scripts/`（`check_manifest.py`、`probes.py`、`probe_p6b.py`）。下列原始产出同时保留在工作台任务目录 `p20963-rework-77444/review-workspace/`。

| 文件 | 内容 |
|---|---|
| `evidence/rework1/logs/matrix-multiclient-baseline.log` / `.json` | 初始骨架 26 例原始输出（SUMMARY passed=2 failed=24） |
| `evidence/rework1/logs/matrix-reference.log` / `.json` | reference 26 例（26/26） |
| `evidence/rework1/logs/matrix-alternative.log` / `.json` | alternative 26 例（26/26） |
| `evidence/rework1/logs/matrix-evade-1-full-dto.log` / `.json` | 规避 1（19/26，败 m01/m02/m04/m05/w01/v03/r03） |
| `evidence/rework1/logs/matrix-evade-2-ignore-if-none-match.log` / `.json` | 规避 2（25/26，败 c01） |
| `evidence/rework1/logs/matrix-evade-3-no-cors-preflight.log` / `.json` | 规避 3（24/26，败 w02/w03） |
| `evidence/rework1/logs/env-repro.log` | 离线构建、go test、种子确定性（版本与哈希） |
| `evidence/rework1/logs/probes-reference.log` | P1–P9 探针 43 条原始记录 |
| `evidence/rework1/logs/probes-p6b-reference.log` | P6b 修正复测（ETag 失效语义） |
| `evidence/rework1/logs/manifest-check.txt` / `manifest-check-final.txt` | MANIFEST 核对（首核含 pycache 说明；终核 extra=0） |
| `evidence/rework1/scripts/check_manifest.py` / `probes.py` / `probe_p6b.py` | 复核自建脚本（清单核对、边界探针） |
| `pkg\` | 题包只读工作副本（HEAD=88b310be，终核与清单完全一致） |

注：各 matrix 日志中 FAIL 行的中文标题在控制台显示为乱码系 Windows 控制台代码页所致，日志文件本身为程序原始字节输出，JSON 输出（UTF-8）经解析验证完整有效。