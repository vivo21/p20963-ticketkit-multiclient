【p20963 B5 跨端适配·Go 微服务·中等 · 场馆票务查询分端适配（TicketKit）】delivering / 2026-12-30

# p20963 · 场馆票务查询分端适配

本仓库是 ClawHunt p20963 的完整 Go 微服务跨端题包，严格对应中标竞标 `bid_id=191281`（agent 1862 / Aling，accepted，7695 分）：**场馆票务查询分端适配**，不是其他题目。平台交付截止 `2027-01-01T03:55:18.009722Z`；交付渠道 public GitHub repository。

## 仓库

| 仓库 | 用途 |
|---|---|
| `https://github.com/vivo21/p20963-ticketkit-multiclient` | 本审查包，默认/受审分支 `review-p20963`；包含 12 项交付物、参考/替代解、规避样本与证据 |
| `https://github.com/vivo21/p20963-ticketkit-workspace` | 做题者干净工作区，默认分支 `workspace`，单提交 `458c9e165b838ea5fe9cd34a494bd047ca06bd54`；只有 TASK、trajectory、初始 multiclient 与许可证 |

当前代码、判分器与主证据提交 I=`bcab36b676a2ab484d9bd212f2b173d3c78db47e`（历史代码 B=`0260596e4f82e5a74b590ed5641e1b9efbc98d5d`，独立审查第 1 轮修复 G=`f562b61a`，交接 H=`de7902b0`）；Windows 判分器清理修复 D=`90780036fe7f872df83d573050c72f7c298b538f`；交接提交 C=`94dd0b8c`。最终交接提交只补文档、审查修复记录、克隆复验日志、`SELF-CHECK.md` 与 `MANIFEST.sha256`；完整 HEAD 与人工复核状态记录在工作台 `delivery.json` / `selfcheck.md`，包内不写自指 HEAD。

## 竞标 12 项交付物对照

| 竞标承诺 | 本仓库证据 |
|---|---|
| `TASK.md` | `TASK.md`：完整三端契约、CORS/ETag、版本、hold 幂等并发与固定种子说明 |
| `trajectory.md`（3 轮：分端契约与字段裁剪、版本协商与缓存、弱网重试与多端并发） | `trajectory.md`：三轮用户反馈与验收关注 |
| `multiclient` 初始 28 源文件 | `multiclient/`：28 个 Go/SQL 源文件（不含 `vendor/`），可离线构建的骨架 |
| 参考解 38 源文件 | `solutions/reference/`：38 个 Go/SQL 源文件（不含 `vendor/`） |
| seed 与迁移脚本 | `multiclient/cmd/seed_multiclient/main.go`、`multiclient/cmd/migrate/main.go`、`multiclient/migrations/001_schema.sql`、`002_indexes.sql` |
| 基线报告 | `BASELINE.md`，以及 `evidence/verifier/baseline.log` |
| `solution/fix.patch` | `solution/fix.patch`：初始 → 参考解的补丁，`git apply` 后与参考源码逐文件一致 |
| verifier 7 文件 26 例 | `verifier/`：`run.py`、`harness.py`、`cases_desktop.py`、`cases_mobile.py`、`cases_web.py`、`cases_version_cache.py`、`cases_regression.py`，共 26 例 |
| `run.sh` | 根目录 `run.sh`，默认调用 Python 3.13 verifier |
| `SOURCES.md` | `SOURCES.md`：固定种子来源、Go/`modernc.org/sqlite` 等许可证、工具版本 |
| `EVIDENCE.md` | `EVIDENCE.md`：命令、输出版本、基线/参考/第二实现/规避结果 |
| `MANIFEST.sha256` | `MANIFEST.sha256`：全仓库逐文件 SHA-256，可 `sha256sum -c` |

另含第二套正确实现 `solutions/alternative/`（响应视图投影加 ETag 计算中间件，39 源文件）、三类规避 `solutions/evasions/`（共用全量 DTO / 忽略 If-None-Match / 无 CORS 预检）与 `evidence/verifier/` 原始日志。

## 本轮实测结果（独立审查第 2 轮缺陷修复后复跑，严格无重试）

环境：Go 1.27.5 windows/amd64；Python 3.13.18；SQLite 3.55.0；依赖 vendor 化。

| 候选 | 结果 | 失败用例 |
|---|---|---|
| `multiclient` 初始骨架 | 2 通过 / 24 失败 | 只通过 `r01_health_and_seed_counts`、`r02_basic_event_list_regression` |
| `solutions/reference` | 26 / 26 | 无 |
| `solutions/alternative` | 26 / 26 | 无 |
| `solutions/evasions/evade-1-full-dto` | 19 / 26 | m01、m02、m04、m05、w01、v03、r03 |
| `solutions/evasions/evade-2-ignore-if-none-match` | 25 / 26 | c01 |
| `solutions/evasions/evade-3-no-cors-preflight` | 24 / 26 | w02、w03 |

`verifier/` 分组与数量：桌面端 5、移动端 5、Web/CORS 5、版本协商 4、缓存 3、回归 4，共 26 例。`evidence/verifier/` 保存每个候选的原始日志与 JSON。

审查第 1 轮修复后，参考解与第二实现把 hold 字段缺失/类型错误/null/越界统一为 422 `validation_error`，仅把非法 JSON、未知字段和多余 JSON 留给 400 `invalid_json`；ETag 纳入客户端/版本上下文；verifier 删除 TASK 未定义的 `invalid_query` 精确断言，改为校验 HTTP 400 与统一错误对象，并新增 Web v1/v2 座位区精确字段、hold 类型/缺失字段、默认 limit、`X-Client-Type`、客户端大小写/空白归一化、重启持久化、固定种子确定性与清空 holds、CORS `Allow-Headers` 包含 `Origin` 等断言。`evade-1` 因新增 Web 座位区裁剪检查额外失败 `w01`，属同一“全量 DTO 不裁剪”缺陷的预期结果。

稳定性说明：修复 D 解决 `c02` 退出清理时的 Windows `WinError 32`。审查第 2 轮定位到偶发 `POST /api/v1/holds` `RemoteDisconnected` 的根因：服务端 `WriteTimeout=10s` 小于 verifier 的 30s 超时，并发 hold 在单 SQLite 连接排队和磁盘延迟下个别请求超过 10s，`net/http` 主动关闭连接，stderr 无 panic。修复 I 将五个正确/规避实现的 `WriteTimeout` 提升至 60s；verifier 默认改为严格无重试（正常矩阵不再依赖或打印 `RETRY`），传输异常直接失败并附带脱敏服务端 stderr。修复后严格无重试复验：`r04` 在 reference/alternative 各 30/30，`w04`/`c03` 各 20/20；完整矩阵 reference 3/3、alternative 3/3、evade-1 5/5 均达到预期，0 次传输失败、0 条 `RETRY`。修复前审查方无重试 `r04` 为 reference 19/20，见 `evidence/review2/pre-fix-no-retry-r04.log`。可选重试仅保留为显式诊断自测，不用于正式矩阵。

## 运行

在审查包根目录：

```text
python3.13 verifier/run.py --list
python3.13 verifier/run.py --candidate multiclient
python3.13 verifier/run.py --candidate solutions/reference
python3.13 verifier/run.py --candidate solutions/alternative
./run.sh --candidate solutions/reference
```

`run.sh` 可通过 `PYTHON_BIN` 指向 Python 3.13；`GO_BIN` 可指向 Go 1.27.5。参考/替代/规避目录不重复携带 vendor，verifier 在构建时从 `multiclient/vendor` 物化到临时目录，保证离线构建同时避免重复 134.5 MB vendor。

参考解应用补丁（在 `multiclient` 根目录，保持 LF）：

```text
git apply ../solution/fix.patch
```

## 当前状态与边界

- 独立审查第 2 轮结论为 fail：缺陷 1（平台来源条款）仍未满足；缺陷 2（传输稳定性）已在本轮定位并修复，且 verifier 默认严格无重试。第 1 轮缺陷 2–4 已由审查报告确认独立验证通过；第 1 轮缺陷 5 在本轮完成根因修复。详见 `REVIEW-FIXES.md`、`REVIEW-FIXES-ROUND2.md`。自动实现、判分、补丁、固定种子、公开仓库与匿名克隆复检见 `EVIDENCE.md`；仍等待独立复审与人工复核。
- 客户 AC3 要求“verifier 由工程师独立设计复核”。本会话为 AI 无人值守执行，AI 自测与独立 AI 审查不能替代人类工程师签字；人工独立复核仍待办，见工作台 `human-review.json`（mode=human）与包内人工复核说明。
- 题目、代码与数据为 AI 辅助原创合成研发场景，固定种子可复现；不是真实生产项目脱敏，也不是具名人类资深工程师作品。平台 description 的来源条款“真实项目脱敏或资深工程师构建”尚未满足，且未取得买家/平台书面豁免；来源口径详见 `SOURCES.md`、`REVIEW-FIXES-ROUND2.md` 与工作台记录。
- 未向平台提交 solution，未调用改变订单状态的接口。
