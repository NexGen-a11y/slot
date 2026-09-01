"""BigQuery ロード（google-cloud-bigquery が入っていれば有効）.

依存を optional にしているので、未インストールでも import 自体は通る。
実際にロードする時だけ google-cloud-bigquery が必要。
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date as _date

from ..models import BonusType, ScrapeResult


def _row_to_dict(row: object) -> dict:
    d = asdict(row) if hasattr(row, "__dataclass_fields__") else dict(row)
    if hasattr(row, "unit_id"):
        d.setdefault("unit_id", row.unit_id)
    # BigQuery 用に型を正規化
    for k, v in list(d.items()):
        if isinstance(v, _date):
            d[k] = v.isoformat()
        elif isinstance(v, BonusType) or hasattr(v, "value"):
            d[k] = v.value
    return d


class BigQueryLoader:
    """ScrapeResult を BigQuery の各テーブルへ insert する。"""

    def __init__(self, project: str, dataset: str) -> None:
        try:
            from google.cloud import bigquery
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "google-cloud-bigquery が必要です: pip install '.[bigquery]'"
            ) from exc
        self._bq = bigquery
        self.client = bigquery.Client(project=project)
        self.project = project
        self.dataset = dataset

    def _table(self, name: str) -> str:
        return f"{self.project}.{self.dataset}.{name}"

    def load(self, result: ScrapeResult) -> dict[str, int]:
        """テーブルごとに insert し、件数を返す。"""
        tables = {
            "halls": [result.hall],
            "machines": result.machines,
            "units": result.units,
            "daily_records": result.daily_records,
            "bonus_history": result.bonus_events,
        }
        counts: dict[str, int] = {}
        for name, rows in tables.items():
            if not rows:
                counts[name] = 0
                continue
            payload = [_row_to_dict(r) for r in rows]
            errors = self.client.insert_rows_json(self._table(name), payload)
            if errors:
                raise RuntimeError(f"{name} への insert に失敗: {errors}")
            counts[name] = len(payload)
        return counts
