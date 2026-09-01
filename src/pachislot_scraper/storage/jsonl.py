"""ローカル JSONL 保存（BigQuery が無い環境でも動く土台）.

BigQuery へのロード前段のバッファも兼ねる。分析はここから読み直せる。
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date as _date
from pathlib import Path

from ..models import BonusEvent, BonusType, ScrapeResult


def _default(o: object):
    if isinstance(o, _date):
        return o.isoformat()
    if isinstance(o, BonusType):
        return o.value
    raise TypeError(f"serialize 不可: {type(o)}")


def save_jsonl(result: ScrapeResult, out_dir: str | Path) -> dict[str, Path]:
    """ScrapeResult をテーブルごとに JSONL 出力し、パスを返す。"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    tables = {
        "halls": [result.hall],
        "machines": result.machines,
        "units": result.units,
        "daily_records": result.daily_records,
        "bonus_history": result.bonus_events,
    }
    for name, rows in tables.items():
        path = out / f"{name}.jsonl"
        with path.open("a", encoding="utf-8") as f:
            for row in rows:
                d = asdict(row) if hasattr(row, "__dataclass_fields__") else dict(row)
                # unit_id など property は asdict に入らないので補完
                if hasattr(row, "unit_id"):
                    d.setdefault("unit_id", row.unit_id)
                f.write(json.dumps(d, ensure_ascii=False, default=_default) + "\n")
        paths[name] = path
    return paths


def load_bonus_events(path: str | Path) -> list[BonusEvent]:
    """bonus_history.jsonl を BonusEvent へ読み戻す（分析用）。"""
    events: list[BonusEvent] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        events.append(
            BonusEvent(
                hall_id=d["hall_id"],
                dai_number=d["dai_number"],
                machine_id=d["machine_id"],
                play_date=_date.fromisoformat(d["play_date"]),
                seq_no=d.get("seq_no", 0),
                games_since_prev=d.get("games_since_prev"),
                bonus_type=BonusType(d.get("bonus_type", "UNKNOWN")),
                payout=d.get("payout"),
            )
        )
    return events
