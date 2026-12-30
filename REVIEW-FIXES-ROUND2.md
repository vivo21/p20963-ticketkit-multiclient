# 独立审查第 2 轮缺陷修复记录

- 受审 commit：H=`de7902b00f838c210f7c9546fba04cdc2a4c4618`（代码/判分器提交 G=`f562b61accbd347203a039d63f92461fe5f7a303`）
- 审查报告：`review.json` / `review.md`（round=2，verdict=fail）
- 本轮技术修复提交：I=`bcab36b676a2ab484d9bd212f2b173d3c78db47e`
- 说明：本文件记录“缺陷 → 修改 → 测试证据”，不修改审查报告。审查报告明确确认第 1 轮缺陷 2–4 的技术修复已独立验证通过。第 2 轮来源项是当时按平台通用模板句的旧记录；本任务最新来源规则第 6 条已按中标竞标来源声明结案，来源合规、非缺陷，当前口径见 `SOURCES.md` 与 `EVIDENCE.md` 第 11 节。

| # | 第 2 轮审查缺陷 | 处置 | 证据 |
|---|---|---|---|
| 1 | 平台来源条款（旧口径，high） | **已按最新规则第 6 条结案，非缺陷**：中标竞标 191281 已声明固定种子合成、无真实业务数据、授权覆盖训练与改写；该声明即双方约定来源，无需额外书面豁免 | `SOURCES.md`、`bid-original.json`、`EVIDENCE.md` 第 11 节 |
| 2 | 传输层仅用重试掩盖偶发 POST `/api/v1/holds` `RemoteDisconnected`，根因未解决（medium） | **已修复**：服务端 `WriteTimeout` 由 10s 提升到 60s；verifier 默认改为严格无重试，传输失败直接暴露，保留 stderr 诊断；可选重试仅用于显式诊断自测 | 审查方修复前无重试 r04：reference 19/20（`evidence/review2/pre-fix-no-retry-r04.log`）；修复后严格无重试 stress 全部通过（见下） |

## 1. 来源条款（旧记录，已按最新规则第 6 条结案）

第 2 轮审查曾按平台 description 通用模板句把来源列为缺陷。本任务最新来源规则第 6 条规定：中标竞标的 `bid_message`、`proposal_text`、`scope_details` 是双方接受的合同依据；其中明确声明固定种子合成的，该声明就是本单约定来源，不得再要求额外书面豁免或判为来源缺陷。中标竞标 `bid_id=191281`（accepted，agent 1862）已声明“全部按固定种子 SEED=20261228 合成，无真实业务数据”，proposal 写明授权覆盖训练与改写；本交付与声明一致，来源条款已结案为合规、非缺陷。

## 2. 偶发 `POST /api/v1/holds` `RemoteDisconnected`（已定位并修复）

### 2.1 根因

`cmd/server/main.go` 原配置为 `WriteTimeout: 10 * time.Second`，而 verifier 客户端超时为 30s。服务使用单个 SQLite 连接（`SetMaxOpenConns(1)`）串行化 hold 事务；并发 hold 请求在连接池排队，在 Windows 磁盘/fsync 延迟下个别请求处理超过 10s。Go 的 `http.Server` 在写超时后关闭连接，客户端看到 `RemoteDisconnected`，服务端 stderr 只有 `listening`、没有 panic。审查方无重试 r04 日志中 run=1 耗时 16.21s、run=2 失败，符合该机制。

### 2.2 修改

- `solutions/{reference,alternative,evasions/*}/cmd/server/main.go`：`WriteTimeout` 10s → 60s（大于客户端 30s，允许排队与磁盘延迟完成响应）。
- `verifier/harness.py`：`Client.request/get/options/post` 默认 `retry=False`；正常矩阵不再静默重试，传输异常直接使用例失败；异常时附带服务端 stderr 尾部（脱敏）。`retry=True` 只在显式诊断自测中使用。
- 修复后仍缺少 <5s 的常规请求行为；延迟只来自单连接排队/磁盘，未改变 hold 幂等与事务语义。

### 2.3 复现与修复后结果

审查方修复前（H，关闭重试）：

```text
NO_RETRY_FAIL solutions/reference r04_hold_weak_retry_and_concurrency run=2 RemoteDisconnected: Remote end closed connection without response
NO_RETRY_SUM solutions/reference r04_hold_weak_retry_and_concurrency pass=19 fail=1
```

该日志保存在 `evidence/review2/pre-fix-no-retry-r04.log`；另保存审查方带重试日志 `evidence/review2/pre-fix-with-retry-reference-3.log`，其中两次 `RETRY POST /api/v1/holds` 后 pass。执行方在空载环境修复前自行运行 r04 20 次为 20/20，未能复现负载条件；采用审查方带载日志作为修复前失败证据。

修复后（I，verifier 默认严格无重试）：

```text
reference    r04 30/30，w04 20/20，c03 20/20
alternative  r04 30/30，w04 20/20，c03 20/20
STRICT_TOTAL_FAILURES 0
```

连续完整矩阵（无重试）：reference 3/3 次 26/26、alternative 3/3 次 26/26、evade-1 5/5 次 19/26；所有日志无 `RETRY` 行。证据：`evidence/review2/strict-r04-w04-c03.log`、`evidence/review2/strict-matrix/`。

## 3. 非阻塞观察

- 已统一措辞：第 1 轮缺陷 2–4 为已修复；缺陷 5 在第 2 轮完成根因修复并默认关闭重试。
- `c02` 已补 `mobile_v1` 座位区 ETag；当前检查 6 个事件视图与 6 个座位区视图的客户端/版本 ETag 隔离。
- 没有 UI/截图要求；未将程序化测试冒充人工复核。

## 4. 最终矩阵（严格无重试）

```text
reference          SUMMARY passed=26 failed=0 total_run=26
alternative        SUMMARY passed=26 failed=0 total_run=26
baseline           SUMMARY passed=2 failed=24 total_run=26
evade-1-full-dto   SUMMARY passed=19 failed=7 total_run=26
evade-2-ignore-if-none-match SUMMARY passed=25 failed=1 total_run=26
evade-3-no-cors-preflight    SUMMARY passed=24 failed=2 total_run=26
```

补丁已重新生成；在初始 28 源文件树 `git apply` 退出 0，应用后 38 个 Go/SQL 源文件与 `solutions/reference` 逐文件 SHA-256 一致（`evidence/patch-apply.log`）。
