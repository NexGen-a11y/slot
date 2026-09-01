"""サンプルのホール公式データ・スクレイパー（構造の雛形）.

実サイトが決まるまでのリファレンス実装。
ローカルの HTML フィクスチャ（または base_url）からデータを取得し、
正規化モデルへ変換する一連の流れを示す。

実ホールを追加するときは、このファイルをコピーして:
  * URL の組み立て
  * BeautifulSoup のセレクタ
  * 「当たり間ハマりG数」の抽出方法
を実データに合わせて差し替える。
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


def _to_int(text: str | None) -> int | None:
    if text is None:
        return None
    m = re.search(r"-?\d+", text.replace(",", ""))
    return int(m.group()) if m else None


def _machine_id(name: str) -> str:
    """機種名を安定キーへ正規化（全角空白除去・小文字化など簡易版）。"""
    key = re.sub(r"\s+", "", name).lower()
    return key


@register("example_hall")
class ExampleHallScraper(BaseScraper):
    """ローカルフィクスチャ / URL から台データを取得するサンプル。"""

    def __init__(self, base_url: str | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.base_url = base_url  # 実サイトなら "https://.../data" 等

    def _fetch_html(self, play_date: _date) -> str:
        if self.base_url:
            url = f"{self.base_url}?date={play_date.isoformat()}"
            return self.client.get(url).text
        # base_url 未設定ならフィクスチャを読む（オフラインでも全体が動く）
        fixture = FIXTURE_DIR / f"example_hall_{play_date.strftime('%Y%m%d')}.html"
        if not fixture.exists():
            raise FileNotFoundError(
                f"フィクスチャが見つかりません: {fixture} "
                "(base_url を設定するか、対象日のサンプルを用意してください)"
            )
        return fixture.read_text(encoding="utf-8")

    def scrape(self, play_date: _date) -> ScrapeResult:
        html = self._fetch_html(play_date)
        return self.parse(html, play_date)

    # -- パース本体（テストしやすいよう HTML 文字列を受け取る） -------------
    def parse(self, html: str, play_date: _date) -> ScrapeResult:
        soup = BeautifulSoup(html, "lxml")

        meta = soup.select_one(".hall-meta")
        hall = Hall(
            hall_id=(meta.get("data-hall-id") if meta else None) or "example-001",
            name=soup.select_one(".hall-name").get_text(strip=True)
            if soup.select_one(".hall-name")
            else "サンプルホール",
            prefecture=(meta.get("data-prefecture") if meta else "") or "",
            source=self.name,
        )

        result = ScrapeResult(hall=hall)
        seen_machines: dict[str, Machine] = {}

        for row in soup.select("tr.unit"):
            dai = row.get("data-dai", "").strip()
            mname = row.get("data-machine", "").strip()
            if not dai or not mname:
                continue
            mid = _machine_id(mname)

            # 機種マスタ（初出のみ登録）
            if mid not in seen_machines:
                mtype = row.get("data-type", "UNKNOWN")
                try:
                    machine_type = MachineType(mtype)
                except ValueError:
                    machine_type = MachineType.UNKNOWN
                seen_machines[mid] = Machine(
                    machine_id=mid,
                    name=mname,
                    machine_type=machine_type,
                    ceiling_games=_to_int(row.get("data-ceiling")),
                )

            # 台マスタ
            result.units.append(Unit(hall_id=hall.hall_id, dai_number=dai, machine_id=mid))

            # 日別サマリー（td 列から）
            cells = [c.get_text(strip=True) for c in row.find_all("td")]
            # 列: 台番号, 機種, 総G数, BB, RB, ART, 差枚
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
                )
            )

            # 大当り履歴（ハイエナ分析の本命）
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
