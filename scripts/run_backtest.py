# -*- coding: utf-8 -*-
"""一键运行双标的均线轮动 + 风险平价回测。"""
import sys
from pathlib import Path

# 将项目根目录加入 path，便于直接运行脚本
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core.pipeline import run_pipeline

if __name__ == "__main__":
    try:
        import config
        data_dir = getattr(config, "DATA_RAW_CSV", config.DATA_RAW)
        results_dir = config.RESULTS_DIR
    except ImportError:
        data_dir = ROOT / "data" / "raw" / "commodity_data"
        results_dir = ROOT / "results"
    run_pipeline(
        asset1_path=str(data_dir / "I.DCE_data.csv"),
        asset2_path=str(data_dir / "RB.SHF_data.csv"),
        results_dir=str(results_dir),
    )
