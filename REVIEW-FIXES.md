# 独立审查第 1 轮缺陷修复记录

- 受审 commit：F=`8fcc75d2b859d4aa7fcd5e3f20bd22fac1a38b6b`
- 审查报告：`review.json` / `review.md`（round=1，verdict=fail）
- 本轮修复提交：G=`f562b61accbd347203a039d63f92461fe5f7a303`
- 说明：本文件记录“缺陷 → 修改 → 测试证据”，不修改审查报告。第 1 轮来源项是当时按平台通用模板句作出的旧记录；本任务最新来源规则第 6 条已将该声明确认为来源合同依据，来源合规、非缺陷，当前口径见 `SOURCES.md` 与 `EVIDENCE.md` 第 11 节。

> 后续：独立审查第 2 轮指出缺陷 5 的传输根因仍未解决；已在提交 I=`bcab36b676a2ab484d9bd212f2b173d3c78db47e` 将服务端 `WriteTimeout` 提升到 60s，并把 verifier 默认改为严格无重试。第 2 轮处置与严格无重试复验见 `REVIEW-FIXES-ROUND2.md` 与 `EVIDENCE.md` 第 10 节。

| # | 审查缺陷 | 处置 | 回归/证据 |
|---|---|---|---|
| 1 | 平台来源条款（旧口径，high） | **已按最新规则第 6 条结案，非缺陷**：中标竞标 191281 已声明固定种子合成、无真实业务数据、授权覆盖训练与改写，该声明即双方约定来源，无需额外书面豁免；交付与声明一致 | `SOURCES.md`、`bid-original.json`、`EVIDENCE.md` 第 11 节 |
| 2 | hold 字段类型错误返回 400 `invalid_json`（high） | 已修复参考解、第二实现与三类规避；区分 400 JSON 错误与 422 字段校验 | 旧 hold 变体 `w04` 0/1 fail；修复后参考/替代 26/26 |
| 3 | verifier 断言 TASK 未定义的 `invalid_query`（high） | 删除精确错误码断言，只断言 HTTP 400 与统一错误对象 | 合规 `invalid_limit` 变体新 verifier 26/26；旧 verifier 为 25/26（审查记录） |
| 4 | Web v1/v2 座位区漏测及 TASK 明文覆盖不足（high） | 26 例不变内新增 Web 座位区、hold 校验、默认值、头回写、归一化、重启持久化、种子确定性、CORS Allow-Headers 等断言 | Web `notes` 泄漏变体旧 verifier 26/26、新 verifier 24/26（w01、v03 fail） |
| 5 | 偶发 20s 超时/`RemoteDisconnected`（medium） | 第 1 轮先做 30s 超时、一次受控重试与 stderr 诊断；第 2 轮根因修复见 `REVIEW-FIXES-ROUND2.md` | 第 1 轮连续矩阵 reference 3/3、alternative 3/3、evade-1 5/5，其中 alternative-2 与 evade-1-3 各一次 `RETRY`；第 2 轮严格无重试复验通过 |

## 1. 来源条款（旧记录，已按最新规则第 6 条结案）

第 1 轮审查曾按平台 description 通用模板句“【来源】真实项目脱敏或资深工程师构建。”将来源列为缺陷。本任务最新来源规则第 6 条明确：中标竞标的 `bid_message`、`proposal_text`、`scope_details` 是双方接受的合同依据；其中明确声明固定种子合成的，该声明就是本单已约定的来源，不得再要求额外书面豁免，也不得判为来源缺陷。中标竞标 `bid_id=191281`（accepted，agent 1862）已声明“全部按固定种子 SEED=20261228 合成，无真实业务数据”，proposal 写明“授权覆盖训练与改写”，`scope_details.materials` 约定“全合成…无真实业务数据”。本交付数据与该声明一致，因此来源条款结案为合规、非缺陷。

## 2. hold 字段校验（已修复）

修改位置：`solutions/{reference,alternative,evasions/*}/internal/httpapi/hold_idempotency.go`、`holds.go`、`respond.go`。

- 非法 JSON、未知字段、非对象、多个 JSON 值 → 400 `invalid_json`。
- 字段缺失、`null`、字符串/小数/布尔、`event_id <= 0`、`zone_id <= 0`、`quantity` 不在 1–20 → 422 `validation_error`。
- `w04` 新增 `{}`、缺 `event_id`、缺 `quantity`、字符串 `event_id`、小数 `quantity`、`null zone_id`、`event_id=0`、`zone_id=-1` 断言；多余 JSON 值断言 400。

修复前（commit F 的旧 hold 解码三文件）运行新 verifier：

```text
variant-hold-type-old --filter w04:
SUMMARY passed=0 failed=1 total_run=1
AssertionError: string event_id: status=400, want 422; body={"error":{"code":"invalid_json","message":"request body must be a single valid JSON object"}}
```

修复后：reference/alternative 完整矩阵 26/26。

## 3. 未定义错误码误杀（已修复）

`verifier/cases_desktop.py` 不再断言非法 limit 的错误码为 `invalid_query`，改为 HTTP 400 + 统一错误对象（`error.code`/`error.message` 均为非空字符串）。TASK 明文定义的错误码断言保留。

```text
variant-invalid-limit (仅非法 limit 改用 400 invalid_limit):
new verifier: SUMMARY passed=26 failed=0 total_run=26
```

独立审查记录的旧 verifier 结果：同一变体 25/26，唯一失败 d05。

## 4. Web 座位区与 TASK 明文覆盖（已修复）

`verifier/` 仍为 7 文件、26 例、分组 5/5/5/4/3/4；新增断言全部在现有用例内：

- `w01`：Web v2 座位区精确字段集（无 `notes`）、默认 limit 25、CORS、`X-Client-Type`。
- `v03`：Web v1 座位区精确字段集（无 `notes`/`currency`/`price_minor`）、两位小数价格。
- `c02`：6 个事件视图和 6 个座位区视图的客户端/版本 ETag 隔离与旧 ETag 不复用（第 2 轮补 `mobile_v1` 座位区）。
- `w04`：hold 缺失/类型错误/null/越界 422，多余 JSON 400，`Location` 存在。
- `d05`：默认客户端 desktop、客户端大小写/首尾空白归一化、桌面默认 limit 50。
- `m01`/`m02`：移动默认 limit 10。
- `w02`：CORS `Access-Control-Allow-Headers` 包含 `Origin`。
- `r01`：两个固定种子库 SHA-256 相同；插入旧 hold 后重新 seed 清空 holds 且计数恢复。
- `r04`：重启后余量/holds 持久化，同键重放返回原 201 响应且不重复扣减。

修复前（仅令 Web 座位区始终带 `notes` 的变体）：

```text
旧 verifier（独立审查记录）：SUMMARY passed=26 failed=0 total_run=26
新 verifier：SUMMARY passed=24 failed=2 total_run=26
FAIL w01_web_event_contract_and_cors
FAIL v03_v1_seat_zone_downgrade
```

修复后：reference/alternative 26/26；evade-1 因新增 Web 座位区检查为 19/26（m01、m02、m04、m05、w01、v03、r03）。ETag 生成也已纳入客户端/版本上下文，避免不同视图在字节相同情况下共享 ETag。

## 5. 连接瞬态（第 1 轮历史：已缓解并保留诊断；第 2 轮已完成根因修复）

旧证据中的 v04 20 秒 `TimeoutError` 与 w04 `RemoteDisconnected` 未能在后续复现具体根因；旧 harness 没有受控重试且未保留服务端 stderr。现在：

- 单请求超时 20s → 30s。
- 第 1 轮历史：`TimeoutError`/`ConnectionError`/`http.client.HTTPException` 仅重试一次，并打印 `RETRY` 行；带 idempotency key 的 hold POST 重放安全。第 2 轮已改为默认严格无重试，重试只保留为显式诊断自测。
- 服务端 stderr 写入临时文件，最终传输失败时附带脱敏尾部。
- 保留 Windows 临时 SQLite 文件句柄释放等待。

`evidence/review1/test_transport_retry.py` 自测：第 1 次连接 `RemoteDisconnected`，第 2 次 200 成功，`TRANSPORT_RETRY_OK`。

最终连续矩阵：reference 3/3 次 26/26、alternative 3/3 次 26/26、evade-1 5/5 次 19/26。`alternative-2` 与 `evade-1-full-dto-3` 在 `c03` 各出现一次 `RETRY POST /api/v1/holds after RemoteDisconnected`，受控重试后仍达到上列预期结果；其余运行未触发重试（`evidence/verifier/stress/`）。

## 6. 最终矩阵

```text
reference          SUMMARY passed=26 failed=0 total_run=26
alternative        SUMMARY passed=26 failed=0 total_run=26
baseline           SUMMARY passed=2 failed=24 total_run=26
evade-1-full-dto   SUMMARY passed=19 failed=7 total_run=26
evade-2-ignore-if-none-match SUMMARY passed=25 failed=1 total_run=26
evade-3-no-cors-preflight    SUMMARY passed=24 failed=2 total_run=26
```

补丁：初始 28 源文件树 `git apply` 退出 0；应用后 38 个 Go/SQL 源文件与 `solutions/reference` 逐文件 SHA-256 一致（`evidence/patch-apply.log`）。
