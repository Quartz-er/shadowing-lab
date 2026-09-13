"""レポート(CSV/Excel)出力。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from src.models import ReportRow

_COLUMNS = {
    "title": "案件名",
    "url": "URL",
    "reward_yen": "報酬額",
    "estimated_tokens": "想定トークン数",
    "estimated_cost_yen": "想定コスト",
    "gross_profit_yen": "粗利益",
    "gross_margin_pct": "粗利率(%)",
    "can_complete_alone": "Claude対応可否",
    "reason": "判定理由",
}


def build_dataframe(rows: list[ReportRow]) -> pd.DataFrame:
    # 粗利益の高い順にソート。報酬額不明(None)で粗利益が算出できない案件は末尾に回す。
    sorted_rows = sorted(
        rows,
        key=lambda r: (r.gross_profit_yen is None, -(r.gross_profit_yen or 0)),
    )

    df = pd.DataFrame(
        [
            {
                "title": r.title,
                "url": r.url,
                "reward_yen": r.reward_yen,
                "estimated_tokens": r.estimated_tokens,
                "estimated_cost_yen": round(r.estimated_cost_yen, 2),
                "gross_profit_yen": None if r.gross_profit_yen is None else round(r.gross_profit_yen, 2),
                "gross_margin_pct": None if r.gross_margin_pct is None else round(r.gross_margin_pct, 1),
                "can_complete_alone": "Yes" if r.can_complete_alone else "No",
                "reason": r.reason,
            }
            for r in sorted_rows
        ]
    )
    return df.rename(columns=_COLUMNS)


def write_report(rows: list[ReportRow], output_dir: Path, formats: list[str]) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    df = build_dataframe(rows)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    written: list[Path] = []
    if "csv" in formats:
        csv_path = output_dir / f"crowdworks_report_{timestamp}.csv"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        written.append(csv_path)

    if "xlsx" in formats:
        xlsx_path = output_dir / f"crowdworks_report_{timestamp}.xlsx"
        df.to_excel(xlsx_path, index=False, engine="openpyxl")
        written.append(xlsx_path)

    return written
