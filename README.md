# MoviePilot-Dian115 追剧助手 (`mp-dian115-autosub`)

对接自建 **MoviePilot** 与 **Dian115 OpenAPI v2** 的个人自动化工具，用于每日签到、积分/额度查询、按 TMDB ID 精准检索 4K 剧集分享、基于本地 `.strm` 文件判定缺集，并在严格的积分预算与已解锁优先策略下按需解锁资源后转存至 115 网盘。

> **说明**：本项目**不包含**任何 Dian115 官方封包 SDK、密钥或服务端签名实现。运行时需由用户在获得官方开发者应用审批后，自行安装对应的 Python 封包 SDK，并通过环境变量或本地配置文件传入个人 `dys_...` OpenAPI Key。

## 核心功能

- **每日自动签到**：支持 `normal`（普通）与 `lucky`（幸运）模式，调用 `POST /api/portal/openapi/signin`。
- **额度与积分查询**：调用 `POST /api/portal/openapi/me` 查看积分、VIP 状态、每日 API 与解锁剩余额度。
- **0 积分缺集比对**：直接扫描本地 `.strm` 目录解析已有集数（不请求 115 网盘列表接口，降低风控风险），与 MoviePilot 订阅季/集数比对。
- **精准查片与增量追更**：
  - 按 `tmdb_id` / `media_type` / `season` 调用 `list-shares`，配合分辨率（4K）、HDR/DV、中文字幕等 TAG 过滤。
  - 预留 `rss` 增量游标接口适配，便于后续扩展定时追更。
- **已解锁优先与防误扣守卫**：
  - 若当前剧集存在覆盖缺集的**已解锁** 115 分享，自动忽略所有未解锁的收费分享。
  - 按 **已解锁 > 免费 > 4K/DV/HDR/REMUX > 缺集覆盖率 > 中文字幕 > 低积分** 排序。
  - 支持单订阅预算上限（`max_points_per_sub`）与单次任务总预算上限（`max_points_per_run`），超限直接拦截。
- **MoviePilot 联动**：通过 MoviePilot HTTP API 读取活跃订阅列表（`GET /api/v1/subscribe/`），并支持 `--dry-run` 仅演练筛选结果不执行解锁。

## 所需 OpenAPI 权限

申请 Dian115 开发者应用时建议仅勾选最小必要权限：

- `签到`（每日普通/幸运签到）
- `查询分享`（按 TMDB 查询分享与虚拟缓存）
- `解锁分享`（按需解锁指定 `share_id`）
- `用户资料`（读取积分与每日额度）
- `RSS 订阅`（增量订阅筛选）
- `开发者统计`（排查自己 SDK 的调用状态）

## 安装与配置

1. 克隆仓库并安装依赖（Python >= 3.10）：

   ```bash
   git clone https://github.com/z953218350/mp-dian115-autosub.git
   cd mp-dian115-autosub
   pip install -e .
   ```

2. 安装你已审批获得的 Dian115 OpenAPI v2 Python 封包 SDK（请勿将 SDK 包或密钥提交到 Git）。

3. 复制示例配置并填入本地参数：

   ```bash
   cp config.example.yaml config.yaml
   ```

   也支持通过环境变量覆盖敏感字段：
   - `DIAN115_API_KEY`
   - `MOVIEPILOT_API_TOKEN`

## 使用方式

```bash
# 查看当前积分与剩余额度
mp-dian115 me --config config.yaml

# 执行每日签到（支持 normal / lucky）
mp-dian115 checkin --config config.yaml

# 演练同步（仅扫描本地 .strm 并调用 list-shares 筛选排序，不解锁不扣分）
mp-dian115 sync --config config.yaml --dry-run

# 正式执行（在预算守卫允许范围内按需解锁）
mp-dian115 sync --config config.yaml
```

## 运行单元测试

核心匹配、`.strm` 扫描、已解锁优先与积分预算拦截逻辑无第三方依赖，可直接运行：

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## 项目结构

```text
src/mp_dian115/
  config.py        # YAML 与环境变量配置加载
  sdk_adapter.py   # 官方 Dian115 OpenAPI v2 封包 SDK 懒加载适配层
  matcher.py       # 本地 .strm 解析、集数区间解析、已解锁优先排序与预算拦截
  moviepilot.py    # MoviePilot 订阅读取客户端
  cli.py           # me / checkin / sync 命令行入口
tests/
  test_matcher.py  # 核心筛选与预算守卫单元测试
```

## 安全提示

- 请妥善保管个人 OpenAPI Key（`dys_...`）与 MoviePilot Token，不要写入代码仓库或公开日志。
- 若需定期运行，可通过 `cron` 或宿主机定时任务低频触发，避免频繁轮询。

## License

[MIT](./LICENSE)
