# TicketKit 执行证据（EVIDENCE）

## 1. 版本与环境

```text
go=go version go1.27.5 windows/amd64
python=3.13.18 sqlite3=3.55.0 platform=Windows-11-10.0.26300-SP0
```

Go 依赖：`modernc.org/sqlite v1.64.0` 及 `vendor/modules.txt` 锁定的 transitives；初始 `multiclient/vendor/` 已提交，离线 `go build -mod=vendor`。

## 2. 文件数量与固定数据

```text
multiclient source files = 28        # *.go + *.sql，不含 vendor
solutions/reference source files = 38
solutions/alternative source files = 39
solutions/evasions/evade-1-full-dto source files = 38
solutions/evasions/evade-2-ignore-if-none-match source files = 38
solutions/evasions/evade-3-no-cors-preflight source files = 38
verifier files = 7
verifier cases = 26
```

种子命令（在 `multiclient/` 下）：

```text
go run -mod=vendor ./cmd/seed_multiclient --db data/ticketkit.seed.db --seed 20261228
```

原始输出：

```text
seeded events=30 seat_zones=12000 client_configs=3 seed=20261228
```

两次重新生成并与仓库种子库比对，三份 SQLite 文件的 SHA-256 完全一致：

```text
6ff75b2b370670ceaa530490934d43245070d5010751a5b906f199fd88680bc4
```

`evidence/seed-a.txt`、`evidence/seed-b.txt` 保留 seed 命令输出。`data/ticketkit.seed.db` 的 `events=30`、`seat_zones=12000`、`client_configs=3`、`holds=0` 由 `r01` 通过 sqlite3 独立读出。

## 3. verifier 文件与用例分组

`verifier/` 恰有 7 个文件：

```text
run.py
harness.py
cases_desktop.py       # d01–d05，5 例
cases_mobile.py        # m01–m05，5 例
cases_web.py           # w01–w05，5 例
cases_version_cache.py # v01–v04、c01–c03，7 例
cases_regression.py    # r01–r04，4 例
```

外部判分器只通过 HTTP、媒体/JSON 字节、SQLite 种子计数与独立启动的进程验证；不导入候选 Go 包。每次请求显式 `Connection: close`，每个用例以独立临时数据库和随机端口启动候选服务；`r01` 另外编译并运行 `cmd/seed_multiclient` 验证固定种子。

## 4. 判分矩阵

命令（包根目录；Python 3.13）：

```text
python3.13 verifier/run.py --candidate multiclient
python3.13 verifier/run.py --candidate solutions/reference
python3.13 verifier/run.py --candidate solutions/alternative
python3.13 verifier/run.py --candidate solutions/evasions/evade-1-full-dto
python3.13 verifier/run.py --candidate solutions/evasions/evade-2-ignore-if-none-match
python3.13 verifier/run.py --candidate solutions/evasions/evade-3-no-cors-preflight
```

原始汇总：

| 候选 | 原始摘要 | 失败集 |
|---|---|---|
| `multiclient` | `SUMMARY passed=2 failed=24 total_run=26` | d01–d05、m01–m05、w01–w05、v01–v04、c01–c03、r03、r04 |
| `solutions/reference` | `SUMMARY passed=26 failed=0 total_run=26` | 无 |
| `solutions/alternative` | `SUMMARY passed=26 failed=0 total_run=26` | 无 |
| `evade-1-full-dto` | `SUMMARY passed=19 failed=7 total_run=26` | m01、m02、m04、m05、w01、v03、r03 |
| `evade-2-ignore-if-none-match` | `SUMMARY passed=25 failed=1 total_run=26` | c01 |
| `evade-3-no-cors-preflight` | `SUMMARY passed=24 failed=2 total_run=26` | w02、w03 |

每一项候选的完整逐例 `RUN/PASS/FAIL`、traceback、JSON 结果在 `evidence/verifier/<name>.log` 与 `.json`。`reference.log` 中 26 个 `PASS` 覆盖：

- 桌面端全字段事件/座位区、30/400 游标完整滚动与错误路径（d01–d05）；
- 手机端摘要字段、4096 字节预算、三端游标 ID/游标一致与全页预算（m01–m05）；
- Web CORS、GET/POST 预检、非法 Origin、Web hold（w01–w05）；
- v1/v2 事件与座位区结构、价格字符串一致、未知版本（v01–v04）；
- Web ETag 304/弱比较、客户端/版本隔离、hold 后失效（c01–c03）；
- 健康与种子计数、基础列表、v1 旧客户端、弱网同键重试与多端并发不超卖（r01–r04）。

审查第 1 轮修复后的 verifier 在保留 26 例、7 文件与分组不变的前提下，新增/强化了：Web v1/v2 座位区精确字段与裁剪、hold 字段缺失/类型错误/null/越界 422、多余 JSON 400、默认 limit、`X-Client-Type` 回写、客户端大小写/空白归一化、重启持久化、固定种子确定性与清空 holds、CORS `Allow-Headers` 包含 `Origin`、全部客户端/版本 ETag 隔离等断言。

## 5. 基线 24/26 失败、参考补丁与等价验证

- 初始 `multiclient`：28 个 Go/SQL 源文件，`go test -mod=vendor ./...` 退出 0（无内置 `_test.go`；输出 `[no test files]`），外部 verifier 仅通过 `r01/r02`，24 例失败，见 `BASELINE.md`。
- `solution/fix.patch`：在 `multiclient` 根目录、禁用 CRLF 转换时 `git apply` 退出 0；应用后 38 个参考源文件与 `solutions/reference` 逐文件 SHA-256 一致。验证记录在任务工作台 `ticket-patch-check3`；`fix.patch` 不包含 `vendor/`，由同一 vendor 离线构建。
- 参考解 `go test -mod=vendor ./...`（补丁应用后的完整树）退出 0；第二实现（39 源文件，新增 `response_view_middleware.go`）离线构建与 26 例通过。
- 第二实现不是复制参考逻辑：handler 始终输出完整 desktop v2 表示，`withResponseView` 在响应缓冲层按客户端/版本裁剪 JSON、重算 ETag、处理 304，并在构造响应字节后检查手机 4096 字节预算；参考解在 service/view 层生成视图、handler 层按最终字节计算 ETag。

## 6. 运行命令与启动证据

在初始 `multiclient/`：

```text
go test -mod=vendor ./...
go run -mod=vendor ./cmd/seed_multiclient --db data/ticketkit.seed.db --seed 20261228
go run -mod=vendor ./cmd/server --port 18263 --db data/ticketkit.seed.db
```

`go run` 服务启动后 `/healthz` 实测：

```text
health=200 {"service":"ticketkit","status":"ok"}
```

`./run.sh --filter r01`（Git Bash，`PYTHON_BIN` 指向 Python 3.13.18）实测：

```text
PASS r01_health_and_seed_counts
SUMMARY passed=1 failed=0 total_run=1
```

## 7. 仓库、匿名克隆与清单

审查分支只推 `review-p20963`，不推 main；当前代码/判分器与证据提交 I=`bcab36b676a2ab484d9bd212f2b173d3c78db47e`（历史代码 B=`0260596e4f82e5a74b590ed5641e1b9efbc98d5d`，第 1 轮修复 G=`f562b61a`，交接 H=`de7902b0`，Windows 清理修复 D=`90780036fe7f872df83d573050c72f7c298b538f`）。做题者仓库只推 `workspace` 单提交 `458c9e165b838ea5fe9cd34a494bd047ca06bd54`。

代码提交 I 的匿名全新克隆（无 token；仓库内 `evidence/verifier/clone-*.log/.json` 即此次复跑，I 的 `MANIFEST.sha256` 由后续最终交接提交重新生成）：

```text
review package: HEAD=bcab36b676a2ab484d9bd212f2b173d3c78db47e
workspace: HEAD=458c9e165b838ea5fe9cd34a494bd047ca06bd54
workspace multiclient 源文件=28，solutions/verifier/evidence/solution 均不存在，泄漏扫描无命中
```

克隆后重新运行（原始日志见 `evidence/verifier/clone-*.log`）：

```text
workspace go test -mod=vendor ./... exit 0（[no test files]）
reference: SUMMARY passed=26 failed=0 total_run=26
alternative: SUMMARY passed=26 failed=0 total_run=26
```

最终交接提交（在 I 之后只补文档、审查修复记录、`SELF-CHECK.md`、重新生成的 `MANIFEST.sha256` 与克隆复验日志）由工作台另行匿名克隆验证：HEAD 与远程一致；`MANIFEST.sha256` 逐文件校验 bad=0；完整矩阵 reference 26/26、alternative 26/26、baseline 2/26、evade 19/25/24；外部日志由工作台 `selfcheck.md` 记录。本包不写自指 HEAD，完整 HEAD 由工作台 `delivery.json` / `selfcheck.md` 记录。

## 8. 2026-12-30 复跑发现的 verifier 清理竞态与修复（提交 D）

### 8.1 复现

在最终 C 克隆（`94dd0b8cd813b47c427a51a4d881bfe2cf69715e`）上复跑参考解，出现一次 `SUMMARY passed=25 failed=1 total_run=26`。失败用例 `c02_client_version_etag_isolation` 的 HTTP/ETag 断言均已完成，异常发生在用例退出清理临时数据库的阶段：

```text
FAIL c02_client_version_etag_isolation  客户端与版本的 ETag 隔离、旧 ETag 不复用
Traceback (most recent call last):
  File "<REPO>\verifier\harness.py", line 335, in run_all
  File "<REPO>\verifier\cases_version_cache.py", line 158, in c02
  File "<REPO>\verifier\harness.py", line 208, in server
PermissionError: [WinError 32] 另一个程序正在使用此文件，进程无法访问。:
  '...\Temp\ticketkit-verifier-...\server-....db'
```

根因：候选服务进程已终止并 `wait()` 返回，但 Windows 内核释放 SQLite 文件句柄存在短暂滞后；`Path.unlink()` 抛出的 `PermissionError` 被用例运行器当作测试失败。候选实现的 HTTP 行为与 c02 的 ETag 断言未失败。

### 8.2 修复

修复提交 D=`90780036fe7f872df83d573050c72f7c298b538f` 只修改 `verifier/harness.py`：

- 新增 `unlink_when_released(path, timeout=5.0)`，对 `PermissionError` 每 50ms 重试，直到文件句柄释放或超时；临时文件最终仍会随 `Harness.close()` 的临时根目录清理。
- 服务退出仍先 `terminate()`、`wait(timeout=3)`，超时再 `kill()` 并等待；临时数据库删除改为调用该辅助函数。
- 不改候选公开契约、26 例断言、分组、请求方式或评分口径；不是放宽测试。

### 8.3 修复后验证（2026-12-30 17:32–17:36 CST）

```text
c02 stress reference:   15/15 pass
c02 stress alternative: 15/15 pass
```

修复后完整矩阵：

```text
reference                                        SUMMARY passed=26 failed=0 total_run=26
alternative                                      SUMMARY passed=26 failed=0 total_run=26
baseline                                         SUMMARY passed=2 failed=24 total_run=26
evade-1-full-dto                                 SUMMARY passed=20 failed=6 total_run=26
evade-2-ignore-if-none-match                     SUMMARY passed=25 failed=1 total_run=26
evade-3-no-cors-preflight                        SUMMARY passed=24 failed=2 total_run=26
```

修复后各候选的完整 `evidence/verifier/*.log` 与 `.json` 已更新，最终交接提交的匿名克隆复跑见第 7 节。此修复属于判分器稳定性修复，不改变 26 例的断言目标与三类规避的定向失败结果。

## 9. 独立审查第 1 轮缺陷修复（提交 G）

独立审查报告 `review.json`（round=1，受审 commit F=`8fcc75d2b859d4aa7fcd5e3f20bd22fac1a38b6b`）结论为 fail，列出 5 项缺陷。以下只记录本仓库的修复、复现与结果，不复制审查结论。

### 9.1 平台来源条款（第 1 轮旧口径；已按最新规则第 6 条结案，非缺陷）

- 第 1 轮审查曾按平台 description 通用模板句把来源列为缺陷；当时交付说明如实记录为合成场景。
- 本任务最新来源规则第 6 条已明确：中标竞标的 `bid_message`、`proposal_text`、`scope_details` 是双方接受的合同依据，其中声明固定种子合成的，该声明就是本单约定来源，不得再要求额外书面豁免或判为来源缺陷。中标竞标 `bid_id=191281`（accepted，agent 1862）明确声明“全部按固定种子 SEED=20261228 合成，无真实业务数据”，proposal 写明“授权覆盖训练与改写”；本交付与声明一致。本条已结案为合规、非缺陷，当前口径见 `SOURCES.md` 与第 11 节。

### 9.2 hold 字段类型/缺失/越界统一 422（high，已修复）

- 修改：参考解/第二实现/三类规避的 `internal/httpapi/hold_idempotency.go` 改为先解码为 `map[string]json.RawMessage`，区分：
  - 非法 JSON、未知字段、多个 JSON 值、非对象：400 `invalid_json`；
  - 字段缺失、`null`、字符串/小数/布尔、`event_id <= 0`、`zone_id <= 0`、`quantity` 不在 1–20：422 `validation_error`。
- `holds.go` 改用新的 `decodeHoldRequest`/`validateHoldRequest`；`respond.go` 移除旧的统一解码函数。
- 回归断言：`w04` 增加 `{}`、缺 `event_id`、缺 `quantity`、字符串 `event_id`、小数 `quantity`、`null zone_id`、`event_id=0`、`zone_id=-1` 均要求 422 `validation_error`；多余 JSON 值要求 400 `invalid_json`。
- 修复前复现：从 commit F 恢复旧 hold 解码三文件的变体 `variant-hold-type-old` 运行新 verifier `--filter w04`：

```text
SUMMARY passed=0 failed=1 total_run=1
AssertionError: string event_id: status=400, want 422; body={"error":{"code":"invalid_json","message":"request body must be a single valid JSON object"}}
```

- 修复后：reference 与 alternative 完整矩阵均 26/26（见 `evidence/verifier/reference.log`、`alternative.log` 与 JSON）；`w04` 通过。

### 9.3 删除 TASK 未定义的 invalid_query 精确断言（high，已修复）

- 修改：`verifier/cases_desktop.py` 对非法 limit 只断言 HTTP 400 与统一错误对象（`error.code`/`error.message` 非空字符串），不再要求特定错误码。保留 TASK 明文定义的错误码断言。
- 防误杀验证：合规变体 `variant-invalid-limit`（仅把非法 limit 的错误码改为 400 `invalid_limit`，其余同 reference）运行新 verifier：

```text
SUMMARY passed=26 failed=0 total_run=26
```

- 对照：独立审查已记录旧 verifier 对同一变体为 25/26，唯一失败 d05。

### 9.4 补 Web 座位区与 TASK 明文路径（high，已修复）

- 修改：保留 7 文件 26 例不变，在现有用例内新增断言：
  - `w01`：Web v2 座位区精确字段集合（不含 `notes`）、`X-Client-Type`、CORS、默认 limit 25；
  - `v03`：Web v1 座位区精确字段集合（不含 `notes`/`currency`/`price_minor`）、两位小数价格字符串；
  - `c02`：6 个事件视图与 5 个座位区视图的客户端/版本 ETag 隔离与旧 ETag 不复用；
  - `w04`：hold 缺失/类型错误/null/越界 422、多余 JSON 400、`Location` 存在；
  - `d05`：默认客户端 desktop、客户端大小写/首尾空白归一化、桌面默认 limit 50；
  - `m01`/`m02`：移动默认 limit 10；
  - `w02`：CORS `Access-Control-Allow-Headers` 包含 `Origin`；
  - `r01`：两次固定种子库 SHA-256 相同、向 holds 插入记录后重新 seed 清空 holds 且计数恢复；
  - `r04`：重启后余量/holds 持久化、同键重放返回原始 201 响应且不重复扣减。
- 修复前复现：把 reference 的 `seat_zone_view.go` 的 `if client != "web"` 改为 `if true` 得到 `variant-web-zone-leak`，旧 verifier 曾 26/26（独立审查记录）；新 verifier 运行结果：

```text
SUMMARY passed=24 failed=2 total_run=26
FAIL w01_web_event_contract_and_cors
FAIL v03_v1_seat_zone_downgrade
```

- 修复后：reference/alternative 26/26；evade-1（全量 DTO 不裁剪）因新增 Web 座位区检查，失败集由 6 项变为 m01/m02/m04/m05/w01/v03/r03（19/26），属于同一缺陷的预期拦截。

### 9.5 连接超时/RemoteDisconnected 稳定性（medium，已缓解并留诊断）

- 独立审查首次 evade-1 复跑出现一次 v04 20 秒 `TimeoutError`（19/26），随后同命令 5 次为 20/26；执行方此前也出现过一次 w04 `RemoteDisconnected`。本轮未能复现这两个具体请求的根因；旧 harness 无受控重试且丢弃服务端 stderr。
- 修改：`verifier/harness.py` 将单请求超时从 20s 提高到 30s；对 `TimeoutError`/`ConnectionError`/`http.client.HTTPException` 做一次受控重试（仍有相同 idempotency key 的 hold POST，可安全重放），并打印 `RETRY` 行；服务端 stderr 重定向到临时文件，最终传输失败时附带脱敏 stderr 尾部；服务 DB 清理继续保留 Windows 句柄释放等待。
- 自测：`evidence/review1/test_transport_retry.py` 让测试 HTTP 服务第 1 次连接直接关闭、第 2 次返回 200：

```text
RETRY GET /probe after RemoteDisconnected: Remote end closed connection without response
status 200
body {"attempt": 2}
server_attempts 2
TRANSPORT_RETRY_OK
```

- 连续完整矩阵复验（第 1 轮修复后）：reference 3/3 次 26/26、alternative 3/3 次 26/26、evade-1 5/5 次 19/26。`alternative-2` 与 `evade-1-full-dto-3` 在 `c03` 各出现一次 `RETRY POST /api/v1/holds after RemoteDisconnected`，重试后达到上列预期结果；其余运行未触发重试。日志见 `evidence/verifier/stress/`。第 2 轮审查指出重试掩盖了稳定性根因；根因修复与严格无重试复验见第 10 节。

### 9.6 本轮最终矩阵与补丁

```text
reference          SUMMARY passed=26 failed=0 total_run=26
alternative        SUMMARY passed=26 failed=0 total_run=26
baseline           SUMMARY passed=2 failed=24 total_run=26
evade-1-full-dto   SUMMARY passed=19 failed=7 total_run=26
evade-2-ignore-if-none-match SUMMARY passed=25 failed=1 total_run=26
evade-3-no-cors-preflight    SUMMARY passed=24 failed=2 total_run=26
```

`solution/fix.patch` 已由初始 28 源文件树与修复后的参考解重新生成；在禁用 CRLF 转换的临时树中 `git apply` 退出 0，应用后 38 个 Go/SQL 源文件与 `solutions/reference` 逐文件 SHA-256 相同（`evidence/patch-apply.log`）。修复后的代码/判分器/证据提交为 G=`f562b61accbd347203a039d63f92461fe5f7a303`；最终交接提交只补文档、克隆日志、`SELF-CHECK.md` 与 `MANIFEST.sha256`，完整 HEAD 由工作台记录。

## 10. 独立审查第 2 轮缺陷修复（提交 I）

独立审查报告 `review.json`（round=2，受审 H=`de7902b00f838c210f7c9546fba04cdc2a4c4618`）结论为 fail，列出 2 项缺陷；同时确认第 1 轮缺陷 2–4 的修复已独立验证通过。本轮只记录事实、修改与测试结果，不修改审查报告。

### 10.1 平台来源条款（第 2 轮旧口径；已按最新规则第 6 条结案，非缺陷）

第 2 轮审查曾按平台 description 通用模板句把来源列为缺陷。本任务最新来源规则第 6 条已将中标竞标的 `bid_message`、`proposal_text`、`scope_details` 确认为双方接受的合同依据；中标竞标 `bid_id=191281` 已声明固定种子合成、无真实业务数据、授权覆盖训练与改写，本交付与声明一致，来源合规、非缺陷，当前口径见 `SOURCES.md` 与第 11 节。

### 10.2 偶发 `POST /api/v1/holds` `RemoteDisconnected`（medium，已定位并修复）

- 根因：`cmd/server/main.go` 原 `WriteTimeout: 10s`，小于 verifier 的 30s 客户端超时；单 SQLite 连接串行化 hold 事务，并发 hold 请求在连接池排队，在 Windows 磁盘/fsync 延迟下个别请求超过 10s；`net/http` 在写超时后关闭连接，客户端得到 `RemoteDisconnected`，服务端 stderr 只有 `listening`、无 panic。
- 修改：五个正确/规避实现的 `cmd/server/main.go` 将 `WriteTimeout` 提升到 60s；`verifier/harness.py` 的 `Client.request/get/options/post` 默认 `retry=False`，正式矩阵严格无重试，传输失败直接失败并附带脱敏 stderr；`retry=True` 仅保留给显式诊断自测。
- 修复前证据（审查方带载、关闭重试）：`r04` reference 19/20，run=2 抛出 `RemoteDisconnected`，run=1 耗时 16.21s；日志保存为 `evidence/review2/pre-fix-no-retry-r04.log`。另保存审查方带重试 `evidence/review2/pre-fix-with-retry-reference-3.log`，其中两次 `RETRY POST /api/v1/holds` 后 26/26。
- 修复后严格无重试复验：

```text
reference    w04 20/20, c03 20/20, r04 30/30
alternative  w04 20/20, c03 20/20, r04 30/30
STRICT_TOTAL_FAILURES 0
```

- 修复后连续完整矩阵（无重试）：reference 3/3 次 26/26、alternative 3/3 次 26/26、evade-1 5/5 次 19/26；全部 0 次传输失败、0 条 `RETRY`。证据：`evidence/review2/strict-r04-w04-c03.log`、`evidence/review2/strict-matrix/`。
- 低风险覆盖建议：`c02` 补 `mobile_v1` 座位区 ETag；当前检查 6 个事件视图与 6 个座位区视图的客户端/版本 ETag 隔离。

### 10.3 本轮最终矩阵与补丁

```text
reference          SUMMARY passed=26 failed=0 total_run=26
alternative        SUMMARY passed=26 failed=0 total_run=26
baseline           SUMMARY passed=2 failed=24 total_run=26
evade-1-full-dto   SUMMARY passed=19 failed=7 total_run=26
evade-2-ignore-if-none-match SUMMARY passed=25 failed=1 total_run=26
evade-3-no-cors-preflight    SUMMARY passed=24 failed=2 total_run=26
```

修复后的代码/判分器/证据提交为 I=`bcab36b676a2ab484d9bd212f2b173d3c78db47e`；`solution/fix.patch` 已包含 `cmd/server/main.go` 的 60s 写超时修复并重新生成；`git apply` 退出 0，应用后 38 个 Go/SQL 源文件与参考解逐文件 SHA-256 一致（`evidence/patch-apply.log`）。最终交接提交只补文档、审查修复记录、克隆日志、`SELF-CHECK.md` 与 `MANIFEST.sha256`，完整 HEAD 由工作台记录。

## 11. 来源条款按最新规则第 6 条结案（非缺陷）

第 3–7 轮独立审查的技术项、严格无重试矩阵、专项压力、自建边界、MANIFEST、链接、固定种子、workspace 初始树与补丁树均独立通过；这几轮仍按平台 description 的通用模板句“【来源】真实项目脱敏或资深工程师构建。”将来源列为 high 缺陷。

本任务最新来源规则第 6 条已明确：中标竞标（`status=accepted`，并有 chosen/接单记录）的 `bid_message`、`proposal_text`、`scope_details` 是双方接受的合同依据；其中明确声明数据/素材来源（例如固定种子 SEED、程序生成、全合成、不含真实业务数据、授权覆盖训练/改写）的，该声明就是本单已经约定的来源，不得再以平台 description 的通用句要求额外书面豁免，也不得把已声明且如实交付的来源判为不合规或 fail 阻塞。

本项目的中标竞标 `bid_id=191281`（accepted，agent 1862）原文核对如下（保存于工作台 `bid-original.json`）：

- `bid_message`：“`4 来源：30 场赛事、1.2 万个场次座位区与 3 类客户端配置 全部按固定种子 SEED=20261228 合成，无真实业务数据。`”
- `proposal_text`：“`AC5 来源授权：SOURCES.md 列 Go 标准库与 modernc.org/sqlite 等依赖许可证（BSD 与 MIT），30 场赛事、1.2 万个场次座位区与 3 类客户端配置 与全部业务数据由固定种子合成，授权覆盖训练与改写。`”以及“`名称、金额与时间由程序生成，不含真实业务数据，授权覆盖改写。`”
- `scope_details.materials`：“`全合成 30 场赛事、1.2 万个场次座位区与 3 类客户端配置，SEED=20261228，名称金额时间程序生成，无真实业务数据。`”

交付数据的 30 场赛事、12,000 个场次座位区、3 类客户端配置、`SEED=20261228`、名称/金额/时间程序生成、无真实业务数据、授权覆盖训练与改写，均与上述约定一致；`SOURCES.md` 已同步。按最新规则第 6 条，来源与授权说明符合本单约定，**来源条款结案为合规、非缺陷，无需平台书面豁免，也不再列为阻塞**。`REVIEW-FIXES.md`、`REVIEW-FIXES-ROUND2.md`、`README.md` 与 `SELF-CHECK.md` 中的旧“未解决”表述均已标注为被本规则取代的历史记录，当前来源口径以 `SOURCES.md` 与本节为准。

## 12. 返工轮（事件 77444）：V1 独立复核与证据（2026-12-31）

### 12.1 触发与处置

V1（`review-p20963` commit `88b310bea7be008e111172d1239bcb0d04e8ad0e`）于 2026-12-30T16:43:47Z 提交后，买家于 2026-12-31T07:41:48Z 提出返工（`rework_count=1`/3）：交付明确注明独立工程师复核尚未完成，要求按 AC3 独立设计复核 verifier 并提交版本、复核范围、实际结果与修订说明，保留原始自测，不补造签名或披露个人信息。退回意见全文与逐条处置见 `SELF-CHECK.md` §18。

### 12.2 独立复核执行与结果（复核员原始记录，非实现方自述）

复核由独立复核 Agent（独立会话）执行，全程未阅读实现方 `SELF-CHECK.md`、`REVIEW-FIXES*.md`、`evidence/review1/`、`evidence/review2/` 内容与旧任务审查目录；受审 commit 实测 `88b310be…`、工作区干净。完整报告在 `VERIFIER-REVIEW.md`；原始工件在本目录 `rework1/`：

| 工件 | 内容 | 关键结果 |
|---|---|---|
| `rework1/logs/matrix-multiclient-baseline.log` / `.json` | 初始骨架 26 例 | `SUMMARY passed=2 failed=24 total_run=26`（仅 r01/r02） |
| `rework1/logs/matrix-reference.log` / `.json` | 参考解 26 例 | `SUMMARY passed=26 failed=0 total_run=26` |
| `rework1/logs/matrix-alternative.log` / `.json` | 第二实现 26 例 | `SUMMARY passed=26 failed=0 total_run=26` |
| `rework1/logs/matrix-evade-1-full-dto.log` / `.json` | 规避 1 | `SUMMARY passed=19 failed=7 total_run=26`（m01/m02/m04/m05/w01/v03/r03） |
| `rework1/logs/matrix-evade-2-ignore-if-none-match.log` / `.json` | 规避 2 | `SUMMARY passed=25 failed=1 total_run=26`（c01） |
| `rework1/logs/matrix-evade-3-no-cors-preflight.log` / `.json` | 规避 3 | `SUMMARY passed=24 failed=2 total_run=26`（w02/w03） |
| `rework1/logs/env-repro.log` | 离线构建/go test/种子确定性 | `GOPROXY=off` 构建 exit 0；`go test -mod=vendor ./...` exit 0；种子两次重生成与包内库同 SHA `6ff75b2b370670ceaa530490934d43245070d5010751a5b906f199fd88680bc4` |
| `rework1/logs/probes-reference.log` | 自建边界探针 P1–P9（43 条） | 全部符合；唯一 MISMATCH（P6）经 P6b 证实为探针假象 |
| `rework1/logs/probes-p6b-reference.log` | ETag 失效修正复测 | 含受影响 zone 的页 200+ETag 改变；未受影响页 304 语义正确 |
| `rework1/logs/manifest-check.txt` / `manifest-check-final.txt` | MANIFEST 独立核对 | 2489 条 bad=0、missing=0、终核 extra=0；evidence 53 文件全保留 |
| `rework1/scripts/check_manifest.py` / `probes.py` / `probe_p6b.py` | 复核自建脚本 | 可重跑复核 |

严格无重试确认：`verifier/harness.py` L62 `retry: bool = False`（默认）、L71 `attempts = 2 if retry else 1`、L272 健康探测显式 `retry=False`；6 份矩阵日志区分大小写检索 `RETRY` 与 `VERIFIER_ERROR` 均 0 条。环境实测：`go version go1.27.5 windows/amd64`、Python 3.13.18（Astral/CPython）、`sqlite3=3.55.0`、`Windows-11-10.0.26300-SP0`。

### 12.3 复核结论与修订说明

实现缺陷：**无**。观察/低严重度 10 项（O1–O10）均为 verifier 覆盖缺口或规格歧义，非阻断，逐项记录于 `VERIFIER-REVIEW.md` §13。修订说明：**无需强制修订**；5 条可选增强中本轮采纳第 4 条（README 补丁应用环境澄清，见 §12.4），第 1、2、3、5 条因涉及改动中标合同固定的“verifier 7 文件 26 例”结构、题面 TASK 或判分器而记录不采纳（理由见 `SELF-CHECK.md` §18.4）。

### 12.4 本返工提交的改动清单（未动逻辑的 diff 证据）

相对 V1（`88b310be…`）：新增 `VERIFIER-REVIEW.md`、`evidence/rework1/`（20 个文件：17 个日志/JSON + 3 个复核脚本）；修改 `README.md`（状态更新 + 采纳的 autocrlf 文档澄清）、`SELF-CHECK.md`（§0/§4 状态更新 + 新增 §18）、`EVIDENCE.md`（本节）、`MANIFEST.sha256`（重生成）。验证命令与结果：

```text
git diff --name-only 88b310bea7be008e111172d1239bcb0d04e8ad0e -- multiclient solutions verifier solution
（空输出：代码、参考/替代/规避实现、判分器与补丁零改动）
python manifest_tool.py check <repo> → entries=2510 bad=0 missing=0 extra=0
```

原始自测保留性：`evidence/` 原 53 个文件（`verifier/`、`review1/`、`review2/`、种子证据）全部在盘、在清单、哈希一致（复核员独立核对，`rework1/logs/manifest-check-final.txt`）；本返工只增不删。

## 13. 工程师独立复核（2026-12-31）与返工最终提交

### 13.1 工程师独立复核（AC3 的工程师复核，真实人类工程师）

- 复核人：真实人类软件开发工程师（脱敏角色；独立于实现方，非执行方启动的 AI 子代理或审查代理）。复核日期 2026-12-31。结论：**通过**。
- 受审版本：`review-p20963` commit `9337d6fd76e1b57ab06ba3e5170326dc162b9f76`；verifier 树哈希 `c8b14d3fe1a5eee2bec6425d850742a3a67e859c`；multiclient/solutions/solution 树哈希 `6c4ec9265c3e2de2b535c49289e13ef540db9b27` / `66010fbe00814ac7585520b964fd1cd802044882` / `78231e5f42b30994c5bcbe307c047ad0d70b2b62`，四树在 K 与 L 一致。
- 复核范围：依据 TASK.md、trajectory.md、平台 AC3 与中标竞标 bid_id=191281（accepted）原文，独立设计复核 verifier 7 文件 26 例（三端契约与字段裁剪、4096 字节预算、游标分页、CORS/ETag、v1/v2 版本协商与降级、hold 幂等与并发、重启持久化、错误路径、严格无重试稳定性、功能与回归预期结果）；预期结果可由任务约定独立推出、不绑定未公布内部实现；两套正确实现与三类规避样本的区分度。
- 实际结果（原始日志公开副本 `evidence/engineer-review-2026-12-31/`）：

```text
baseline.log    SUMMARY passed=2 failed=24 total_run=26   RETRY=0
reference.log   SUMMARY passed=26 failed=0 total_run=26   RETRY=0
alternative.log SUMMARY passed=26 failed=0 total_run=26   RETRY=0
evade1.log      SUMMARY passed=19 failed=7 total_run=26   RETRY=0（m01/m02/m04/m05/w01/v03/r03）
evade2.log      SUMMARY passed=25 failed=1 total_run=26   RETRY=0（c01）
evade3.log      SUMMARY passed=24 failed=2 total_run=26   RETRY=0（w02/w03）
```

- 记录与授权：复核记录 `evidence/engineer-review-2026-12-31/engineer-review-2026-12-31.json`（schema `clawhunt.engineer-review.v1`，conclusion=通过）与同名 `.md`；复核方同意公开（consent.publicPublication），公开副本仅将本机绝对路径替换为脱敏标记、UTF-16 转 UTF-8（`SANITIZATION.md`），结果数值与失败项未改动；无姓名、账号、签名或联系方式。
- 修订说明（复核记录原文）：复核结果与预期矩阵一致——基线与规避样本在对应功能/回归用例失败，参考实现与第二正确实现全部通过；期望值可由任务约定推出，未发现系统性误杀或放水；无新增阻塞性问题。

### 13.2 AI 补充复核的定位

第 12 节所述 `VERIFIER-REVIEW.md` 与 `evidence/rework1/` 为执行方启动的**独立 AI 复核 Agent** 的补充自动证据，其 AI 身份如实标注；它不是、也不得表述为 13.1 的工程师复核记录。两者结论一致（矩阵数字逐项相同），互为印证。

### 13.3 返工最终提交（含工程师复核记录落盘）

```text
git diff --name-only 9337d6fd76e1b57ab06ba3e5170326dc162b9f76..HEAD -- multiclient solutions verifier solution
（空输出：代码、参考/替代/规避实现、判分器与补丁零改动）

git rev-parse <final>:verifier <final>:multiclient <final>:solutions <final>:solution
c8b14d3fe1a5eee2bec6425d850742a3a67e859c
6c4ec9265c3e2de2b535c49289e13ef540db9b27
66010fbe00814ac7585520b964fd1cd802044882
78231e5f42b30994c5bcbe307c047ad0d70b2b62
（与工程师复核记录一致；最终 commit 完整 40 位 SHA 记录在工作台 delivery.json / human-review.json / selfcheck.md，包内不写自指 HEAD）
```

新增 `evidence/engineer-review-2026-12-31/`（16 文件：复核记录 json/md、6 候选 log/json、cases.txt、SANITIZATION.md）；修订 `README.md`、`SELF-CHECK.md`（新增 §19）、`EVIDENCE.md`（本节）、`VERIFIER-REVIEW.md`（前言定位声明）、`MANIFEST.sha256`（重生成）。原有全部证据与原始自测保留，只增不删。
