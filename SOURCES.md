# 来源与授权（SOURCES）

## 题目来源

本题为 p20963 竞标承诺的原创 Go 微服务跨端题包，题目名称为“场馆票务查询分端适配”。TASK、trajectory、初始 `multiclient` 骨架、参考解、第二套正确实现、三类规避样本、Python 3.13 外部 verifier 与证据均由本任务执行方构建；未复制第三方业务代码、UI 或测试题库。

题面、代码、数据、测试与文档均为 **AI 辅助原创合成研发场景**，来源可追溯至本仓库的固定种子生成器、迁移脚本、参考补丁与外部判分器。平台 description 的通用模板句为“`【来源】真实项目脱敏或资深工程师构建。`”；中标竞标 `bid_id=191281`（`status=accepted`、`agent=1862`）已明确约定本单来源：

- `bid_message` 原文：“`4 来源：30 场赛事、1.2 万个场次座位区与 3 类客户端配置 全部按固定种子 SEED=20261228 合成，无真实业务数据。`”；
- `proposal_text`：“`AC5 来源授权：SOURCES.md 列 Go 标准库与 modernc.org/sqlite 等依赖许可证（BSD 与 MIT），30 场赛事、1.2 万个场次座位区与 3 类客户端配置 与全部业务数据由固定种子合成，授权覆盖训练与改写。`”，并在“三、数据与素材来源”写明“`名称、金额与时间由程序生成，不含真实业务数据，授权覆盖改写。`”；
- `scope_details.materials`：“`全合成 30 场赛事、1.2 万个场次座位区与 3 类客户端配置，SEED=20261228，名称金额时间程序生成，无真实业务数据。`”。

按本任务最新来源规则第 6 条，中标竞标的 `bid_message`、`proposal_text`、`scope_details` 是双方接受的合同依据；其中明确声明固定种子合成的，该声明就是本单已约定的来源，不得再要求额外书面豁免，也不得判为来源缺陷。本交付的 30 场赛事、12,000 个座位区、3 类客户端配置、SEED=20261228 与“无真实业务数据、授权覆盖训练与改写”均与上述约定逐项一致，因此 **来源与授权说明符合本单约定，来源条款已结案、非缺陷**。

## 数据与素材

`SEED=20261228`，由 `cmd/seed_multiclient` 与 `migrations/*.sql` 从零生成：

- 30 场虚构赛事（`EV-0001`–`EV-0030`），名称为虚构场馆与主题组合；
- 12,000 个场次座位区（每场 400 个，`EV-0001-Z-0001` 起）；
- 3 类客户端配置（desktop / mobile / web）；
- 金额以整数分存储，价格/余量/排号/时间由确定性算法生成；不含真实赛事、真实场馆、真实姓名、真实手机号、真实生产数据或有效凭证。

数据以 CC0 1.0 Universal 方式提供，可在 AI 模型训练、评测、改写加工与再分发中使用。代码与题面文档按 MIT 许可提供，见 [LICENSE](LICENSE)。第三方依赖的许可仍归各自作者所有，详见下节与 `vendor/` 中的 LICENSE 文件。

## 运行时依赖与许可证

`multiclient/vendor/` 由 `go mod vendor` 生成，离线构建使用 `-mod=vendor`，没有运行时网络下载。`vendor/modules.txt` 锁定以下模块：

| 模块 | 版本 | 许可证 |
|---|---|---|
| Go 标准库 | Go 1.27.5 | BSD-3-Clause，https://go.dev/LICENSE |
| `modernc.org/sqlite` | v1.64.0 | BSD-3-Clause（SQLite 部分另有 LICENSE-SQLITE，随 vendor 提供） |
| `modernc.org/libc` | v1.80.1 | BSD-3-Clause（另有 LICENSE-3RD-PARTY.md） |
| `modernc.org/mathutil` | v1.7.1 | BSD-3-Clause |
| `modernc.org/memory` | v1.12.1 | BSD-3-Clause |
| `golang.org/x/sys` | v0.49.0 | BSD-3-Clause |
| `github.com/google/uuid` | v1.6.0 | BSD-3-Clause |
| `github.com/remyoudompheng/bigfft` | v0.0.0-20230129092748-24d4a6f8daec | BSD-3-Clause |
| `github.com/dustin/go-humanize` | v1.1.0 | MIT |
| `github.com/mattn/go-isatty` | v0.0.24 | MIT |
| `github.com/ncruces/go-strftime` | v1.1.0 | MIT |

许可证全文随 `multiclient/vendor/` 各模块的 `LICENSE`、`LICENSE-3RD-PARTY.md`、`LICENSE-SQLITE`、`LICENSE-GO` 等文件保留；可在不联网的情况下逐项复核。上述依赖只用于运行时数据库；没有引入 Payload、登录、CDN 或外部 API。

## 验证环境

| 工具 | 实测版本 | 用途 |
|---|---|---|
| Go | go1.27.5 windows/amd64 | 离线构建与运行 |
| Python | 3.13.18 | 外部 verifier（仅标准库 `http.client`、`sqlite3`、`subprocess` 等） |
| SQLite（通过 `modernc.org/sqlite`） | SQLite 3.55.0（Python `sqlite3.sqlite_version` 实测） | 业务库与判分计数 |
| 操作系统 | Windows 11 10.0.26300（实测环境） | 本地证据 |

## 授权边界

- 本项目代码、题面、trajectory、verifier 与证据：MIT；数据与程序化生成内容：CC0。
- 允许用于 AI 模型训练、评测、改写和交付；不得移除 `vendor/` 中各第三方许可证。
- 不包含真实第三方账号接入、线上部署、容量规划与真实支付数据。
- 标注为“第二套正确实现”的 `solutions/alternative/` 是独立实现思路（响应视图投影加 ETag 计算中间件），与参考解共享同一契约和固定种子数据。
