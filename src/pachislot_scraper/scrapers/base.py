"""スクレイパー基底クラスとレジストリ.

対象ホールごとに BaseScraper を継承し、`@register("<name>")` を付けると
CLI から `--hall <name>` で呼べるようになる。
"""

from __future__ import annotations

import abc
from collections.abc import Callable
from datetime import date as _date

from ..http_client import HttpConfig, PoliteClient
from ..models import ScrapeResult

_REGISTRY: dict[str, type[BaseScraper]] = {}


def register(name: str) -> Callable[[type[BaseScraper]], type[BaseScraper]]:
    def deco(cls: type[BaseScraper]) -> type[BaseScraper]:
        cls.name = name
        _REGISTRY[name] = cls
        return cls

    return deco


def get_scraper(name: str, **kwargs) -> BaseScraper:
    if name not in _REGISTRY:
        raise KeyError(
            f"未登録のスクレイパー: {name!r}. 利用可能: {available_scrapers()}"
        )
    return _REGISTRY[name](**kwargs)


def available_scrapers() -> list[str]:
    return sorted(_REGISTRY)


class BaseScraper(abc.ABC):
    """ホール公式データ用スクレイパーの共通インターフェース。"""

    name: str = "base"

    def __init__(self, http_config: HttpConfig | None = None) -> None:
        self.client = PoliteClient(http_config)

    @abc.abstractmethod
    def scrape(self, play_date: _date) -> ScrapeResult:
        """指定日の店舗データを取得し、正規化 ScrapeResult を返す。

        実装の責務:
          1. 対象日の台データページ（一覧＋各台のスランプ）を取得
          2. models.py の dataclass へ正規化
          3. 当たり間ハマりG数 (BonusEvent.games_since_prev) を必ず埋める
        """
        raise NotImplementedError
