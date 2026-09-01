"""キング3久山店（キング久山）用スクレイパー.

実データの流れ（2026-09 時点で実サイトを確認済み）:

  1. 店舗の入口ページ（公式）
       https://nisshin-kanko.co.jp/jackpot/
     ここに「台情報データ公開サービス」の案内があり、店舗ごとの
     データページ（P'sCUBE ホスティングの P-town/DMM データ）へ
     リンクしている。リンク先はメンテ等で c 番号が変わり得るため、
     **入口ページを取得して「久山」を含む店舗リンクを動的に解決** する。

  2. 台情報データページ（実データ本体 / P'sCUBE）
       https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764902/
     ※ c764902 = キング3久山店1700（入口ページの img alt で確認）
        c764901 = キング2 / c764903 = 那珂川キング本店1500

既知の制約（実測）:
  - pscube.jp は Cloudflare 配下で、データセンター/クラウドの egress IP
    からのアクセスには bot チャレンジ（「お知らせ / メンテナンス」ページ、
    HTTP 403）を返す。住宅回線など正規のブラウザ環境からは表示できるが、
    本リポジトリの実行環境（クラウド）からは 403 になる。
  - pscube.jp の robots.txt は `ClaudeBot` を Disallow: / としている。
    汎用 UA（`User-agent: *`）は Allow: / だが、content-signal で
    `ai-train=no, use=reference` を宣言している。取得は reference 目的
    （個人のハイエナ分析）に限り、レート制限・robots を厳守すること。

このため、環境から pscube を直接取得できない場合は SourceBlockedError を
送出する。取得できたブラウザ環境で保存した HTML（tests/fixtures または
--html 指定）を渡せば、同じパーサーでオフライン解析できる。
"""

from __future__ import annotations

import re
from datetime import date as _date
from pathlib import Path

from bs4 import BeautifulSoup

from ..models import (
    BonusEvent,
    BonusType,
    DailyRecord,
    Hall,
    Machine,
    MachineType,
    ScrapeResult,
    Unit,
)
from .base import BaseScraper, register

JACKPOT_URL = "https://nisshin-kanko.co.jp/jackpot/"
# 入口ページで解決できなかった場合のフォールバック（2026-09 実測値）。
FALLBACK_PSCUBE_URL = "https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764902/"
HALL_KEYWORD = "久山"

HALL_ID = "king-hisayama"
HALL_NAME = "キング3久山店1700"

FIXTURE_DIR = Path(__file__).resolve().parents[3] / "tests" / "fixtures"


class SourceBlockedError(RuntimeError):
    """データ本体（pscube）へのアクセスが bot 対策等でブロックされた。"""


def _to_int(text: str | None) -> int | None:
    if text is None:
        return None
    m = re.search(r"-?\d[\d,]*", text)
    return int(m.group().replace(",", "")) if m else None


def _machine_id(name: str) -> str:
    return re.sub(r"\s+", "", name).lower()


def _looks_like_cloudflare_block(html: str) -> bool:
    """pscube の Cloudflare ブロック/メンテナンス画面かを判定。"""
    markers = (
        "challenge-platform",           # Cloudflare JS チャレンジ
        "メンテナンス",
        "アクセス集中",
        "内部サーバエラー",
    )
    has_marker = any(m in html for m in markers)
    # 実データには必ず店舗名か台番号表が出る。無ければブロックとみなす。
    has_data = ("台番号" in html) or ("大当り" in html) or ("スランプ" in html)
    return has_marker and not has_data


@register("king_hisayama")
class KingHisayamaScraper(BaseScraper):
    """キング久山の実データ・スクレイパー。

    Parameters
    ----------
    html_path:
        指定すると pscube を取得せず、保存済み HTML を解析する
        （Cloudflare で取得できない環境向けのオフライン経路）。
    pscube_url:
        データページ URL を明示指定（省略時は入口ページから解決）。
    """

    def __init__(
        self,
        html_path: str | Path | None = None,
        pscube_url: str | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.html_path = Path(html_path) if html_path else None
        self.pscube_url = pscube_url

    # -- 入口ページから店舗データ URL を解決 ---------------------------
    def discover_pscube_url(self, jackpot_html: str) -> str:
        """入口ページ HTML から「久山」店舗の pscube データ URL を返す。"""
        soup = BeautifulSoup(jackpot_html, "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "pscube.jp" not in href:
                continue
            img = a.find("img")
            label = (img.get("alt") if img else "") or a.get_text(strip=True)
            if HALL_KEYWORD in label:
                return href
        raise LookupError(
            f"入口ページに『{HALL_KEYWORD}』を含む pscube リンクが見つかりません"
        )

    # -- 取得 ----------------------------------------------------------
    def _load_pscube_html(self, play_date: _date) -> str:
        # 1) 明示指定 or フィクスチャ（オフライン経路）
        path = self.html_path
        if path is None:
            candidate = FIXTURE_DIR / (
                f"king_hisayama_pscube_{play_date.strftime('%Y%m%d')}.html"
            )
            if candidate.exists():
                path = candidate
        if path is not None:
            return path.read_text(encoding="utf-8")

        # 2) ライブ取得: 入口ページ → データ URL 解決 → pscube 取得
        url = self.pscube_url
        if url is None:
            try:
                jackpot = self.client.get(JACKPOT_URL).text
                url = self.discover_pscube_url(jackpot)
            except LookupError:
                url = FALLBACK_PSCUBE_URL

        blocked_msg = (
            "pscube.jp が Cloudflare の bot 対策でブロックしています "
            f"(url={url})。この実行環境の egress IP はデータセンター扱いの"
            "ため 403 になります。正規のブラウザ環境で表示・保存した HTML を "
            "tests/fixtures/king_hisayama_pscube_YYYYMMDD.html に置くか、"
            "--html で渡してください。"
        )
        try:
            html = self.client.get(url).text
        except RuntimeError as exc:  # 403 等でリトライ尽き → ブロック扱い
            raise SourceBlockedError(blocked_msg) from exc
        if _looks_like_cloudflare_block(html):
            raise SourceBlockedError(blocked_msg)
        return html

    def scrape(self, play_date: _date) -> ScrapeResult:
        html = self._load_pscube_html(play_date)
        return self.parse(html, play_date)

    # -- パース --------------------------------------------------------
    def parse(self, html: str, play_date: _date) -> ScrapeResult:
        """pscube（P-town/DMM）の台データ HTML を正規化モデルへ変換。

        pscube の実 DOM は Cloudflare により本環境から確認できていない。
        実ページを保存でき次第、以下のセレクタを実データに合わせて確定する。
        構造が想定と違えば黙って空データを返さず、明示的に失敗させる。
        """
        soup = BeautifulSoup(html, "lxml")
        hall = Hall(
            hall_id=HALL_ID,
            name=HALL_NAME,
            prefecture="福岡県",
            address="福岡県糟屋郡久山町",
            source=self.name,
        )
        result = ScrapeResult(hall=hall)

        rows = soup.select("table tr[data-dai], tr.unit, tr[data-unit]")
        if not rows:
            raise NotImplementedError(
                "pscube の台データ表を特定できませんでした。実ページを保存した "
                "HTML で DOM 構造を確認し、parse() のセレクタを確定してください。"
            )

        seen: dict[str, Machine] = {}
        for row in rows:
            dai = (row.get("data-dai") or "").strip()
            mname = (row.get("data-machine") or "").strip()
            if not dai or not mname:
                continue
            mid = _machine_id(mname)
            if mid not in seen:
                seen[mid] = Machine(
                    machine_id=mid,
                    name=mname,
                    machine_type=MachineType.UNKNOWN,
                    ceiling_games=_to_int(row.get("data-ceiling")),
                )
            result.units.append(Unit(hall_id=HALL_ID, dai_number=dai, machine_id=mid))

            cells = [c.get_text(strip=True) for c in row.find_all("td")]
            result.daily_records.append(
                DailyRecord(
                    hall_id=HALL_ID,
                    dai_number=dai,
                    machine_id=mid,
                    play_date=play_date,
                    total_games=_to_int(cells[2]) if len(cells) > 2 else None,
                    bb_count=_to_int(cells[3]) if len(cells) > 3 else None,
                    rb_count=_to_int(cells[4]) if len(cells) > 4 else None,
                    art_count=_to_int(cells[5]) if len(cells) > 5 else None,
                    diff_coins=_to_int(cells[6]) if len(cells) > 6 else None,
                )
            )

            history = row.get("data-history", "")
            gaps = [_to_int(x) for x in history.split(",") if x.strip()]
            for i, gap in enumerate(gaps, start=1):
                if gap is None:
                    continue
                result.bonus_events.append(
                    BonusEvent(
                        hall_id=HALL_ID,
                        dai_number=dai,
                        machine_id=mid,
                        play_date=play_date,
                        seq_no=i,
                        games_since_prev=gap,
                        bonus_type=BonusType.UNKNOWN,
                    )
                )

        result.machines = list(seen.values())
        return result
