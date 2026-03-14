# -*- coding: utf-8 -*-
"""从汇总结果 Excel 中提取价格列并计算收益率，输出收益率表。"""
import os
from pathlib import Path

import pandas as pd


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def build_returns_from_summary(
    input_file=None,
    output_file=None,
    results_dir=None,
    price_start_col_index=1034,
):
    """
    从汇总结果 Excel 中，从第 price_start_col_index 列起视为价格列，计算日收益率并保存。
    """
    if results_dir is None:
        results_dir = get_results_dir()
    results_dir = Path(results_dir)
    if input_file is None:
        input_file = results_dir / "汇总结果.xlsx"
    if output_file is None:
        output_file = results_dir / "收益率汇总表.csv"
    df = pd.read_excel(input_file)
    price_df = df.iloc[:, price_start_col_index:]
    returns_df = price_df.pct_change().fillna(0)
    if "DATE" in df.columns:
        returns_df.insert(0, "DATE", df["DATE"])
    elif "date" in df.columns:
        returns_df.insert(0, "DATE", df["date"])
    else:
        returns_df.insert(0, "INDEX", df.index)
    returns_df.to_csv(output_file, index=False, encoding="utf-8-sig")
    print(f"收益率已保存到 {output_file}")
    return returns_df


if __name__ == "__main__":
    build_returns_from_summary()
