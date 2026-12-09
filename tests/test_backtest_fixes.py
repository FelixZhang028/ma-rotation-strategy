# -*- coding: utf-8 -*-
"""回归测试：验证回测无未来函数、空头 lookback 扫描、几何年化收益与完整 pipeline。"""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.core.pipeline import run_pipeline
from src.core.strategy import (
    annualized_return,
    evaluate_nav_metrics,
    lookback_scan_and_select,
    ma_rotation,
    monthly_rebalance_portfolio,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class TestMonthlyRebalancePortfolio(unittest.TestCase):
    """验证 monthly_rebalance_portfolio 严格使用当月之前的历史数据（无未来函数）。"""

    def _make_sample_returns(self, periods=150, seed=42):
        rng = np.random.default_rng(seed)
        dates = pd.bdate_range("2022-01-03", periods=periods)
        r1 = rng.normal(0.0005, 0.01, size=periods)
        r2 = rng.normal(0.0003, 0.025, size=periods)
        return pd.DataFrame({"A": r1, "B": r2}, index=dates)

    def test_no_within_month_lookahead_and_prior_sensitivity(self):
        window = 60
        rets = self._make_sample_returns(periods=150, seed=42)
        nav_base, w_base = monthly_rebalance_portfolio(rets, window=window)

        self.assertFalse(w_base.empty)
        # 所有权重在 [0, 1] 且每行和为 1
        self.assertTrue(((w_base >= -1e-9) & (w_base <= 1 + 1e-9)).all().all())
        np.testing.assert_allclose(w_base.sum(axis=1).values, 1.0, atol=1e-6)

        # 验证不足 window 条严格前置样本的月份不产生权重，且组合净值保持 1.0
        first_rebal_date = w_base.index[0]
        self.assertGreaterEqual((rets.index < first_rebal_date).sum(), window)
        pre_rebal_nav = nav_base.loc[nav_base.index < first_rebal_date]
        np.testing.assert_allclose(pre_rebal_nav.values, 1.0, atol=1e-12)

        # 选择第一个生效月 M：大幅修改月 M 内部收益率，权重必须完全不变
        target_date = w_base.index[0]
        in_month_mask = (rets.index.year == target_date.year) & (
            rets.index.month == target_date.month
        )
        rets_mut_in_month = rets.copy()
        rets_mut_in_month.loc[in_month_mask, "A"] *= 20.0
        rets_mut_in_month.loc[in_month_mask, "B"] *= 0.05

        _, w_mut_in_month = monthly_rebalance_portfolio(
            rets_mut_in_month, window=window
        )
        np.testing.assert_allclose(
            w_mut_in_month.loc[target_date].values,
            w_base.loc[target_date].values,
            atol=1e-10,
        )

        # 修改严格早于月 M 的历史窗口内收益率（放大 A 波动），月 M 权重必须发生变化且 A 权重下降
        prior_idx = rets.index[rets.index < target_date][-window:]
        rets_mut_prior = rets.copy()
        rets_mut_prior.loc[prior_idx, "A"] *= 8.0

        _, w_mut_prior = monthly_rebalance_portfolio(rets_mut_prior, window=window)
        self.assertFalse(
            np.allclose(
                w_mut_prior.loc[target_date].values,
                w_base.loc[target_date].values,
                atol=1e-3,
            )
        )
        self.assertLess(
            w_mut_prior.loc[target_date, "A"],
            w_base.loc[target_date, "A"],
        )

    def test_insufficient_prior_history_skips_all_months(self):
        rets = self._make_sample_returns(periods=40, seed=7)
        nav, weights = monthly_rebalance_portfolio(rets, window=60)
        self.assertTrue(weights.empty)
        self.assertEqual(list(weights.columns), ["A", "B"])
        np.testing.assert_allclose(nav.values, 1.0, atol=1e-12)


class TestLookbackScanShortRole(unittest.TestCase):
    """验证 lookback_scan_and_select 正确透传 role='short'。"""

    def _make_trending_price(self):
        dates = pd.bdate_range("2020-01-02", periods=320)
        t = np.arange(len(dates))
        # 下跌趋势叠加周期波动，确保多空收益特征显著不同
        log_p = 5.0 - 0.0015 * t + 0.15 * np.sin(t / 18.0)
        return pd.Series(np.exp(log_p), index=dates, name="CLOSE")

    def test_short_role_forwarded_and_distinct_from_long(self):
        price = self._make_trending_price()
        pool = [5, 10, 20, 40]
        lookbacks = [10, 20, 30, 50]

        best_long, scan_long = lookback_scan_and_select(
            price, pool, lookbacks=lookbacks, role="long"
        )
        best_short, scan_short = lookback_scan_and_select(
            price, pool, lookbacks=lookbacks, role="short"
        )

        # 验证 scan_short 的每一行与直接调用 ma_rotation(..., role='short') 一致
        for lb in lookbacks:
            nav_s, _, _ = ma_rotation(price, pool, lb, role="short")
            expected = evaluate_nav_metrics(nav_s)
            for key, val in expected.items():
                self.assertAlmostEqual(scan_short.loc[lb, key], val, places=12)

        self.assertEqual(best_short, scan_short["sharpe"].idxmax())
        self.assertEqual(best_long, scan_long["sharpe"].idxmax())

        # 空头扫描与多头扫描的指标应当明显不同
        self.assertFalse(
            np.allclose(
                scan_short["ann_return"].values,
                scan_long["ann_return"].values,
                atol=1e-4,
            )
        )

    def test_invalid_role_raises(self):
        price = self._make_trending_price()
        with self.assertRaises(ValueError):
            lookback_scan_and_select(price, [5, 10], lookbacks=[10], role="invalid")


class TestAnnualizedReturnGeometric(unittest.TestCase):
    """验证 annualized_return 使用几何复利并正确处理边界情况。"""

    def test_geometric_compounding_matches_formula(self):
        r = pd.Series([0.10, -0.10] * 126)  # 252 期，算术均值为 0，几何收益为负
        expected = (1 + r).prod() ** (252 / len(r)) - 1
        actual = annualized_return(r, periods_per_year=252)
        self.assertAlmostEqual(actual, expected, places=12)
        self.assertLess(actual, 0.0)

        r_const = pd.Series([0.001] * 100)
        expected_const = (1.001 ** 100) ** (252 / 100) - 1
        self.assertAlmostEqual(
            annualized_return(r_const, periods_per_year=252),
            expected_const,
            places=12,
        )

    def test_edge_cases(self):
        self.assertTrue(np.isnan(annualized_return(pd.Series(dtype=float))))
        self.assertTrue(np.isnan(annualized_return(pd.Series([np.nan, np.nan]))))
        self.assertEqual(annualized_return(pd.Series([0.05, -1.0, 0.02])), -1.0)
        self.assertEqual(annualized_return(pd.Series([-1.2, 0.1])), -1.0)

        # 含前导 NaN 时仅按有效交易日计算
        r_with_nan = pd.Series([np.nan, 0.01, 0.02, -0.01])
        clean = r_with_nan.dropna()
        expected = (1 + clean).prod() ** (252 / len(clean)) - 1
        self.assertAlmostEqual(annualized_return(r_with_nan), expected, places=12)


class TestRunPipelineSmoke(unittest.TestCase):
    """端到端冒烟测试：在临时目录运行 run_pipeline，不污染 results/。"""

    def test_end_to_end_pipeline_to_temp_dir(self):
        asset1 = REPO_ROOT / "data" / "raw" / "commodity_data" / "I.DCE_data.csv"
        asset2 = REPO_ROOT / "data" / "raw" / "commodity_data" / "RB.SHF_data.csv"
        self.assertTrue(asset1.exists(), f"缺少测试数据: {asset1}")
        self.assertTrue(asset2.exists(), f"缺少测试数据: {asset2}")

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(
                run_pipeline(
                    asset1_path=str(asset1),
                    asset2_path=str(asset2),
                    results_dir=tmpdir,
                )
            )
            self.assertTrue(out_path.exists())

            with pd.ExcelFile(out_path) as xls:
                expected_sheets = [
                    "RawData",
                    "I.DCE_Pool",
                    "RB.SHF_Pool",
                    "I.DCE_Lookback_Scan",
                    "RB.SHF_Lookback_Scan",
                    "I.DCE_RB.SHF_NetValues",
                    "I.DCE_RB.SHF_RPWeights",
                    "Metrics",
                ]
                self.assertEqual(xls.sheet_names, expected_sheets)

                metrics = pd.read_excel(xls, sheet_name="Metrics", index_col=0)
                self.assertEqual(list(metrics.columns), ["I.DCE", "RB.SHF", "port"])
                self.assertTrue(np.isfinite(metrics.values).all())

                # 验证空头扫描最优夏普与最终 RB.SHF 绩效一致
                scan2 = pd.read_excel(
                    xls, sheet_name="RB.SHF_Lookback_Scan", index_col=0
                )
                self.assertAlmostEqual(
                    metrics.loc["sharpe", "RB.SHF"],
                    scan2["sharpe"].max(),
                    places=10,
                )

                # 验证 RP 权重合法
                rp_w = pd.read_excel(
                    xls, sheet_name="I.DCE_RB.SHF_RPWeights", index_col=0
                )
                self.assertFalse(rp_w.empty)
                self.assertTrue(((rp_w >= -1e-9) & (rp_w <= 1 + 1e-9)).all().all())
                np.testing.assert_allclose(rp_w.sum(axis=1).values, 1.0, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
