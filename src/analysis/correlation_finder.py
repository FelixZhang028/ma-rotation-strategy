# -*- coding: utf-8 -*-
"""从多标的收盘价 CSV 计算相关性矩阵，并输出高于阈值或低于负阈值的标的对。"""
import os
from pathlib import Path

import pandas as pd


def get_data_dir():
    try:
        import config
        return getattr(config, "DATA_RAW_CSV", config.DATA_RAW)
    except ImportError:
        return Path("data/raw/commodity_data")


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def calculate_correlations(
    folder_path=None,
    threshold=0.8,
    output_file=None,
    min_years=5,
):
    """
    读取 folder_path 下所有 CSV（需含 DATE、CLOSE 或 date、close），
    合并后计算相关性，将 |相关系数| >= threshold 的标的对写入 output_file。
    """
    if folder_path is None:
        folder_path = get_data_dir()
    folder_path = Path(folder_path)
    if output_file is None:
        output_file = get_results_dir() / "correlation_pairs.xlsx"
    min_count = min_years * 252
    data_frames = {}
    removed = []

    for f in folder_path.glob("*.csv"):
        try:
            df = pd.read_csv(f)
            name = f.stem
            date_col = "DATE" if "DATE" in df.columns else "date"
            close_col = "CLOSE" if "CLOSE" in df.columns else "close"
            if close_col not in df.columns or df[close_col].count() < min_count:
                removed.append(name)
                continue
            df = df.rename(columns={close_col: name})
            df[date_col] = pd.to_datetime(df[date_col])
            df = df.set_index(date_col)
            data_frames[name] = df
        except Exception as e:
            print(f"读取 {f.name} 失败: {e}")

    if removed:
        print(f"以下标的因数据不足 {min_years} 年被剔除: {', '.join(removed)}")
    if not data_frames:
        print("没有可用的数据。")
        return None

    combined = pd.concat(data_frames.values(), axis=1, join="inner")
    corr = combined.corr()
    results = []
    for i in range(len(corr.columns)):
        for j in range(i + 1, len(corr.columns)):
            c1, c2 = corr.columns[i], corr.columns[j]
            v = corr.iloc[i, j]
            if abs(v) >= threshold:
                results.append([c1, c2, v])
    out_df = pd.DataFrame(results, columns=["Asset1", "Asset2", "Correlation"])
    out_df.to_excel(output_file, index=False)
    print(f"相关性结果已保存到 {output_file}")
    return out_df


if __name__ == "__main__":
    calculate_correlations(threshold=0.8, min_years=5)
