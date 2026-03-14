# 数据目录说明

## `raw/` 原始行情

存放各标的日线行情 CSV，用于回测与相关性分析。

### 格式要求

- 至少包含两列：
  - **日期**：列名 `DATE` 或 `date`，建议格式 `YYYY-MM-DD`
  - **收盘价**：列名 `CLOSE` 或 `close`
- 文件名建议：`{标的代码}_data.csv`，例如 `I.DCE_data.csv`、`RB.SHF_data.csv`

### 数据来源

- 可通过 `python -m src.data.fetch_wind_data` 从 Wind 拉取（需安装并登录 Wind）
- 或从其他数据源导出后放入本目录，并保证列名一致

### 使用说明

- 大文件建议加入 `.gitignore`，仅提交少量示例或说明
- 回测前请确保对应标的的 CSV 已存在且时间范围覆盖回测区间
