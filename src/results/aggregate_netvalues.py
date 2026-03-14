# -*- coding: utf-8 -*-
"""汇总 results 目录下各 Excel 中 *_NetValues 的 port 列，按时间对齐并保存为汇总结果.xlsx。"""
from pathlib import Path

import pandas as pd


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def aggregate_netvalues(results_dir=None, output_file=None):
    if results_dir is None:
        results_dir = get_results_dir()
    results_dir = Path(results_dir)
    if output_file is None:
        output_file = results_dir / "汇总结果.xlsx"
    dfs = {}
    for f in results_dir.glob("*.xlsx"):
        try:
            xls = pd.ExcelFile(f)
            sheets = [s for s in xls.sheet_names if s.endswith("_NetValues")]
            if not sheets:
                continue
            df = pd.read_excel(f, sheet_name=sheets[0], usecols=["DATE", "port"])
            df["DATE"] = pd.to_datetime(df["DATE"])
            name = f.stem
            df = df.rename(columns={"port": name}).set_index("DATE")
            dfs[name] = df
        except Exception as e:
            print(f"读取 {f.name} 出错: {e}")
    if not dfs:
        print("未找到有效的 NetValues 数据。")
        return None
    out = pd.concat(dfs.values(), axis=1, join="inner").reset_index()
    out.to_excel(output_file, index=False)
    print(f"汇总已保存到 {output_file}")
    return out


if __name__ == "__main__":
    aggregate_netvalues()
