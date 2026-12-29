# TicketKit 场馆票务查询服务

这是 p20963 的初始 Go 微服务工程：`multiclient/` 是 28 个 Go/SQL 源文件的骨架，包含 SQLite 迁移、固定种子生成器、基础事件列表与数据层；具体的分端投影、版本协商、CORS、ETag 缓存、座位区游标与 hold 幂等并发需要按题面补齐。

完整需求见上级目录的 `TASK.md` 与 `trajectory.md`。

## 运行

依赖已 vendor 化，可离线使用 Go 1.27.5：

```text
go test -mod=vendor ./...
go run -mod=vendor ./cmd/seed_multiclient --db data/ticketkit.seed.db --seed 20261228
go run -mod=vendor ./cmd/server --port 18263 --db data/ticketkit.seed.db
```

基础健康检查：`http://127.0.0.1:18263/healthz`。

## 固定数据

- 30 场赛事；
- 12,000 个座位区（每场 400 个）；
- 3 类客户端配置（desktop/mobile/web）；
- 固定种子 `SEED=20261228`，不含真实业务数据或有效凭证。

`data/ticketkit.seed.db` 已按固定种子生成并提交；修改代码时不要改动种子业务数据。
