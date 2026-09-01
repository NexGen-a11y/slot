"""正規化データモデル.

スクレイパーは対象サイトの HTML/JSON を、この dataclass 群に変換する。
保存(storage) と分析(analysis) はこの共通モデルだけに依存するため、
対象ホールが増えてもスクレイパーを追加するだけで済む。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date as _date
from enum import Enum


class MachineType(str, Enum):
    """機種のタイプ。天井・ゾーンの考え方が変わるので分類しておく。"""

    AT = "AT"          # AT機（G数天井が多い）
    ART = "ART"        # ART機
    A_TYPE = "A_TYPE"  # ノーマルタイプ（天井なしが多い）
    ATYPE_PLUS = "A_PLUS_AT"  # A+AT
    UNKNOWN = "UNKNOWN"


class BonusType(str, Enum):
    """当たりの種別。スランプ解析での重み付けに使う。"""

    BIG = "BIG"
    REG = "REG"
    ART = "ART"
    AT = "AT"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Hall:
    """店舗マスタ."""

    hall_id: str          # サイト内の店舗識別子（安定キー）
    name: str
    prefecture: str = ""
    address: str = ""
    source: str = ""      # どのスクレイパー由来か（例: "example_hall"）


@dataclass(frozen=True)
class Machine:
    """機種マスタ. 天井/ゾーンのスペックはハイエナ判定の基準になる。"""

    machine_id: str       # 正規化した機種キー（例: "myjuggler_5"）
    name: str
    maker: str = ""
    machine_type: MachineType = MachineType.UNKNOWN
    ceiling_games: int | None = None   # 天井G数（無い機種は None）


@dataclass(frozen=True)
class Unit:
    """台マスタ（店舗×機種×台番号の個体）."""

    hall_id: str
    dai_number: str       # 台番号
    machine_id: str

    @property
    def unit_id(self) -> str:
        return f"{self.hall_id}:{self.dai_number}"


@dataclass
class DailyRecord:
    """日別サマリー（1台1日の集計）."""

    hall_id: str
    dai_number: str
    machine_id: str
    play_date: _date
    total_games: int | None = None      # 総ゲーム数
    bb_count: int | None = None         # BIG 回数
    rb_count: int | None = None         # REG 回数
    art_count: int | None = None        # ART/AT 回数
    diff_coins: int | None = None       # 差枚
    max_medals: int | None = None       # 最大出玉

    @property
    def unit_id(self) -> str:
        return f"{self.hall_id}:{self.dai_number}"


@dataclass
class BonusEvent:
    """大当り履歴の 1 レコード（＝スランプ上の 1 当たり）.

    ハイエナ分析の中心データ。`games_since_prev` が「当たり間のハマりG数」で、
    この分布から天井到達率・ゾーン・ボーダーG数を導く。
    """

    hall_id: str
    dai_number: str
    machine_id: str
    play_date: _date
    seq_no: int                     # その日の何回目の当たりか（1始まり）
    games_since_prev: int | None = None   # 前回当たりからのハマりG数
    bonus_type: BonusType = BonusType.UNKNOWN
    payout: int | None = None       # その当たりでの獲得枚数（取れれば）

    @property
    def unit_id(self) -> str:
        return f"{self.hall_id}:{self.dai_number}"


@dataclass
class ScrapeResult:
    """1 回のスクレイピングで得られた正規化データの束."""

    hall: Hall
    machines: list[Machine] = field(default_factory=list)
    units: list[Unit] = field(default_factory=list)
    daily_records: list[DailyRecord] = field(default_factory=list)
    bonus_events: list[BonusEvent] = field(default_factory=list)

    def summary(self) -> str:
        return (
            f"[{self.hall.name}] machines={len(self.machines)} "
            f"units={len(self.units)} daily={len(self.daily_records)} "
            f"bonus_events={len(self.bonus_events)}"
        )
