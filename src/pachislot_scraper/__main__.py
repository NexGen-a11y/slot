"""CLI エントリポイント.

  collect : ホールから収集し JSONL 保存
  load    : JSONL または収集結果を BigQuery へ
  analyze : 機種のハイエナ狙い目を算出
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime
from pathlib import Path

from .analysis import analyze_hyena
from .scrapers import available_scrapers, get_scraper
from .storage import load_bonus_events, save_jsonl

DEFAULT_DATA_DIR = Path("data")


def _parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def cmd_collect(args: argparse.Namespace) -> int:
    kwargs = {}
    if getattr(args, "html", None):
        kwargs["html_path"] = args.html
    scraper = get_scraper(args.hall, **kwargs)
    result = scraper.scrape(args.date)
    print(result.summary())
    out = Path(args.out) / args.date.isoformat()
    paths = save_jsonl(result, out)
    print(f"保存先: {out}")
    for name, p in paths.items():
        print(f"  {name}: {p}")
    return 0


def cmd_load(args: argparse.Namespace) -> int:
    from .scrapers import get_scraper as _get  # 遅延
    from .storage.bigquery import BigQueryLoader

    scraper = _get(args.hall)
    result = scraper.scrape(args.date)
    loader = BigQueryLoader(project=args.project, dataset=args.dataset)
    counts = loader.load(result)
    print("BigQuery ロード完了:")
    for name, n in counts.items():
        print(f"  {name}: {n} 行")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    path = Path(args.input)
    if path.is_dir():
        path = path / "bonus_history.jsonl"
    events = load_bonus_events(path)
    if not events:
        print("当たり履歴が空です。先に collect してください。", file=sys.stderr)
        return 1

    machine_ids = (
        [args.machine] if args.machine else sorted({e.machine_id for e in events})
    )
    for mid in machine_ids:
        res = analyze_hyena(events, mid, bucket_size=args.bucket_size)
        print(res.report())
        print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pachislot-scraper")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("collect", help="ホールから収集して JSONL 保存")
    c.add_argument("--hall", required=True, choices=available_scrapers())
    c.add_argument("--date", type=_parse_date, default=date.today())
    c.add_argument("--out", default=str(DEFAULT_DATA_DIR))
    c.add_argument("--html", default=None,
                   help="保存済み HTML を解析（Cloudflare 等でライブ取得不可な環境向け）")
    c.set_defaults(func=cmd_collect)

    l = sub.add_parser("load", help="収集結果を BigQuery へロード")
    l.add_argument("--hall", required=True, choices=available_scrapers())
    l.add_argument("--date", type=_parse_date, default=date.today())
    l.add_argument("--project", required=True)
    l.add_argument("--dataset", required=True)
    l.set_defaults(func=cmd_load)

    a = sub.add_parser("analyze", help="ハイエナ狙い目を算出")
    a.add_argument("--input", default=str(DEFAULT_DATA_DIR),
                   help="bonus_history.jsonl かそれを含むディレクトリ")
    a.add_argument("--machine", default=None, help="機種キー（省略で全機種）")
    a.add_argument("--bucket-size", type=int, default=200)
    a.set_defaults(func=cmd_analyze)

    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
