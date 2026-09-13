"""設定ファイル(config.yaml)の読み込み。"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Category:
    name: str
    url: str


@dataclass(frozen=True)
class ModelPricing:
    input_per_mtok: float
    output_per_mtok: float


@dataclass(frozen=True)
class Config:
    categories: list[Category]
    selectors: dict[str, str]
    scraping: dict[str, Any]
    analysis_model: str
    max_body_chars: int
    pricing: dict[str, ModelPricing]
    usd_jpy_rate: float
    output_dir: Path
    output_formats: list[str]
    dedupe_enabled: bool
    dedupe_cache_file: Path

    def pricing_for(self, model: str) -> ModelPricing:
        try:
            return self.pricing[model]
        except KeyError:
            raise ValueError(
                f"config.yaml の pricing に '{model}' の単価が設定されていません。"
            ) from None


def load_config(path: str | Path = "config.yaml") -> Config:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))

    categories = [Category(name=c["name"], url=c["url"]) for c in raw["categories"]]
    pricing = {
        model: ModelPricing(**rates) for model, rates in raw["pricing"].items()
    }

    return Config(
        categories=categories,
        selectors=raw["selectors"],
        scraping=raw["scraping"],
        analysis_model=raw["analysis"]["model"],
        max_body_chars=raw["analysis"]["max_body_chars"],
        pricing=pricing,
        usd_jpy_rate=raw["usd_jpy_rate"],
        output_dir=Path(raw["output"]["dir"]),
        output_formats=raw["output"]["formats"],
        dedupe_enabled=raw["dedupe"]["enabled"],
        dedupe_cache_file=Path(raw["dedupe"]["cache_file"]),
    )
