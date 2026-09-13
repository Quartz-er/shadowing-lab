"""想定トークンコストと報酬額を比較し、粗利益・粗利率を算出する。"""
from __future__ import annotations

import re

from src.config import ModelPricing
from src.models import CostEstimate, Judgement

_NUMBER_RE = re.compile(r"[\d,]+")


def parse_reward_yen(reward_text: str) -> float | None:
    """報酬表示テキストから円額を抽出する。

    「3,000円」のような単一額、「1,000円〜5,000円」のような範囲(平均を採用)に対応。
    数値が見つからない場合(応相談等)はNoneを返す。
    """
    numbers = [int(m.replace(",", "")) for m in _NUMBER_RE.findall(reward_text)]
    if not numbers:
        return None
    return sum(numbers) / len(numbers)


def estimate_cost_usd(judgement: Judgement, pricing: ModelPricing) -> CostEstimate:
    input_cost = judgement.estimated_input_tokens / 1_000_000 * pricing.input_per_mtok
    output_cost = judgement.estimated_output_tokens / 1_000_000 * pricing.output_per_mtok
    return CostEstimate(input_cost_usd=input_cost, output_cost_usd=output_cost)


def compute_profit_yen(
    reward_yen: float | None,
    cost: CostEstimate,
    usd_jpy_rate: float,
) -> tuple[float | None, float | None]:
    """(粗利益[円], 粗利率[%]) を返す。報酬額が不明な場合は (None, None)。"""
    cost_yen = cost.total_cost_usd * usd_jpy_rate
    if reward_yen is None:
        return None, None
    profit = reward_yen - cost_yen
    margin_pct = (profit / reward_yen * 100) if reward_yen != 0 else None
    return profit, margin_pct
