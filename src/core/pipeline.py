# -*- coding: utf-8 -*-
"""双标的均线轮动 + 风险平价组合的完整回测流程。"""
import os
import re
import pandas as pd
from pathlib import Path

from .strategy import (
    load_and_clean,
    align_data,
    construct_navs,
    build_ma_pool_with_tolerance,
    prune_ma_pool,
    lookback_scan_and_select,
    ma_rotation,
    monthly_rebalance_portfolio,
    evaluate_nav_metrics,
)


def _extract_code(path: str) -> str:
    base = os.path.splitext(os.path.basename(path))[0]
    return re.split(r"[_\-\s]", base)[0]


def run_pipeline(
    asset1_path: str,
    asset2_path: str,
    output_excel: str = None,
    results_dir: str = None,
):
    """
    运行完整回测：资产1 多头均线轮动 + 资产2 空头均线轮动，再风险平价组合。
    asset1_path / asset2_path: 收盘价 CSV 路径（含 DATE、CLOSE 或 date、close）。
    output_excel: 输出 Excel 路径；若为 None 则根据 results_dir 与标的代码生成。
    results_dir: 结果目录；若为 None 使用 config.RESULTS_DIR。
    """
    if results_dir is None:
        try:
            import config
            results_dir = str(config.RESULTS_DIR)
        except ImportError:
            results_dir = "results"
    results_path = Path(results_dir)
    results_path.mkdir(parents=True, exist_ok=True)

    df1 = load_and_clean(asset1_path)
    df2 = load_and_clean(asset2_path)
    df = align_data(df1, df2)
    df = construct_navs(df)
    price1 = df1["CLOSE"]
    price2 = df2["CLOSE"]

    code1 = _extract_code(asset1_path)
    code2 = _extract_code(asset2_path)
    if output_excel is None:
        output_excel = str(results_path / f"{code1}_{code2}.xlsx")

    pool1 = build_ma_pool_with_tolerance(price1, role="long")
    pool1 = prune_ma_pool(price1, pool1, role="long")
    pool2 = build_ma_pool_with_tolerance(price2, role="short")
    pool2 = prune_ma_pool(price2, pool2, role="short")

    best_lb1, scan1 = lookback_scan_and_select(price1, pool1, role="long")
    best_lb2, scan2 = lookback_scan_and_select(price2, pool2, role="short")

    nav1, choice1, pos1 = ma_rotation(price1, pool1, best_lb1, role="long")
    nav2, choice2, pos2 = ma_rotation(price2, pool2, best_lb2, role="short")

    strat_rets = pd.DataFrame({
        code1: nav1.pct_change(),
        code2: nav2.pct_change(),
    }).dropna()
    port_nav, rp_weights = monthly_rebalance_portfolio(strat_rets)

    metrics = {
        code1: evaluate_nav_metrics(nav1),
        code2: evaluate_nav_metrics(nav2),
        "port": evaluate_nav_metrics(port_nav),
    }

    rename_map = {
        "asset1": code1, "asset2": code2,
        "r_asset1": f"r_{code1}", "r_asset2": f"r_{code2}",
        "nv_asset1": f"nv_{code1}", "nv_asset2": f"nv_{code2}",
    }
    df_out = df.rename(columns=rename_map)

    with pd.ExcelWriter(output_excel) as writer:
        df_out.to_excel(writer, sheet_name="RawData")
        pd.DataFrame({f"{code1}_pool": pool1}).to_excel(writer, sheet_name=f"{code1}_Pool")
        pd.DataFrame({f"{code2}_pool": pool2}).to_excel(writer, sheet_name=f"{code2}_Pool")
        scan1.to_excel(writer, sheet_name=f"{code1}_Lookback_Scan")
        scan2.to_excel(writer, sheet_name=f"{code2}_Lookback_Scan")
        nv_df = pd.DataFrame({
            f"{code1}_rot": nav1, f"{code1}_choice": choice1, f"{code1}_pos": pos1,
            f"{code2}_rot": nav2, f"{code2}_choice": choice2, f"{code2}_pos": pos2,
            "port": port_nav,
        })
        nv_df.index.name = "DATE"
        nv_df.reset_index().to_excel(writer, sheet_name=f"{code1}_{code2}_NetValues", index=False)
        rp_weights.to_excel(writer, sheet_name=f"{code1}_{code2}_RPWeights")
        pd.DataFrame(metrics).to_excel(writer, sheet_name="Metrics")

    print("回测完成，结果已保存至", output_excel)
    return output_excel


if __name__ == "__main__":
    try:
        import config
        data_raw = getattr(config, "DATA_RAW_CSV", config.DATA_RAW)
        results_dir = config.RESULTS_DIR
    except ImportError:
        data_raw = Path("data/raw/commodity_data")
        results_dir = Path("results")
    run_pipeline(
        asset1_path=str(data_raw / "I.DCE_data.csv"),
        asset2_path=str(data_raw / "RB.SHF_data.csv"),
        results_dir=str(results_dir),
    )
