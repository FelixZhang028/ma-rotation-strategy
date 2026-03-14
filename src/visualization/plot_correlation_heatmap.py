# -*- coding: utf-8 -*-
"""绘制相关性矩阵热力图，可仅标注弱相关（绝对值小于阈值）的格子。"""
import os
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import pandas as pd
import seaborn as sns


def get_results_dir():
    try:
        import config
        return config.RESULTS_DIR
    except ImportError:
        return Path("results")


def _configure_font():
    try:
        fm.findfont(fm.FontProperties(family="SimHei"))
        plt.rcParams["font.sans-serif"] = ["SimHei"]
    except Exception:
        try:
            import requests
            url = "https://github.com/google/fonts/raw/main/ofl/notosanssc/NotoSansSC-Regular.otf"
            path = Path("NotoSansSC-Regular.otf")
            if not path.exists():
                r = requests.get(url, stream=True)
                if r.status_code == 200:
                    path.write_bytes(r.content)
            fm.fontManager.addfont(str(path))
            plt.rcParams["font.sans-serif"] = ["Noto Sans SC"]
        except Exception:
            pass
    plt.rcParams["axes.unicode_minus"] = False


def plot_heatmap(
    input_file=None,
    output_file=None,
    results_dir=None,
    correlation_threshold=0.3,
    annot_weak_only=True,
):
    """
    绘制相关性热力图。若 annot_weak_only 为 True，仅在 |相关系数| < correlation_threshold 的格子里显示数值。
    """
    if results_dir is None:
        results_dir = get_results_dir()
    results_dir = Path(results_dir)
    if input_file is None:
        input_file = results_dir / "correlation_matrix.xlsx"
    if output_file is None:
        output_file = results_dir / "correlation_heatmap.png"
    _configure_font()
    corr = pd.read_excel(input_file, index_col=0)
    n = len(corr)
    fig_size = max(12, n * 0.8)
    fig, ax = plt.subplots(figsize=(fig_size, fig_size))
    annot_df = corr[abs(corr) < correlation_threshold] if annot_weak_only else corr
    sns.heatmap(corr, cmap="coolwarm", annot=annot_df, fmt=".2f", annot_kws={"size": 8}, ax=ax)
    ax.set_title(f"相关性矩阵 (弱相关阈值 < {correlation_threshold})" if annot_weak_only else "相关性矩阵")
    plt.xticks(rotation=90)
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
    plt.close()
    print(f"热力图已保存到 {output_file}")


if __name__ == "__main__":
    plot_heatmap(correlation_threshold=0.3)
