"""Claude APIによる案件判定ロジック。

このモジュールは「案件本文を受け取り、判定結果を返す」純粋なロジックのみを持ち、
いつ・どの頻度で呼び出すか(実行トリガー)には関知しない。
将来Claude Cowork定期タスクへ移植する際は、この judge_job() をそのまま呼び出せる。
"""
from __future__ import annotations

import anthropic
from pydantic import BaseModel, Field

from src.models import JobListing, Judgement

SYSTEM_PROMPT = (
    "あなたはクラウドソーシング案件の実行可能性を判定するアシスタントです。"
    "与えられた案件のタイトルと本文だけを根拠に、Claude(AIアシスタント)が"
    "人間の追加作業(電話・訪問・現物確認・第三者との交渉等)なしに、"
    "テキストの読み書きだけで単独完結できる作業かどうかを判定してください。"
    "画像生成、動画編集、専門知識を要する法的助言、継続的な人間対応が"
    "必要な案件はNoと判定してください。"
)


class _JudgementSchema(BaseModel):
    can_complete_alone: bool = Field(description="Claude単独で完結できる作業ならtrue")
    reason: str = Field(description="判定理由。日本語で1〜2文")
    estimated_input_tokens: int = Field(description="Claude APIへの想定入力トークン数")
    estimated_output_tokens: int = Field(description="Claude APIからの想定出力トークン数")
    estimated_work_minutes: int = Field(description="人間が最終確認するまでの想定作業時間(分)")


class AnalysisError(Exception):
    """Claude API呼び出し・判定に失敗した場合に送出。"""


def judge_job(
    client: anthropic.Anthropic,
    model: str,
    job: JobListing,
    max_body_chars: int,
) -> Judgement:
    body = job.body[:max_body_chars]
    user_content = (
        f"# 案件タイトル\n{job.title}\n\n"
        f"# 案件形式\n{job.job_type}\n\n"
        f"# 案件本文\n{body}"
    )

    try:
        response = client.messages.parse(
            model=model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
            output_format=_JudgementSchema,
        )
    except anthropic.BadRequestError as e:
        raise AnalysisError(f"リクエスト不正: {e.message}") from e
    except anthropic.RateLimitError as e:
        raise AnalysisError("レート制限に達しました。時間をおいて再実行してください。") from e
    except anthropic.APIStatusError as e:
        raise AnalysisError(f"Claude APIエラー(status={e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise AnalysisError("Claude APIへの接続に失敗しました。") from e

    parsed = response.parsed_output
    return Judgement(
        can_complete_alone=parsed.can_complete_alone,
        reason=parsed.reason,
        estimated_input_tokens=parsed.estimated_input_tokens,
        estimated_output_tokens=parsed.estimated_output_tokens,
        estimated_work_minutes=parsed.estimated_work_minutes,
    )
