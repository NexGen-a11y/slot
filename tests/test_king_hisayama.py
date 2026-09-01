"""キング久山スクレイパーのテスト。

入口ページ（nisshin-kanko の実 HTML）からのデータ URL 解決と、
pscube の Cloudflare ブロック検知を、実データのフィクスチャで検証する。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from pachislot_scraper.scrapers import get_scraper
from pachislot_scraper.scrapers.king_hisayama import (
    KingHisayamaScraper,
    SourceBlockedError,
    _looks_like_cloudflare_block,
)

FIXTURES = Path(__file__).parent / "fixtures"
PLAY_DATE = date(2026, 9, 1)


def test_registered():
    assert isinstance(get_scraper("king_hisayama"), KingHisayamaScraper)


def test_discover_pscube_url_from_real_jackpot_page():
    """実際の nisshin-kanko 入口ページから久山のデータ URL を解決できる。"""
    html = (FIXTURES / "king_hisayama_jackpot.html").read_text(encoding="utf-8")
    url = KingHisayamaScraper().discover_pscube_url(html)
    # 2026-09 実測: 久山 = c764902
    assert url == "https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764902/"


def test_cloudflare_block_is_detected():
    block = (
        "<html><head><title>500 - 内部サーバエラー</title></head>"
        "<body>メンテナンスしております"
        "<script src='/cdn-cgi/challenge-platform/scripts/jsd/main.js'></script>"
        "</body></html>"
    )
    assert _looks_like_cloudflare_block(block) is True
    # 実データ（台番号を含む）はブロック扱いしない
    assert _looks_like_cloudflare_block("<table><tr><td>台番号</td></tr></table>") is False


def test_scrape_raises_clear_error_when_blocked(monkeypatch):
    """ライブ取得が Cloudflare ブロックなら SourceBlockedError を送出する。"""
    scraper = KingHisayamaScraper(
        pscube_url="https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764902/"
    )

    class _Resp:
        text = "メンテナンスしております challenge-platform"

    monkeypatch.setattr(scraper.client, "get", lambda url, **kw: _Resp())
    with pytest.raises(SourceBlockedError):
        scraper.scrape(PLAY_DATE)
