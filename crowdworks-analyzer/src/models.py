"""案件データ・判定結果・レポート行の型定義。

個人情報(クライアント名・連絡先等)は保持しない。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JobListing:
    """一覧ページから抽出した案件情報。"""

    category: str
    title: str
    url: str
    reward_text: str
    job_type: str
    body: str


@dataclass(frozen=True)
class Judgement:
    """Claude APIによる案件判定結果。"""

    can_complete_alone: bool
    reason: str
    estimated_input_tokens: int
    estimated_output_tokens: int
    estimated_work_minutes: int


@dataclass(frozen=True)
class CostEstimate:
    input_cost_usd: float
    output_cost_usd: float

    @property
    def total_cost_usd(self) -> float:
        return self.input_cost_usd + self.output_cost_usd


@dataclass(frozen=True)
class ReportRow:
    title: str
    url: str
    reward_yen: float | None
    estimated_tokens: int
    estimated_cost_yen: float
    gross_profit_yen: float | None
    gross_margin_pct: float | None
    can_complete_alone: bool
    reason: str
