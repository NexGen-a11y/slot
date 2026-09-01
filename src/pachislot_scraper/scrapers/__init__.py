"""スクレイパー群. 対象ホールごとに BaseScraper を実装して登録する。"""

from __future__ import annotations

# 実装済みスクレイパーをここで import して登録を発火させる
from . import example_hall  # noqa: F401
from . import king_hisayama  # noqa: F401
from .base import BaseScraper, available_scrapers, get_scraper, register

__all__ = ["BaseScraper", "available_scrapers", "get_scraper", "register"]
