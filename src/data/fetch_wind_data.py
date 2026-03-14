# -*- coding: utf-8 -*-
"""从 Wind 接口拉取标的日线收盘价并保存为 CSV。"""
from datetime import datetime
import os
from pathlib import Path

try:
    from WindPy import w
except ImportError:
    w = None


def get_data_dir():
    try:
        import config
        return config.DATA_RAW
    except ImportError:
        return Path("data/raw")


def fetch_and_save(
    codes_list=None,
    fields="close",
    start_date="2015-01-01",
    end_date=None,
    output_dir=None,
):
    if w is None:
        raise ImportError("请安装 Wind Python API 并确保 Wind 终端已登录。")
    if not w.isconnected():
        print("正在连接 Wind...")
        w.start(waitTime=30)
    if not w.isconnected():
        print("Wind 连接失败，程序退出。")
        return

    end_date = end_date or datetime.today().strftime("%Y-%m-%d")
    if codes_list is None:
        codes_list = ["IF.CFE", "IC.CFE", "IM.CFE", "T.CFE", "TL.CFE"]
    if output_dir is None:
        output_dir = get_data_dir()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    import pandas as pd
    for code in codes_list:
        print(f"正在获取 {code} 从 {start_date} 到 {end_date} 的数据...")
        wsd_data = w.wsd(code, fields, start_date, end_date, "Fill=Previous")
        if wsd_data.ErrorCode != 0:
            print(f"获取 {code} 失败，错误代码：{wsd_data.ErrorCode}")
            continue
        df = pd.DataFrame(wsd_data.Data, index=wsd_data.Fields, columns=wsd_data.Times).T
        df.index = pd.to_datetime(df.index)
        df.reset_index(inplace=True)
        df.rename(columns={"index": "DATE", "CLOSE": "CLOSE"} if "CLOSE" not in df.columns and "close" in df.columns else {"index": "DATE"}, inplace=True)
        if "close" in df.columns and "CLOSE" not in df.columns:
            df.rename(columns={"close": "CLOSE"}, inplace=True)
        path = output_dir / f"{code}_data.csv"
        df.to_csv(path, index=False, encoding="utf-8")
        print(f"已保存到 {path}")
    w.stop()
    print("Wind 连接已关闭。")


if __name__ == "__main__":
    fetch_and_save()
