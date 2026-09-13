"""robots.txt確認ユーティリティ。

アクセス前に対象URLがrobots.txtで許可されているかを確認する。
"""
from __future__ import annotations

from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser


class RobotsChecker:
    """ドメインごとにrobots.txtを取得・キャッシュし、可否を判定する。"""

    def __init__(self, user_agent: str) -> None:
        self._user_agent = user_agent
        self._parsers: dict[str, RobotFileParser] = {}

    def _parser_for(self, url: str) -> RobotFileParser:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._parsers:
            parser = RobotFileParser()
            parser.set_url(f"{origin}/robots.txt")
            parser.read()
            self._parsers[origin] = parser
        return self._parsers[origin]

    def is_allowed(self, url: str) -> bool:
        try:
            parser = self._parser_for(url)
        except Exception:
            # robots.txtが取得できない場合は安全側に倒し、アクセスを許可しない。
            return False
        return parser.can_fetch(self._user_agent, url)
