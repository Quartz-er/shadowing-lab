"""クラウドワークス案件分析ツールのエントリポイント。

1回の実行で「取得→判定→コスト計算→レポート出力」を1バッチとして行う。
1日1〜2回の定期実行は、本スクリプトをcron等の外部スケジューラから
呼び出すことを想定しており、スクリプト自体はループしない。
"""
from __future__ import annotations

import argparse
import sys

import anthropic
from dotenv import load_dotenv

from src.analyzer import AnalysisError, judge_job
from src.config import load_config
from src.cost_calculator import compute_profit_yen, estimate_cost_usd, parse_reward_yen
from src.dedupe import SeenJobsStore
from src.models import ReportRow
from src.report import write_report
from src.scraper import BlockedByRobotsError, Scraper


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="クラウドワークス案件分析ツール")
    parser.add_argument("--config", default="config.yaml", help="設定ファイルのパス")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Claude APIを呼ばず、スクレイピング結果のみ確認する(動作確認・コスト検証用)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_dotenv()
    config = load_config(args.config)

    scraper = Scraper(
        selectors=config.selectors,
        user_agent=config.scraping["user_agent"],
        request_interval_sec=config.scraping["request_interval_sec"],
        request_timeout_sec=config.scraping["request_timeout_sec"],
        max_pages_per_category=config.scraping["max_pages_per_category"],
        respect_robots_txt=config.scraping["respect_robots_txt"],
        fetch_detail_page=config.scraping["fetch_detail_page"],
    )
    dedupe = SeenJobsStore(config.dedupe_cache_file) if config.dedupe_enabled else None

    all_listings = []
    for category in config.categories:
        print(f"[取得中] {category.name}: {category.url}")
        try:
            listings = scraper.fetch_category(category.name, category.url)
        except BlockedByRobotsError as e:
            print(f"  robots.txtにより取得を中止しました: {e}", file=sys.stderr)
            continue
        print(f"  {len(listings)}件取得")
        all_listings.extend(listings)

    if dedupe is not None:
        all_listings = [job for job in all_listings if not dedupe.is_seen(job.url)]
        print(f"[既出除外後] {len(all_listings)}件が新規案件")

    if args.dry_run:
        for job in all_listings:
            print(f"- [{job.category}] {job.title} ({job.reward_text}) {job.url}")
        return 0

    if not all_listings:
        print("新規案件がありませんでした。")
        return 0

    client = anthropic.Anthropic()
    pricing = config.pricing_for(config.analysis_model)
    rows: list[ReportRow] = []

    for job in all_listings:
        try:
            judgement = judge_job(client, config.analysis_model, job, config.max_body_chars)
        except AnalysisError as e:
            print(f"  [判定失敗] {job.title}: {e}", file=sys.stderr)
            continue

        cost = estimate_cost_usd(judgement, pricing)
        reward_yen = parse_reward_yen(job.reward_text)
        cost_yen = cost.total_cost_usd * config.usd_jpy_rate
        profit_yen, margin_pct = compute_profit_yen(reward_yen, cost, config.usd_jpy_rate)

        rows.append(
            ReportRow(
                title=job.title,
                url=job.url,
                reward_yen=reward_yen,
                estimated_tokens=judgement.estimated_input_tokens + judgement.estimated_output_tokens,
                estimated_cost_yen=cost_yen,
                gross_profit_yen=profit_yen,
                gross_margin_pct=margin_pct,
                can_complete_alone=judgement.can_complete_alone,
                reason=judgement.reason,
            )
        )

        if dedupe is not None:
            dedupe.mark_seen(job.url)

    if dedupe is not None:
        dedupe.save()

    if not rows:
        print("判定結果が0件のため、レポートは出力しませんでした。")
        return 0

    written = write_report(rows, config.output_dir, config.output_formats)
    for path in written:
        print(f"[出力完了] {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
