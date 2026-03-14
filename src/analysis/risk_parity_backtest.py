# -*- coding: utf-8 -*-
"""基于收益率表的风险平价回测：滚动窗口估计协方差，月度再平衡。"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def _performance(returns, freq=252):
    cum = (1 + returns).cumprod()
    total = cum.iloc[-1] - 1
    ann_ret = (1 + total) ** (freq / len(returns)) - 1
    ann_vol = returns.std() * np.sqrt(freq)
    mdd = ((cum.cummax() - cum) / cum.cummax()).max()
    sharpe = ann_ret / ann_vol if ann_vol != 0 else np.nan
    return ann_ret, ann_vol, mdd, sharpe


def _risk_parity_weights(cov_matrix):
    n = len(cov_matrix)
    x0 = np.ones(n) / n
    def obj(w):
        rc = (w * (cov_matrix @ w)) / (w @ cov_matrix @ w)
        return np.sum((rc - 1.0 / n) ** 2)
    cons = ({"type": "eq", "fun": lambda w: np.sum(w) - 1},)
    bnds = tuple((0, 1) for _ in range(n))
    res = minimize(obj, x0, method="SLSQP", bounds=bnds, constraints=cons)
    return res.x if res.success else x0


def run_risk_parity_backtest(
    file_path=None,
    window_years=3,
    output_excel=None,
    results_dir=None,
):
    """读取收益率 Excel（index 为日期），按 window_years 滚动风险平价，输出指标与权重。"""
    if results_dir is None:
        results_dir = get_results_dir()
    results_dir = Path(results_dir)
    if file_path is None:
        file_path = results_dir / "收益率汇总表.csv"
    if output_excel is None:
        output_excel = results_dir / "risk_parity_backtest.xlsx"
    df = pd.read_csv(file_path, index_col=0, parse_dates=True) if str(file_path).endswith(".csv") else pd.read_excel(file_path, index_col=0, parse_dates=True)
    assets = df.columns.tolist()
    window = window_years * 252
    metrics = []
    for col in assets:
        r = df[col].dropna()
        ann_r, ann_vol, mdd, sharpe = _performance(r)
        metrics.append([col, ann_r, ann_vol, mdd, sharpe])
    weights_history, port_returns = [], []
    for i in range(window, len(df)):
        cov = df.iloc[i - window : i].cov().values
        w = _risk_parity_weights(cov)
        weights_history.append([df.index[i]] + list(w))
        port_returns.append([df.index[i], np.dot(w, df.iloc[i].values)])
    w_df = pd.DataFrame(weights_history, columns=["Date"] + assets).set_index("Date")
    ret_df = pd.DataFrame(port_returns, columns=["Date", "Return"]).set_index("Date")
    ann_r, ann_vol, mdd, sharpe = _performance(ret_df["Return"])
    metrics.append(["Portfolio", ann_r, ann_vol, mdd, sharpe])
    metrics_df = pd.DataFrame(metrics, columns=["Asset", "Annual Return", "Annual Volatility", "Max Drawdown", "Sharpe Ratio"])
    with pd.ExcelWriter(output_excel) as writer:
        metrics_df.to_excel(writer, sheet_name="Metrics", index=False)
        w_df.to_excel(writer, sheet_name="Weights")
        ret_df.to_excel(writer, sheet_name="Portfolio_Returns")
    print(f"风险平价回测已保存到 {output_excel}")
    return metrics_df, w_df, ret_df


if __name__ == "__main__":
    run_risk_parity_backtest()
