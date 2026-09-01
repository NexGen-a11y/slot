"""行儀の良い HTTP クライアント.

- robots.txt を尊重（デフォルトで従う）
- レート制限（デフォルト 1 req/秒、robots の Crawl-delay があれば優先）
- User-Agent 明示・リトライ
"""

from __future__ import annotations

import logging
import time
import urllib.robotparser
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import requests

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = "pachislot-scraper/0.1 (+data-analysis; contact via repo)"


@dataclass
class HttpConfig:
    user_agent: str = DEFAULT_USER_AGENT
    min_interval_sec: float = 1.0     # 最低アクセス間隔
    timeout_sec: float = 20.0
    max_retries: int = 3
    respect_robots: bool = True


class PoliteClient:
    """1 ドメインに対してレート制御しながら取得するクライアント。"""

    def __init__(self, config: HttpConfig | None = None) -> None:
        self.config = config or HttpConfig()
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": self.config.user_agent})
        self._last_request_at: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    # -- robots ---------------------------------------------------------
    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser | None:
        if not self.config.respect_robots:
            return None
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            robots_url = urljoin(origin, "/robots.txt")
            try:
                resp = self._session.get(robots_url, timeout=self.config.timeout_sec)
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                else:
                    rp = None  # robots が無ければ制限なしとみなす
            except requests.RequestException:
                logger.warning("robots.txt の取得に失敗: %s", robots_url)
                rp = None
            self._robots[origin] = rp
        return self._robots[origin]

    def can_fetch(self, url: str) -> bool:
        rp = self._robots_for(url)
        if rp is None:
            return True
        return rp.can_fetch(self.config.user_agent, url)

    def _crawl_delay(self, url: str) -> float:
        rp = self._robots_for(url)
        if rp is None:
            return self.config.min_interval_sec
        delay = rp.crawl_delay(self.config.user_agent)
        if delay is None:
            return self.config.min_interval_sec
        return max(float(delay), self.config.min_interval_sec)

    # -- fetch ----------------------------------------------------------
    def _throttle(self, url: str) -> None:
        origin = urlparse(url).netloc
        delay = self._crawl_delay(url)
        last = self._last_request_at.get(origin)
        if last is not None:
            wait = delay - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_request_at[origin] = time.monotonic()

    def get(self, url: str, **kwargs) -> requests.Response:
        """robots 確認 → レート制御 → リトライ付き GET。"""
        if not self.can_fetch(url):
            raise PermissionError(f"robots.txt により取得が許可されていません: {url}")

        last_exc: Exception | None = None
        for attempt in range(1, self.config.max_retries + 1):
            self._throttle(url)
            try:
                resp = self._session.get(url, timeout=self.config.timeout_sec, **kwargs)
                resp.raise_for_status()
                return resp
            except requests.RequestException as exc:
                last_exc = exc
                backoff = 2 ** (attempt - 1)
                logger.warning("GET 失敗 (%d/%d) %s: %s — %ss 後に再試行",
                               attempt, self.config.max_retries, url, exc, backoff)
                time.sleep(backoff)
        raise RuntimeError(f"GET に失敗しました: {url}") from last_exc
