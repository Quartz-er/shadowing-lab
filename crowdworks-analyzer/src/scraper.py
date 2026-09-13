"""公開の案件一覧ページを取得・解析するモジュール。

- ログイン不要で閲覧できる公開ページのみを対象とする
- リクエスト前に必ずrobots.txtで許可を確認する
- 同一ドメインへの連続アクセスは request_interval_sec だけ間隔を空ける
- クライアント名・連絡先等の個人情報は抽出しない
"""
from __future__ import annotations

import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from src.models import JobListing
from src.robots import RobotsChecker


class BlockedByRobotsError(Exception):
    """robots.txtにより対象URLへのアクセスが許可されていない場合に送出。"""


class Scraper:
    def __init__(
        self,
        selectors: dict[str, str],
        user_agent: str,
        request_interval_sec: float,
        request_timeout_sec: float,
        max_pages_per_category: int,
        respect_robots_txt: bool,
        fetch_detail_page: bool,
    ) -> None:
        self._selectors = selectors
        self._headers = {"User-Agent": user_agent}
        self._interval = request_interval_sec
        self._timeout = request_timeout_sec
        self._max_pages = max_pages_per_category
        self._respect_robots = respect_robots_txt
        self._fetch_detail_page = fetch_detail_page
        self._robots = RobotsChecker(user_agent)
        self._last_request_at: float = 0.0

    def _throttled_get(self, url: str) -> str:
        if self._respect_robots and not self._robots.is_allowed(url):
            raise BlockedByRobotsError(f"robots.txtにより許可されていません: {url}")

        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self._interval:
            time.sleep(self._interval - elapsed)

        response = requests.get(url, headers=self._headers, timeout=self._timeout)
        self._last_request_at = time.monotonic()
        response.raise_for_status()
        return response.text

    def fetch_category(self, category_name: str, list_url: str) -> list[JobListing]:
        """1カテゴリ分の案件一覧を、ページネーションを辿りながら取得する。"""
        listings: list[JobListing] = []
        url: str | None = list_url

        for _ in range(self._max_pages):
            if url is None:
                break
            try:
                html = self._throttled_get(url)
            except BlockedByRobotsError:
                raise
            except requests.RequestException:
                break

            soup = BeautifulSoup(html, "lxml")
            listings.extend(self._parse_list_page(soup, url, category_name))

            next_link = soup.select_one(self._selectors["next_page"])
            url = urljoin(url, next_link["href"]) if next_link and next_link.get("href") else None

        if self._fetch_detail_page:
            listings = [self._with_detail_body(job) for job in listings]

        return listings

    def _parse_list_page(self, soup: BeautifulSoup, base_url: str, category_name: str) -> list[JobListing]:
        listings: list[JobListing] = []
        for card in soup.select(self._selectors["job_card"]):
            title_el = card.select_one(self._selectors["title"])
            if title_el is None or not title_el.get("href"):
                continue

            reward_el = card.select_one(self._selectors["reward"])
            type_el = card.select_one(self._selectors["job_type"])
            body_el = card.select_one(self._selectors["body"])

            listings.append(
                JobListing(
                    category=category_name,
                    title=title_el.get_text(strip=True),
                    url=urljoin(base_url, title_el["href"]),
                    reward_text=reward_el.get_text(strip=True) if reward_el else "",
                    job_type=type_el.get_text(strip=True) if type_el else "",
                    body=body_el.get_text(strip=True) if body_el else "",
                )
            )
        return listings

    def _with_detail_body(self, job: JobListing) -> JobListing:
        try:
            html = self._throttled_get(job.url)
        except (BlockedByRobotsError, requests.RequestException):
            return job

        soup = BeautifulSoup(html, "lxml")
        body_el = soup.select_one(self._selectors["body"])
        if body_el is None:
            return job
        return JobListing(
            category=job.category,
            title=job.title,
            url=job.url,
            reward_text=job.reward_text,
            job_type=job.job_type,
            body=body_el.get_text(strip=True),
        )
