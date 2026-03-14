# -*- coding: utf-8 -*-
"""从收益率汇总表计算相关性矩阵并保存为 Excel。"""
from pathlib import Path

import pandas as pd


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def build_correlation_matrix(
    input_file=None,
    output_file=None,
    results_dir=None,
):
    """输入：收益率汇总表 CSV（首列为日期）。输出：相关性矩阵 Excel。"""
    if results_dir is None:
        results_dir = get_results_dir()
    results_dir = Path(results_dir)
    if input_file is None:
        input_file = results_dir / "收益率汇总表.csv"
    if output_file is None:
        output_file = results_dir / "correlation_matrix.xlsx"
    df = pd.read_csv(input_file, index_col=0)
    corr = df.corr()
    corr.to_excel(output_file)
    print(f"相关性矩阵已保存到 {output_file}")
    return corr


if __name__ == "__main__":
    build_correlation_matrix()
