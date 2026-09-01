"""収集→分析の一連フローが通ることを確認するテスト。"""

from __future__ import annotations

from datetime import date

from pachislot_scraper.analysis import analyze_hyena
from pachislot_scraper.scrapers import get_scraper
from pachislot_scraper.storage import load_bonus_events, save_jsonl

PLAY_DATE = date(2026, 9, 1)


def test_example_scraper_parses_fixture():
    scraper = get_scraper("example_hall")
    result = scraper.scrape(PLAY_DATE)

    assert result.hall.name == "サンプルホール○○店"
    assert result.hall.prefecture == "東京都"
    # 4 台
    assert len(result.units) == 4
    # 機種は 2 種（マイジャグ / 北斗）
    assert len(result.machines) == 2
    # 日別サマリー 4 行
    assert len(result.daily_records) == 4
    # 当たり履歴（5+3+3+2 = 13 件）
    assert len(result.bonus_events) == 13


def test_daily_record_values():
    result = get_scraper("example_hall").scrape(PLAY_DATE)
    rec = next(r for r in result.daily_records if r.dai_number == "101")
    assert rec.total_games == 1075
    assert rec.bb_count == 3
    assert rec.rb_count == 2
    assert rec.diff_coins == 520


def test_bonus_gap_extraction():
    result = get_scraper("example_hall").scrape(PLAY_DATE)
    gaps = [
        e.games_since_prev
        for e in result.bonus_events
        if e.dai_number == "101"
    ]
    assert gaps == [180, 240, 95, 410, 150]


def test_hyena_analysis_runs():
    result = get_scraper("example_hall").scrape(PLAY_DATE)
    hokuto = next(m for m in result.machines if "北斗" in m.name)
    res = analyze_hyena(result.bonus_events, hokuto.machine_id, bucket_size=200)
    assert res.sample_size == 5  # 北斗 2 台で 3+2 件
    assert res.max_gap == 1400
    # 深いハマり帯の当たり率は算出できている
    assert any(b.hit_within > 0 for b in res.buckets)


def test_jsonl_roundtrip(tmp_path):
    result = get_scraper("example_hall").scrape(PLAY_DATE)
    save_jsonl(result, tmp_path)
    events = load_bonus_events(tmp_path / "bonus_history.jsonl")
    assert len(events) == 13
    assert all(e.games_since_prev is not None for e in events)
