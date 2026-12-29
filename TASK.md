# 场馆票务查询分端适配 · Go 微服务

## 背景

场馆票务系统需要在同一套 Go 服务上同时服务桌面端、移动端和 Web 端。现有 `multiclient/` 是早期骨架：能启动、能列出基础场次，但只返回少量字段，没有客户端画像、版本协商、CORS、条件缓存、座位区游标和 hold 幂等并发控制。

你要在不破坏基础查询的前提下，完成三端适配与三轮演进能力：

1. 分端契约与字段裁剪；
2. 版本协商与缓存；
3. 弱网重试与多端并发。

本项目是固定种子 `SEED=20261228` 生成的虚构业务数据：30 场赛事、每场 400 个场次座位区（共 12,000 个）、3 类客户端配置。所有名称、价格、时间、余量均为程序生成，不含真实业务数据。

## 技术栈与运行

- Go 1.27.5；HTTP 使用 Go 标准库 `net/http`。
- SQLite 使用 `modernc.org/sqlite v1.64.0`（纯 Go，免 CGO）。
- 依赖已 `vendor/` 化，离线使用 `-mod=vendor` 构建与测试。
- 外部 verifier 使用 Python 3.13 标准库；本题包不要求业务代码引入 Python 运行时依赖。
- 服务监听 `127.0.0.1:18263`（默认），由 `cmd/server` 启动；`cmd/seed_multiclient` 负责固定种子灌数，`cmd/migrate` 负责应用 `migrations/*.sql`。

初始 `multiclient/` 是 28 个 Go/SQL 源文件的骨架（不含 `vendor/`）。外部黑盒判分器含 7 个 Python 文件、26 个用例；做题者只拿到本仓库的初始工程。

## 通用契约

### 请求头

| 头 | 规则 |
|---|---|
| `X-Client-Type` | 客户端类型：`desktop`、`mobile`、`web`；缺省 `desktop`；大小写与首尾空白忽略；非法值返回 400 `invalid_client_type`。成功响应回写 `X-Client-Type`。 |
| `X-API-Version` | `v1` 或 `v2`；缺省 `v2`；非法值返回 400 `unsupported_api_version`，错误对象带 `supported: ["v1","v2"]`；成功或 304 响应回写 `X-API-Version`。 |
| `Idempotency-Key` | 仅 `POST /api/v1/holds` 必需，长度 1–128 个字符；缺失返回 400 `missing_idempotency_key`，超长返回 400 `invalid_idempotency_key`。 |

错误统一为 JSON：

```json
{"error":{"code":"...","message":"...","supported":["v1","v2"]}}
```

`supported` 只在版本错误中要求出现。

### 三客户端配置

| 客户端 | 默认/最大分页 | 单响应字节上限 | 允许的 Web Origin |
|---|---|---|---|
| `desktop` | 50 | 1048576 | 空（不启用 CORS） |
| `mobile` | 10 | 4096 | 空（不启用 CORS） |
| `web` | 25 | 163840 | `https://tickets.example.test` |

`limit` 查询参数接受 1–50 的整数；缺省使用该客户端分页上限；实际生效值为 `min(请求 limit, 客户端页上限)`，并以响应顶层 `limit` 回读。手机端每个成功响应体（UTF-8 字节数）不得超过 4096 字节，且每条响应 `limit <= 10`。

### 分页与游标

- `GET /api/v1/events` 按 `starts_at`（UTC 时刻）升序、`id` 升序；`GET /api/v1/events/{id}/seat-zones` 按 `code` 升序、`id` 升序。
- `cursor` 是不透明字符串，必须基于上一页最后一条记录的键集，不是偏移量；最后一页 `next_cursor` 为 `null`。
- 同一游标可在三客户端与 `v1`/`v2` 之间复用（视图不同不改键集）；同一筛选/资源下更换 `limit` 也允许复用。
- 损坏游标、把事件游标用于座位区、把某场次座位区游标用于另一场次，返回 400 `invalid_cursor`。
- 同一 `limit` 下，三客户端按同一顺序翻页必须得到相同 ID 序列与相同 `next_cursor`。

## 一、`GET /healthz`

返回 200：

```json
{"status":"ok","service":"ticketkit"}
```

不需要客户端或版本头。

## 二、事件列表 `GET /api/v1/events`

响应顶层精确字段：

```text
items, next_cursor, limit, total, client, api_version
```

`total` 恒为 30。各视图条目精确字段如下：

| 客户端 / 版本 | 事件字段（精确集合） |
|---|---|
| desktop v2 | `id, code, name, venue, starts_at, status, seat_zone_count, available_seats, description, price_min_minor, price_max_minor, currency` |
| web v2 | 同 desktop v2 |
| mobile v2 | `id, code, name, venue, starts_at, status, seat_zone_count, available_seats, price_min_minor, currency` |
| desktop/web v1 | `id, code, name, venue, starts_at, status, seat_zone_count, available_seats, description, price_min, price_max` |
| mobile v1 | `id, code, name, venue, starts_at, status, seat_zone_count, available_seats, price_min` |

字段说明：

- `starts_at`：UTC RFC3339；`seat_zone_count=400`；`available_seats` 是该场次所有座位区 `available` 之和。
- `price_min_minor`/`price_max_minor`/`price_minor`：整数分。
- `v1` 的 `price_min`/`price_max`：两位小数的金额字符串（如 `60.00`），不得再出现 `price_min_minor`、`price_max_minor` 或 `currency`；`v1` 手机端也不出现 `price_max`。
- 手机端不得出现 `description` 与 `price_max_minor`，且整页响应体不得超过 4096 字节。
- 三个客户端的每页 ID 顺序与游标必须一致。

## 三、座位区列表 `GET /api/v1/events/{id}/seat-zones`

路径 `{id}` 必须是存在的场次；不存在返回 404 `not_found`。响应顶层精确字段为事件列表的 6 个字段再加 `event_id`，`total` 恒为 400。

| 客户端 / 版本 | 座位区字段（精确集合） |
|---|---|
| desktop v2 | `id, event_id, code, section, available, row_label, seat_from, seat_to, total, price_minor, currency, notes` |
| web v2 | `id, event_id, code, section, available, row_label, seat_from, seat_to, total, price_minor, currency` |
| mobile v2 | `id, event_id, code, section, available, price_minor, currency` |
| desktop v1 | `id, event_id, code, section, available, row_label, seat_from, seat_to, total, price, notes` |
| web v1 | `id, event_id, code, section, available, row_label, seat_from, seat_to, total, price` |
| mobile v1 | `id, event_id, code, section, available, price` |

`total=20` 表示一个座位区包含的座位数，`available` 为 0–20；`notes` 为中文说明。手机端不得出现 `row_label`、`seat_from`、`seat_to`、`total`、`notes`，整页响应体不得超过 4096 字节。`v1` 价格是两位小数字符串，不出现 `price_minor` 或 `currency`。

## 四、Web CORS 与条件缓存

- 当 `X-Client-Type: web` 且 `Origin: https://tickets.example.test`：
  - GET/POST 响应带 `Access-Control-Allow-Origin: https://tickets.example.test` 与 `Access-Control-Expose-Headers: ETag, X-API-Version, X-Client-Type`。
  - 非 web 客户端即使带 `Origin` 也不输出上述 CORS 头。
- Web 带非允许 `Origin` 的 GET/POST 返回 403 `cors_origin_denied`，不得带放行头。
- `OPTIONS /api/v1/...` 是预检：
  - 有 `Origin: https://tickets.example.test` 时返回 204 空体，带允许方法 `GET, POST, OPTIONS`、允许头 `X-Client-Type, X-API-Version, If-None-Match, Idempotency-Key, Content-Type, Origin`、`Access-Control-Max-Age: 600`，以及 `Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers`。
  - 缺少 Origin 返回 400 `cors_origin_required`；非法 Origin 返回 403 `cors_origin_denied`；非法请求方法返回 403 `cors_method_denied`。
- `GET` 列表响应带强 ETag（双引号包住 SHA-256 十六进制）、`Cache-Control: private, max-age=0, must-revalidate`，`Vary` 至少含 `X-Client-Type, X-API-Version, Origin`。
- `If-None-Match` 与当前表示匹配（支持 `W/` 弱比较与 `*`）返回 304 空体，保留 ETag、客户端/版本头与 CORS 头。
- ETag 随客户端视图、版本与数据变化；不同客户端/版本的 ETag 不得相同，旧客户端或旧版本 ETag 不得命中新表示；hold 成功后，受影响座位区与事件（`available_seats`）的 ETag 必须改变并以 200 返回新内容。

## 五、hold 创建 `POST /api/v1/holds`

请求体是单个 JSON 对象，允许字段：`event_id`、`zone_id`、`quantity`；未知字段或非法/多余 JSON 返回 400 `invalid_json`。三个字段都必填：`event_id`、`zone_id` 为正整数，`quantity` 为 1–20 的整数。字段缺失/类型错误/越界返回 422 `validation_error`。事件不存在返回 404 `not_found`，座位区不存在返回 404 `not_found`，座位区不属于该事件返回 422 `validation_error`。

成功返回 201，响应精确字段：

```text
id, hold_code, event_id, zone_id, quantity, status, remaining, client_type, created_at, api_version
```

`status` 为 `held`，`remaining` 是本次扣减后的座位区余量，`created_at` 为 UTC RFC3339 时间，`api_version` 回显请求版本。

幂等与并发：

- 同 `Idempotency-Key`、同规范化载荷（`event_id`、`zone_id`、`quantity`）重复提交，返回与首次相同的 201 响应体（含相同的 `id`、`hold_code`、`remaining`、`created_at`），并带 `Idempotent-Replayed: true`；只扣减一次余量。
- 同键不同载荷返回 409 `idempotency_conflict`，不扣减。
- 同键并发提交也只扣减一次，成功响应返回同一个 hold。
- 不同键并发 hold 同一余量有限的座位区时，不得超卖；余量不足返回 409 `insufficient_availability` 且不创建记录。
- 成功后可通过座位区列表立即看到 `available` 减少；响应带 `Cache-Control: no-store` 与 `Location`，不返回可缓存 ETag。
- 事件/座位区写入在 SQLite 事务中完成；服务重启后余量与 hold 记录保留在数据库文件中。

## 六、固定种子与复现

种子命令：

```text
go run -mod=vendor ./cmd/seed_multiclient --db data/ticketkit.seed.db --seed 20261228
```

必须生成 30 条 `events`（首条 `EV-0001`）、12,000 条 `seat_zones`（每场 400，首条 `EV-0001-Z-0001`）、3 条 `client_configs`，且清空旧 `holds`。默认种子库已随初始工程提供（`data/ticketkit.seed.db`）。

## 七、非目标与约束

- 使用真实第三方账号接入、线上部署、真实支付与容量规划不在本题范围。
- 业务代码只使用 Go 标准库与 `modernc.org/sqlite`；依赖必须可从 `vendor/` 离线构建。
- 访问日志不得打印 `Idempotency-Key`、Cookie、Authorization 或数据库口令。
- 初始工程中的 `data/ticketkit.seed.db`、`migrations/`、`go.mod`、`go.sum` 与 `vendor/` 保持一致；不要修改固定种子业务数据。
- `verifier/` 是独立外部判分器：26 例分组为桌面端 5、移动端 5、Web/CORS 5、版本协商 4、缓存 3、回归 4。初始骨架期望 24 例失败、仅回归组 2 例通过；参考解与第二实现期望 26 例全过。
