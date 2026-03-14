# -*- coding: utf-8 -*-
"""滚动风险平价权重与组合收益计算，输出指标与权重表。"""
from pathlib import Path

import numpy as np
import pandas as pd


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def calculate_metrics(df, window=756, asset_cols=None):
    """
    df: 收益率 DataFrame（index 为日期）。
    window: 滚动窗口（默认约 3 年）。
    返回: (metrics_df, weights_df)
    """
    if asset_cols is None:
        asset_cols = [c for c in df.columns if "Portfolio" not in c and "port" not in c and "NetValue" not in c]
    results = []
    weights_history = []
    for i in range(window, len(df)):
        cov = df.iloc[i - window : i][asset_cols].cov().values
        inv_vol = 1 / np.sqrt(np.diag(cov))
        w = inv_vol / inv_vol.sum()
        weights_history.append(w)
    for col in asset_cols:
        s = df[col].dropna()
        ann_ret = (1 + s).prod() ** (252 / len(s)) - 1
        ann_vol = s.std() * np.sqrt(252)
        cum = (s + 1).cumprod()
        max_dd = (cum / cum.cummax() - 1).min()
        sharpe = ann_ret / ann_vol if ann_vol != 0 else np.nan
        results.append({"Asset": col, "Annual Return": ann_ret, "Annual Volatility": ann_vol, "Max Drawdown": -max_dd, "Sharpe Ratio": sharpe})
    wh = np.array(weights_history)
    port_r = (df[asset_cols].iloc[window:].values * wh).sum(axis=1)
    port_s = pd.Series(port_r, index=df.index[window:])
    ann_ret = (1 + port_s).prod() ** (252 / len(port_s)) - 1
    ann_vol = port_s.std() * np.sqrt(252)
    cum = (port_s + 1).cumprod()
    max_dd = (cum / cum.cummax() - 1).min()
    sharpe = ann_ret / ann_vol if ann_vol != 0 else np.nan
    results.append({"Asset": "Portfolio", "Annual Return": ann_ret, "Annual Volatility": ann_vol, "Max Drawdown": -max_dd, "Sharpe Ratio": sharpe})
    weights_df = pd.DataFrame(weights_history, columns=asset_cols, index=df.index[window:])
    return pd.DataFrame(results), weights_df


def run(input_path=None, output_path=None, results_dir=None, window=756):
    if results_dir is None:
        results_dir = get_results_dir()
    results_dir = Path(results_dir)
    if input_path is None:
        input_path = results_dir / "收益率汇总表.csv"
    if output_path is None:
        output_path = results_dir / "rolling_risk_parity.xlsx"
    df = pd.read_csv(input_path, index_col=0, parse_dates=True) if str(input_path).endswith(".csv") else pd.read_excel(input_path, index_col=0, parse_dates=True)
    metrics_df, weights_df = calculate_metrics(df, window=window)
    with pd.ExcelWriter(output_path) as writer:
        metrics_df.to_excel(writer, sheet_name="Metrics", index=False)
        weights_df.to_excel(writer, sheet_name="Weights")
    print(f"已保存到 {output_path}")
    return metrics_df, weights_df


if __name__ == "__main__":
    run()
