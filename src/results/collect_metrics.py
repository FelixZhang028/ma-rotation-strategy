# -*- coding: utf-8 -*-
"""从 results 目录下所有 Excel 的 Metrics 表合并为一表（port 列重命名为 文件名_port）。"""
from pathlib import Path

import pandas as pd


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def collect_metrics(results_dir=None, output_file=None):
    if results_dir is None:
        results_dir = get_results_dir()
    results_dir = Path(results_dir)
    if output_file is None:
        output_file = results_dir / "summary_metrics.xlsx"
    all_data = []
    for f in results_dir.glob("*.xlsx"):
        try:
            df = pd.read_excel(f, sheet_name="Metrics", index_col=0)
            name = f.stem
            if "port" in df.columns:
                df = df.rename(columns={"port": f"{name}_port"})
            all_data.append(df)
        except Exception as e:
            print(f"读取 {f.name} 出错: {e}")
    if not all_data:
        print("未找到有效的 Metrics 表。")
        return None
    result = pd.concat(all_data, axis=1)
    result = result.loc[:, ~result.T.duplicated()]
    result.to_excel(output_file)
    print(f"已保存到 {output_file}")
    return result


if __name__ == "__main__":
    collect_metrics()
