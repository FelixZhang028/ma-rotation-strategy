# 均线轮动策略 (MA Rotation Strategy)

基于**均线轮动**与**风险平价**的期货/指数多标的量化回测框架，支持数据获取、相关性分析、策略回测与结果汇总，适合本地研究与 GitHub 分享。

---

## 项目结构

```
ma-rotation-strategy/
├── config.py              # 路径与常量（数据目录、结果目录等）
├── requirements.txt       # Python 依赖
├── README.md
├── data/
│   └── raw/               # 原始行情 CSV（按标的存放，如 I.DCE_data.csv）
├── results/               # 回测与汇总结果（Excel、CSV、图表）
├── src/
│   ├── core/              # 策略核心
│   │   ├── strategy.py    # 单均线回测、均线池、轮动、风险平价
│   │   └── pipeline.py   # 双标的完整回测流程
│   ├── data/              # 数据获取与处理
│   │   ├── fetch_wind_data.py   # Wind 拉取收盘价
│   │   └── returns_from_prices.py  # 从汇总表计算收益率
│   ├── analysis/          # 分析与指标
│   │   ├── correlation_finder.py   # 高/负相关标的对
│   │   ├── correlation_matrix.py    # 收益率相关性矩阵
│   │   ├── risk_parity_backtest.py  # 风险平价回测
│   │   └── rolling_risk_parity_metrics.py  # 滚动风险平价指标
│   ├── results/           # 结果汇总
│   │   ├── aggregate_netvalues.py  # 汇总各回测 port 净值
│   │   └── collect_metrics.py      # 合并 Metrics 表
│   └── visualization/
│       └── plot_correlation_heatmap.py  # 相关性热力图
├── scripts/               # 一键运行示例（可选）
│   └── run_backtest.py
└── tests/                 # 自动化回归测试
    └── test_backtest_fixes.py
```

---

## 环境与依赖

- Python 3.8+
- 安装依赖：`pip install -r requirements.txt`
- 若使用 Wind 拉数：需安装 Wind Python API 并保持 Wind 终端登录

---

## 数据格式

- **原始行情**（`data/raw/` 或 `data/raw/commodity_data/`）：每个标的一个 CSV，需包含日期列（`DATE` 或 `date`）和收盘价列（`CLOSE` 或 `close`）。
- 本仓库默认从 `data/raw/commodity_data/` 读取（可在 `config.py` 中修改 `DATA_RAW_CSV`）。
- 示例列：`DATE, CLOSE` 或 `date, close`。

---

## 使用流程

### 1. 配置路径

在项目根目录下执行脚本时，会自动使用 `config.py` 中的 `DATA_RAW`、`RESULTS_DIR`。若需修改数据或结果目录，直接改 `config.py` 即可。

### 2. 获取数据（可选）

若使用 Wind：

```bash
python -m src.data.fetch_wind_data
```

默认拉取 IF/IC/IM/T/TL 的日线收盘价到 `data/raw/`。可在脚本内修改 `codes_list`、`start_date`、`end_date`。

### 3. 运行回测

双标的（如铁矿石多头 + 螺纹钢空头）均线轮动 + 风险平价组合：

```bash
python -m src.core.pipeline
```

默认读取 `data/raw/commodity_data/I.DCE_data.csv` 与 `data/raw/commodity_data/RB.SHF_data.csv`，结果写入 `results/{标的1}_{标的2}.xlsx`。自定义标的或路径时，在 `pipeline.py` 的 `if __name__ == "__main__"` 中修改 `asset1_path`、`asset2_path` 或传入 `run_pipeline()` 参数。

### 4. 相关性分析

- 从多标的收盘价 CSV 找出高相关/负相关标的对并输出 Excel：

```bash
python -m src.analysis.correlation_finder
```

- 若已有「收益率汇总表」CSV（首列为日期），计算相关性矩阵并保存为 Excel：

```bash
python -m src.data.returns_from_prices   # 先由汇总结果生成收益率表
python -m src.analysis.correlation_matrix
```

### 5. 结果汇总与可视化

- 汇总各回测 Excel 中的 `*_NetValues` 里 `port` 列，得到「汇总结果.xlsx」：

```bash
python -m src.results.aggregate_netvalues
```

- 合并各 Excel 的 Metrics 表为一张总表：

```bash
python -m src.results.collect_metrics
```

- 根据相关性矩阵 Excel 绘制热力图（弱相关阈值可在脚本内调整）：

```bash
python -m src.visualization.plot_correlation_heatmap
```

### 6. 风险平价相关

- 基于收益率表的滚动风险平价回测（输出指标与权重）：

```bash
python -m src.analysis.risk_parity_backtest
python -m src.analysis.rolling_risk_parity_metrics
```

### 7. 运行单元测试

```bash
python -m unittest discover -s tests
```

---

## 策略简述

- **单均线**：价格在均线上方持多（long）、下方持空（short），单均线及轮动信号均滞后一日执行，避免日内未来函数。
- **均线池**：在滚动时间窗内按收益与回撤筛选多条均线，构成候选池并修剪。
- **轮动**：每期按过去若干日收益在均线池中选「当前最优」均线，滞后一日执行其仓位；`lookback` 扫描与轮动方向（`long` / `short`）保持一致。
- **组合**：多标的轮动策略收益作为输入，采用风险平价做月度再平衡，每月权重严格使用该月首个交易日之前最近 500 个交易日的历史收益协方差估计（无月内未来函数），年化收益按几何复利计算。

---

## 注意事项

- 当前代码为研究原型，回测暂未计入手续费、滑点及期货主力合约换月展期调整。
- 均线池构建与 `lookback` 扫描属于样本内参数敏感性分析，实盘应用前需另做严格的样本外/滚动前向验证。
- 数据与结果目录可根据需要加入 `.gitignore`（见项目内 `.gitignore` 注释）。
- Wind 相关代码仅在安装并登录 Wind 后可用，无 Wind 时请使用自有数据放入 `data/raw/` 并保证列名一致。

---

## License

MIT
