# 初始基线报告（multiclient，28 源文件）

## 环境

- Go 1.27.5 windows/amd64
- Python 3.13.18，SQLite 3.55.0
- 依赖 vendor 化，`go test -mod=vendor ./...` 与离线构建通过（当前工程没有内置 `_test.go`，Go 输出 `[no test files]`，但退出码为 0；判分由 7 文件 26 例外部 Python verifier 完成）。
- 固定 seed：`SEED=20261228`，`data/ticketkit.seed.db` 由 `cmd/seed_multiclient` 生成；用同一种子生成的数据库与仓库内种子库 SHA-256 相同（`6ff75b2b370670ceaa530490934d43245070d5010751a5b906f199fd88680bc4`）。

## 基线行为

初始 `multiclient/` 是 28 个 Go/SQL 源文件的骨架：

- 有健康检查 `/healthz`、SQLite 迁移、固定种子生成器、基础事件列表；
- `GET /api/v1/events` 只返回 `id/code/name/venue/starts_at/status` 与 `limit/total` 的少量字段，不分客户、不协商版本、不支持游标；
- `GET /api/v1/events/{id}/seat-zones` 返回 501；
- `POST /api/v1/holds` 返回 501；
- 没有 CORS、ETag、v1/v2 降级、hold 幂等与并发控制。

## 实测结果

命令（在题包根目录）：

```text
python3.13 verifier/run.py --candidate multiclient
```

原始结果：

```text
SUMMARY passed=2 failed=24 total_run=26
```

- **通过 2 例（仅回归组）**：`r01_health_and_seed_counts`、`r02_basic_event_list_regression`。
- **失败 24 例**：
  - 桌面端 5：`d01`–`d05`
  - 移动端 5：`m01`–`m05`
  - Web/CORS 5：`w01`–`w05`
  - 版本协商 4：`v01`–`v04`
  - 缓存 3：`c01`–`c03`
  - 回归组 2：`r03_v1_legacy_regression`、`r04_hold_weak_retry_and_concurrency`

完整逐例输出与 traceback 见 `evidence/verifier/baseline.log`、`evidence/verifier/baseline.json`。重新运行：

```text
python3.13 verifier/run.py --candidate multiclient --json-out evidence/verifier/baseline.json
```

注：`r03` 和 `r04` 属于回归组，但检查的是 v1 旧客户端与 hold 弱网重试/并发，这些是骨架尚未实现的能力，因此基线失败符合“仅回归组 2 例通过”的承诺。
