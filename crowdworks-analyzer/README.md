# crowdworks-analyzer

クラウドワークスの公開案件一覧から、Claude(API)単独で対応可能そうな案件を抽出し、
想定コストと報酬を比較して粗利益順にレポート出力するツールです。

## 前提・制約

- 対象はログイン不要で閲覧できる公開の案件一覧ページのみ
- アクセス前に必ずrobots.txtを確認し、許可された範囲でのみアクセス
- リクエスト間隔を空け、サーバー負荷をかけない
- 自動応募・自動納品は実装していません。人間が最終確認・実行してください
- クライアント名・連絡先等の個人情報は収集・保存しません(既出管理はURLのみ)

## セットアップ

```bash
cd crowdworks-analyzer
pip install -r requirements.txt
cp .env.example .env   # ANTHROPIC_API_KEY を設定
```

## 重要: セレクタの調整が必要です

このツールが動作する環境からクラウドワークスの実サイトにアクセスできず、
現在のHTMLマークアップを直接確認できませんでした。`config.yaml` の `selectors`
セクションはプレースホルダーです。実行前に、ブラウザの開発者ツールで実際の
案件一覧ページのHTML構造を確認し、以下を書き換えてください。

```yaml
selectors:
  job_card: "div.job_offer"      # 案件1件のカード要素
  title: "a.job_offer-title"     # タイトル(hrefに詳細ページURL)
  reward: ".job_offer-price"
  job_type: ".job_offer-type"
  body: ".job_offer-description"
  next_page: "a.next_page"
```

セレクタが正しいかどうかは `--dry-run` で確認できます(下記)。

## 実行方法

```bash
# スクレイピング結果のみ確認(Claude APIを呼ばない。セレクタ調整時に使用)
python runner.py --dry-run

# 通常実行(1回分のバッチ。取得→判定→コスト計算→レポート出力)
python runner.py
```

1日1〜2回の定期実行は、本スクリプトをcronなど外部スケジューラから呼び出すことを
想定しています。スクリプト自体はループしません。

例(cron、平日9時・18時に実行):
```
0 9,18 * * 1-5 cd /path/to/crowdworks-analyzer && /usr/bin/python3 runner.py >> run.log 2>&1
```

## 設定ファイル(config.yaml)

| 項目 | 内容 |
|---|---|
| `categories` | 対象カテゴリ名と公開一覧ページURL |
| `selectors` | 一覧ページ解析用CSSセレクタ |
| `scraping` | User-Agent、リクエスト間隔、最大ページ数、robots.txt確認の有無等 |
| `analysis.model` | 判定に使うClaudeモデル(例: `claude-sonnet-5`) |
| `pricing` | モデルごとの入出力単価(USD/1Mトークン) |
| `usd_jpy_rate` | 円換算レート(手動更新) |
| `output` | 出力形式(csv/xlsx)と出力先ディレクトリ |
| `dedupe` | 既出案件管理の有効化とキャッシュファイルパス |

## モジュール構成と動作確認方法

| モジュール | 役割 | 動作確認方法 |
|---|---|---|
| `src/config.py` | config.yaml読み込み | `python -c "from src.config import load_config; print(load_config())"` |
| `src/robots.py` | robots.txt確認 | `python -c "from src.robots import RobotsChecker; print(RobotsChecker('test').is_allowed('https://crowdworks.jp/public/jobs'))"` |
| `src/scraper.py` | 一覧ページ取得・解析 | `python runner.py --dry-run` でタイトル一覧が出力されるか確認 |
| `src/dedupe.py` | 既出案件管理 | `output/seen_jobs.json` が実行後に生成・更新されるか確認 |
| `src/analyzer.py` | Claude API判定ロジック | `judge_job()` に手元のJobListingを渡し、Judgementが返るか単体で確認 |
| `src/cost_calculator.py` | コスト・粗利計算 | `parse_reward_yen("3,000円〜5,000円")` 等をREPLで確認 |
| `src/report.py` | レポート出力 | ダミーの`ReportRow`リストを渡し、CSV/Excelが生成されるか確認 |
| `runner.py` | 全体のオーケストレーション(実行トリガーとロジックの結合点) | 上記を通した`python runner.py`のフル実行 |

## 出力レポートの列

案件名 / URL / 報酬額 / 想定トークン数 / 想定コスト / 粗利益 / 粗利率(%) / Claude対応可否 / 判定理由

## 将来のClaude Cowork移植について

`src/analyzer.py` の `judge_job()` は「JobListingを受け取りJudgementを返す」純粋な
ロジックとして実装しており、`runner.py`(実行トリガー)から独立しています。
Cowork定期タスクへ移植する際は、`judge_job()` をそのまま呼び出す形で移行できます。
