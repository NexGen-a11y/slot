"""ハイエナ分析.

大当り履歴（BonusEvent の games_since_prev = 当たり間ハマりG数）の分布から、
機種ごとの「狙い目G数」を統計的に評価する。

基本アイデア:
  ある G 数まで回っている台を拾ったとき、そこから当たりまでに
  さらに何G 必要か（＝残りG数の期待値）を過去分布から推定する。
  天井のある機種では、深いハマりほど残りG数が短く期待値が高い。

ここでは外部依存なし（numpy 不要）で動く軽量な集計を実装する。
より高度な期待値算出（機械割・コイン単価を絡めた円換算）は
ceiling / payout データが揃ってから拡張する。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..models import BonusEvent


@dataclass
class Bucket:
    """あるハマりG数帯の集計。"""

    lower: int
    upper: int
    reached: int = 0          # この帯「まで」到達したサンプル数
    hit_within: int = 0       # この帯の中で当たったサンプル数

    @property
    def hit_rate(self) -> float:
        """この帯に到達した台が、この帯の中で当たる割合。"""
        return self.hit_within / self.reached if self.reached else 0.0

    @property
    def label(self) -> str:
        return f"{self.lower}-{self.upper}G"


@dataclass
class HyenaResult:
    """1 機種のハイエナ分析結果。"""

    machine_id: str
    sample_size: int                       # 当たり履歴の総数
    mean_gap: float                        # 平均ハマりG数
    max_gap: int                           # 最大ハマりG数（≒天井の目安）
    buckets: list[Bucket] = field(default_factory=list)
    recommended_border: int | None = None  # 推奨ボーダーG数

    def report(self) -> str:
        lines = [
            f"■ 機種: {self.machine_id}",
            f"  サンプル数(当たり): {self.sample_size}",
            f"  平均ハマり: {self.mean_gap:.0f}G / 最大: {self.max_gap}G",
        ]
        if self.recommended_border is not None:
            lines.append(f"  推奨ボーダー: {self.recommended_border}G 以上で狙い目")
        lines.append("  G数帯ごとの直近到達→当たり率:")
        for b in self.buckets:
            bar = "█" * int(b.hit_rate * 20)
            lines.append(f"    {b.label:>12}: {b.hit_rate * 100:5.1f}% ({b.hit_within}/{b.reached}) {bar}")
        return "\n".join(lines)


def analyze_hyena(
    events: list[BonusEvent],
    machine_id: str,
    bucket_size: int = 200,
    max_games: int = 2000,
    border_hit_rate: float = 0.5,
) -> HyenaResult:
    """当たり履歴からハイエナ狙い目を算出する。

    Args:
        events: 対象機種の BonusEvent 群（複数店舗・複数日を混ぜてよい）
        machine_id: 対象機種キー
        bucket_size: G数帯の幅（デフォルト 200G）
        max_games: 集計する上限G数
        border_hit_rate: この到達→当たり率を超える最初の帯をボーダー候補とする

    Returns:
        HyenaResult
    """
    gaps = [
        e.games_since_prev
        for e in events
        if e.machine_id == machine_id and e.games_since_prev is not None
    ]
    if not gaps:
        return HyenaResult(machine_id=machine_id, sample_size=0, mean_gap=0.0, max_gap=0)

    n = len(gaps)
    mean_gap = sum(gaps) / n
    max_gap = max(gaps)

    # G数帯を作る
    edges = list(range(0, max_games + bucket_size, bucket_size))
    buckets = [Bucket(lower=edges[i], upper=edges[i + 1]) for i in range(len(edges) - 1)]

    # 各当たりについて:
    #   その台は少なくとも「当たったG数」の帯まで到達している。
    #   到達した各帯で reached++、実際に当たった帯で hit_within++。
    for g in gaps:
        for b in buckets:
            if g >= b.lower:            # この帯の下限までは到達している
                b.reached += 1
                if g < b.upper:         # この帯の中で当たった
                    b.hit_within += 1
                    break               # それ以降の帯には到達していない

    # ボーダー: 到達→当たり率が閾値を初めて超える帯の下限
    recommended: int | None = None
    for b in buckets:
        if b.reached > 0 and b.hit_rate >= border_hit_rate:
            recommended = b.lower
            break

    return HyenaResult(
        machine_id=machine_id,
        sample_size=n,
        mean_gap=mean_gap,
        max_gap=max_gap,
        buckets=buckets,
        recommended_border=recommended,
    )
