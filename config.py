# -*- coding: utf-8 -*-
"""项目路径与常量配置，便于统一管理和上传 GitHub 时修改。"""
import os
from pathlib import Path

# 项目根目录（本文件所在目录为根目录）
PROJECT_ROOT = Path(__file__).resolve().parent

# 数据目录
DATA_DIR = PROJECT_ROOT / "data"
DATA_RAW = DATA_DIR / "raw"          # 原始行情根目录
# 若 CSV 放在 data/raw/commodity_data/ 下，使用此路径（与默认回测脚本一致）
DATA_RAW_CSV = DATA_RAW / "commodity_data"
RESULTS_DIR = PROJECT_ROOT / "results"  # 回测与汇总结果输出

# 确保目录存在
DATA_RAW.mkdir(parents=True, exist_ok=True)
DATA_RAW_CSV.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# 常用常量
TRADING_DAYS_PER_YEAR = 252
DEFAULT_START_DATE = "2015-01-01"
