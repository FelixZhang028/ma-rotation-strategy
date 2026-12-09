# -*- coding: utf-8 -*-
"""均线轮动策略核心：单均线回测、均线池、轮动选线、风险平价。"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import minimize


def max_drawdown(nav: pd.Series) -> float:
    """计算最大回撤"""
    roll_max = nav.cummax()
    dd = (roll_max - nav) / roll_max
    return dd.max()


def annualized_return(returns: pd.Series, periods_per_year=252) -> float:
    """计算几何年化收益率"""
    clean = pd.Series(returns).dropna()
    if len(clean) == 0:
        return np.nan
    total_factor = (1 + clean).prod()
    if total_factor <= 0:
        return -1.0
    return float(total_factor ** (periods_per_year / len(clean)) - 1)


def annualized_vol(returns: pd.Series, periods_per_year=252) -> float:
    """计算年化波动率"""
    return returns.std() * np.sqrt(periods_per_year)


def sharpe_ratio(returns: pd.Series, risk_free=0.0, periods_per_year=252) -> float:
    """计算夏普比率"""
    ann_r = annualized_return(returns, periods_per_year)
    ann_vol = annualized_vol(returns, periods_per_year)
    return (ann_r - risk_free) / ann_vol if ann_vol > 0 else np.nan


def compute_nav(returns: pd.Series, start=1.0) -> pd.Series:
    """根据日收益率生成累计净值序列"""
    return (1 + returns.fillna(0)).cumprod() * start


def load_and_clean(path: str) -> pd.DataFrame:
    """读取 CSV 并清洗，保留日期与收盘价。支持列名 DATE/date、CLOSE/close。"""
    df = pd.read_csv(path)
    date_col = "DATE" if "DATE" in df.columns else "date"
    close_col = "CLOSE" if "CLOSE" in df.columns else "close"
    df = df[[date_col, close_col]].dropna()
    df = df.rename(columns={date_col: "DATE", close_col: "CLOSE"})
    df["DATE"] = pd.to_datetime(df["DATE"])
    df = df.set_index("DATE").sort_index()
    return df


def align_data(asset1: pd.DataFrame, asset2: pd.DataFrame) -> pd.DataFrame:
    """对齐两个标的的交易日，拼接成一个 DataFrame"""
    df = pd.concat(
        [asset1["CLOSE"].rename("asset1"), asset2["CLOSE"].rename("asset2")],
        axis=1,
    ).dropna()
    return df


def construct_navs(df: pd.DataFrame) -> pd.DataFrame:
    """构造两标的的收益率与净值列"""
    df = df.copy()
    df["r_asset1"] = df["asset1"].pct_change()
    df["r_asset2"] = df["asset2"].pct_change()
    df["nv_asset1"] = compute_nav(df["r_asset1"])
    df["nv_asset2"] = compute_nav(df["r_asset2"])
    return df


def backtest_ma(price: pd.Series, window: int, role: str = "long"):
    """
    单均线策略回测。
    role: 'long' 价格上穿均线持多；'short' 价格下穿均线持空。
    返回: (nav, pos)
    """
    sma = price.rolling(window).mean()
    r = price.pct_change().fillna(0)
    if role == "long":
        sig = (price > sma).astype(int)
        pos = sig.shift(1).fillna(0).astype(int)
        strat_r = pos * r
    elif role == "short":
        sig = (price < sma).astype(int)
        pos = sig.shift(1).fillna(0).astype(int)
        strat_r = pos * (-r)
    else:
        raise ValueError("role 只能是 'long' 或 'short'")
    nav = compute_nav(strat_r)
    return nav, pos


def build_ma_pool_with_tolerance(
    price: pd.Series,
    lengths=range(5, 105, 5),
    period_years=2,
    ann_ret_tol=0.03,
    mdd_tol=0.03,
    role="long",
):
    """滚动窗口内选最优均线及容差内的均线，构成均线池。"""
    pool = set()
    start, end = price.index.min(), price.index.max()
    cur = start
    while cur < end:
        seg_end = min(cur + pd.DateOffset(years=period_years) - pd.Timedelta(days=1), end)
        seg_price = price.loc[(price.index >= cur) & (price.index <= seg_end)]
        cur = cur + pd.DateOffset(years=period_years)
        if len(seg_price) < 60:
            continue
        metrics = {}
        for L in lengths:
            try:
                nv_l, _ = backtest_ma(seg_price, L, role=role)
                r = nv_l.pct_change().dropna()
                ann = annualized_return(r) if len(r) > 0 else -np.inf
                mdd = max_drawdown(nv_l)
            except Exception:
                ann, mdd = -np.inf, np.inf
            metrics[L] = {"ann": ann, "mdd": mdd}
        best_l = max(metrics.keys(), key=lambda x: metrics[x]["ann"])
        best_ann, best_mdd = metrics[best_l]["ann"], metrics[best_l]["mdd"]
        pool.add(best_l)
        for L, m in metrics.items():
            if L == best_l:
                continue
            if (best_ann - m["ann"] <= ann_ret_tol) and (m["mdd"] - best_mdd <= mdd_tol):
                pool.add(L)
    return sorted(list(pool))


def prune_ma_pool(price: pd.Series, pool: list, drop_quantile=0.2, lookback_years=None, role="long"):
    """按近期表现修剪均线池，剔除低分位均线。"""
    if lookback_years is not None:
        end = price.index.max()
        start = end - pd.DateOffset(years=lookback_years)
        eval_price = price.loc[(price.index >= start) & (price.index <= end)]
    else:
        eval_price = price
    metrics = []
    for L in pool:
        nv_l, _ = backtest_ma(eval_price, L, role=role)
        r = nv_l.pct_change().dropna()
        ann = annualized_return(r) if len(r) > 0 else -np.inf
        metrics.append((L, ann))
    dfm = pd.DataFrame(metrics, columns=["l", "ann"]).set_index("l").sort_values("ann")
    if dfm.shape[0] == 0:
        return pool
    cutoff = dfm["ann"].quantile(drop_quantile)
    new_pool = dfm[dfm["ann"] > cutoff].index.tolist()
    return sorted(new_pool) if new_pool else sorted(pool)


def ma_rotation(
    price: pd.Series,
    pool: list,
    lookback: int,
    benchmark_series: pd.Series = None,
    role="long",
):
    """均线轮动：按过去 lookback 日收益选最优均线，执行对应仓位。返回 (strat_nav, chosen_ma, pos)。"""
    ma_strats, pos_all = {}, {}
    for L in pool:
        ma_name = f"ma{L}"
        ma_nav, ma_pos = backtest_ma(price, L, role=role)
        ma_strats[ma_name], pos_all[ma_name] = ma_nav, ma_pos
    df_nv = pd.DataFrame(ma_strats).ffill().bfill()
    look = max(lookback, 1)
    lr = np.log(df_nv / df_nv.shift(look))
    if benchmark_series is not None:
        bench = benchmark_series.reindex(df_nv.index).ffill().bfill()
        bench_lr = np.log(bench / bench.shift(look))
        excess = lr.subtract(bench_lr, axis=0)
    else:
        excess = lr
    chosen = pd.Series(index=excess.index, dtype=object)
    valid = excess.notna().any(axis=1)
    if valid.any():
        chosen.loc[valid] = excess.loc[valid].idxmax(axis=1)
    chosen_exec = chosen.shift(1)
    strat_r = pd.Series(0.0, index=df_nv.index)
    pos_series = pd.Series(0, index=df_nv.index)
    price_r = price.pct_change().fillna(0)
    for date in df_nv.index:
        choice = chosen_exec.loc[date]
        if pd.isna(choice):
            continue
        pos = pos_all[choice].loc[date]
        strat_r.loc[date] = pos * price_r.loc[date] if role == "long" else pos * (-price_r.loc[date])
        pos_series.loc[date] = int(pos)
    strat_nav = compute_nav(strat_r)
    chosen_simple = chosen.apply(lambda x: int(x.replace("ma", "")) if isinstance(x, str) else np.nan)
    return strat_nav, chosen_simple, pos_series


def risk_parity_weights(cov: np.ndarray) -> np.ndarray:
    """风险平价权重"""
    n = cov.shape[0]
    x0 = np.ones(n) / n
    cons = ({"type": "eq", "fun": lambda w: np.sum(w) - 1},)
    bnds = [(0, 1)] * n

    def risk_contrib(w, c):
        pv = w.T @ c @ w
        mrc = c @ w
        return w * mrc / pv

    def obj(w, c):
        rc = risk_contrib(w, c)
        return ((rc - rc.mean()) ** 2).sum()

    res = minimize(obj, x0, args=(cov,), constraints=cons, bounds=bnds)
    return res.x if res.success else x0


def monthly_rebalance_portfolio(rets: pd.DataFrame, window=500):
    """基于风险平价的月度再平衡组合。

    每个自然月 `block` 所使用的权重严格由该月首个交易日之前（`< block.index[0]`）
    最近 `window` 个交易日的历史收益率协方差估计，避免月内未来函数。
    若该月之前历史样本不足 `window` 条或当月无数据，则跳过该月。

    `weights_df` 以各再平衡生效月首个交易日（`block.index[0]`）为索引，
    表示对应权重自该交易日起适用于整个自然月。

    返回: (port_nav, weights_df)。
    """
    rets = rets.sort_index()
    weights, port_r = {}, pd.Series(index=rets.index, dtype=float)
    for _, block in rets.resample("ME"):
        if block.empty:
            continue
        first_day = block.index[0]
        prior = rets.loc[rets.index < first_day]
        if prior.shape[0] < window:
            continue
        hist = prior.iloc[-window:]
        cov = hist.cov()
        try:
            w = risk_parity_weights(cov.values)
        except Exception:
            w = np.repeat(1.0 / rets.shape[1], rets.shape[1])
        weights[first_day] = w
        port_r.loc[block.index] = (block @ w).values
    port_nav = (1 + port_r.fillna(0)).cumprod()
    weights_df = pd.DataFrame.from_dict(weights, orient="index", columns=rets.columns)
    weights_df.index.name = "DATE"
    return port_nav, weights_df


def evaluate_nav_metrics(nav: pd.Series) -> dict:
    """净值曲线绩效：年化收益、年化波动、最大回撤、夏普。"""
    r = nav.pct_change().dropna()
    return {
        "ann_return": annualized_return(r),
        "ann_vol": annualized_vol(r),
        "mdd": max_drawdown(nav),
        "sharpe": sharpe_ratio(r),
    }


def lookback_scan_and_select(
    price: pd.Series,
    pool: list,
    lookbacks=range(30, 260, 5),
    benchmark_series=None,
    role: str = "long",
):
    """扫描不同 lookback，选夏普最大的 lookback。返回 (best_lookback, metrics_df)。"""
    records = []
    for lb in lookbacks:
        nav, _, _ = ma_rotation(price, pool, lb, benchmark_series=benchmark_series, role=role)
        m = evaluate_nav_metrics(nav)
        m["lookback"] = lb
        records.append(m)
    df = pd.DataFrame(records).set_index("lookback")
    best_lb = df["sharpe"].idxmax()
    return best_lb, df


def plot_price_ma_pos(price, ma_dict, chosen, pos, start=None, end=None, save_path=None):
    """绘制价格、选中均线及持仓信号。"""
    if start or end:
        price = price.loc[start:end]
        chosen = chosen.loc[start:end]
        pos = pos.loc[start:end]
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.plot(price.index, price.values, color="black", label="Price", lw=1.2)
    ma_vals = []
    for t in price.index:
        L = chosen.loc[t]
        if pd.notna(L) and L in ma_dict:
            s = ma_dict[L]
            ma_vals.append(s.loc[t] if t in s.index else np.nan)
        else:
            ma_vals.append(np.nan)
    ax.plot(price.index, ma_vals, color="blue", label="Chosen MA", lw=1)
    hold_idx = pos[pos == 1].index
    empty_idx = pos[pos == 0].index
    ax.scatter(hold_idx, price.loc[hold_idx], marker="o", color="green", label="Hold", s=40)
    ax.scatter(empty_idx, price.loc[empty_idx], marker="x", color="red", label="Empty", s=40)
    ax.set_title("Price vs Chosen MA and Position")
    ax.legend()
    ax.grid(True)
    if save_path:
        plt.savefig(save_path, dpi=150)
    plt.show()
