"""キング3久山店（キング久山）用スクレイパー.

対象店舗:
  * 店舗名 : キング3久山店1700（通称「キング久山」）
  * 運営   : 日新観光株式会社
  * 所在地 : 福岡県糟屋郡久山町
  * 規模   : スロット 約753台（福岡最大級）→ ハイエナ分析のサンプルが豊富

データソース:
  公式「台情報データ」ページ (https://nisshin-kanko.co.jp/jackpot/) は入口だけで、
  実データは PS Cube の外部サービス上で配信されている:

      https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764902/

  （c764902 = キング3久山店。c764901 = キング2、c764903 = 那珂川キング本店1500）

ネットワークについて:
  この Claude Code on the web 環境は Trusted ポリシーで、`nisshin-kanko.co.jp`
  以外への外部アクセスが egress プロキシでブロックされる（pscube.jp は 403）。
  ライブ取得するには、環境の Network access を Custom にして
  `www.pscube.jp` を許可ドメインに追加し、**新規セッション**で実行する
  （手順は docs/data-source.md 参照）。

  そのため本スクレイパーは example_hall と同じく:
    * base_url を渡せば実サイトから取得
    * 未設定ならローカルフィクスチャ（tests/fixtures/）から取得
  の二経路を持ち、オフラインでもパイプライン全体が動くようにしてある。

  ⚠️ pscube の実 HTML はまだ本環境から取得できていないため、下のセレクタは
  「台番号 / 機種 / 総G数 / BB / RB / ART / 差枚 / 大当り履歴」を持つ行ベースの
  想定レイアウトに対する暫定実装。ドメイン許可後に実 HTML で検証し、必要なら
  `_ROW_SELECTOR` と列マッピングを調整すること。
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

FIXTURE_DIR = Path(__file__).resolve().parents[3] / "tests" / "fixtures"

# PS Cube 上のキング3久山店データページ（店舗コード c764902）
DEFAULT_BASE_URL = "https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c764902/"

# base_url 省略と「明示的に None（＝フィクスチャ強制）」を区別するための番兵
_UNSET = object()

HALL_ID = "king-hisayama"
HALL_NAME = "キング3久山店1700"
HALL_PREFECTURE = "福岡県"
HALL_ADDRESS = "福岡県糟屋郡久山町"

# 想定レイアウトの行セレクタ（実 HTML 検証後に調整）
_ROW_SELECTOR = "tr.unit-row, tr[data-dai]"

# 機種名 → タイプの簡易判定（天井/ゾーンの考え方が変わるため）
_AT_HINT = re.compile(r"スマスロ|AT|北斗|モンキー|バジリスク|ヴァルヴレイヴ|エヴァ未来|番長")
_ATYPE_HINT = re.compile(r"ジャグラー|ハナハナ|ニューキング|バーサス|アイムジャグラー")


def _to_int(text: str | None) -> int | None:
    if text is None:
        return None
    m = re.search(r"-?\d+", text.replace(",", "").replace("＋", "").replace("－", "-"))
    return int(m.group()) if m else None


def _machine_id(name: str) -> str:
    """機種名を安定キーへ正規化（空白除去・小文字化）。"""
    return re.sub(r"\s+", "", name).lower()


def _guess_type(name: str, explicit: str | None) -> MachineType:
    if explicit:
        try:
            return MachineType(explicit)
        except ValueError:
            pass
    if _ATYPE_HINT.search(name):
        return MachineType.A_TYPE
    if _AT_HINT.search(name):
        return MachineType.AT
    return MachineType.UNKNOWN


@register("king_hisayama")
class KingHisayamaScraper(BaseScraper):
    """キング3久山店の台情報データを取得・正規化するスクレイパー。"""

    def __init__(self, base_url=_UNSET, **kwargs) -> None:
        super().__init__(**kwargs)
        # 省略時は実サイト(pscube)を既定に。base_url=None を明示するとフィクスチャ経路。
        if base_url is _UNSET:
            self.base_url: str | None = DEFAULT_BASE_URL
        else:
            self.base_url = base_url

    # -- 取得 ---------------------------------------------------------------
    def _fetch_html(self, play_date: _date) -> str:
        if self.base_url:
            # pscube は日付指定パラメータの実仕様が未確認のため、当日ページを取得。
            # 実 HTML 検証後、必要なら ?date= 等のクエリを付ける。
            return self.client.get(self.base_url).text
        fixture = FIXTURE_DIR / f"king_hisayama_{play_date.strftime('%Y%m%d')}.html"
        if not fixture.exists():
            raise FileNotFoundError(
                f"フィクスチャが見つかりません: {fixture} "
                "(base_url を設定して実サイトから取得するか、対象日のサンプルを用意してください)"
            )
        return fixture.read_text(encoding="utf-8")

    def scrape(self, play_date: _date) -> ScrapeResult:
        html = self._fetch_html(play_date)
        return self.parse(html, play_date)

    # -- パース（テストしやすいよう HTML 文字列を受け取る） -----------------
    def parse(self, html: str, play_date: _date) -> ScrapeResult:
        soup = BeautifulSoup(html, "lxml")

        hall = Hall(
            hall_id=HALL_ID,
            name=HALL_NAME,
            prefecture=HALL_PREFECTURE,
            address=HALL_ADDRESS,
            source=self.name,
        )
        result = ScrapeResult(hall=hall)
        seen_machines: dict[str, Machine] = {}

        for row in soup.select(_ROW_SELECTOR):
            dai = (row.get("data-dai") or "").strip()
            mname = (row.get("data-machine") or "").strip()
            if not dai or not mname:
                continue
            mid = _machine_id(mname)

            # 機種マスタ（初出のみ）
            if mid not in seen_machines:
                seen_machines[mid] = Machine(
                    machine_id=mid,
                    name=mname,
                    maker=(row.get("data-maker") or "").strip(),
                    machine_type=_guess_type(mname, row.get("data-type")),
                    ceiling_games=_to_int(row.get("data-ceiling")),
                )

            # 台マスタ
            result.units.append(
                Unit(hall_id=hall.hall_id, dai_number=dai, machine_id=mid)
            )

            # 日別サマリー: 列は 台番号, 機種, 総G数, BB, RB, ART, 差枚, 最大出玉
            cells = [c.get_text(strip=True) for c in row.find_all("td")]
            result.daily_records.append(
                DailyRecord(
                    hall_id=hall.hall_id,
                    dai_number=dai,
                    machine_id=mid,
                    play_date=play_date,
                    total_games=_to_int(cells[2]) if len(cells) > 2 else None,
                    bb_count=_to_int(cells[3]) if len(cells) > 3 else None,
                    rb_count=_to_int(cells[4]) if len(cells) > 4 else None,
                    art_count=_to_int(cells[5]) if len(cells) > 5 else None,
                    diff_coins=_to_int(cells[6]) if len(cells) > 6 else None,
                    max_medals=_to_int(cells[7]) if len(cells) > 7 else None,
                )
            )

            # 大当り履歴（ハイエナ分析の本命）: 当たり間ハマりG数をカンマ区切りで
            history = row.get("data-history", "")
            gaps = [_to_int(x) for x in history.split(",") if x.strip()]
            for i, gap in enumerate(gaps, start=1):
                if gap is None:
                    continue
                result.bonus_events.append(
                    BonusEvent(
                        hall_id=hall.hall_id,
                        dai_number=dai,
                        machine_id=mid,
                        play_date=play_date,
                        seq_no=i,
                        games_since_prev=gap,
                        bonus_type=BonusType.UNKNOWN,
                    )
                )

        result.machines = list(seen_machines.values())
        return result
