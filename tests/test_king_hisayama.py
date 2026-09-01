"""キング久山スクレイパーがフィクスチャを正しくパースし、
収集→分析パイプラインが通ることを確認するテスト。"""

from __future__ import annotations

from datetime import date

from pachislot_scraper.analysis import analyze_hyena
from pachislot_scraper.models import MachineType
from pachislot_scraper.scrapers import available_scrapers, get_scraper
from pachislot_scraper.scrapers.king_hisayama import KingHisayamaScraper
from pachislot_scraper.storage import load_bonus_events, save_jsonl

PLAY_DATE = date(2026, 9, 1)


def _scraper() -> KingHisayamaScraper:
    # base_url=None を明示してフィクスチャ経路（オフライン）で動かす
    return KingHisayamaScraper(base_url=None)


def test_registered():
    assert "king_hisayama" in available_scrapers()
    assert isinstance(get_scraper("king_hisayama"), KingHisayamaScraper)


def test_parses_fixture():
    result = _scraper().scrape(PLAY_DATE)

    assert result.hall.hall_id == "king-hisayama"
    assert result.hall.name == "キング3久山店1700"
    assert result.hall.prefecture == "福岡県"
    assert result.hall.source == "king_hisayama"

    # 7 台 / 機種 4 種 / 日別 7 行
    assert len(result.units) == 7
    assert len(result.machines) == 4
    assert len(result.daily_records) == 7
    # 当たり履歴: 5+3+4+3+2+3+0 = 20
    assert len(result.bonus_events) == 20


def test_machine_type_inference():
    machines = {m.name: m for m in _scraper().scrape(PLAY_DATE).machines}
    assert machines["マイジャグラーV"].machine_type == MachineType.A_TYPE
    assert machines["アイムジャグラーEX"].machine_type == MachineType.A_TYPE
    assert machines["スマスロ北斗の拳"].machine_type == MachineType.AT
    assert machines["スマスロ北斗の拳"].ceiling_games == 1400


def test_daily_record_values():
    result = _scraper().scrape(PLAY_DATE)
    rec = next(r for r in result.daily_records if r.dai_number == "1001")
    assert rec.total_games == 3120
    assert rec.bb_count == 9
    assert rec.rb_count == 7
    assert rec.diff_coins == 1180
    assert rec.max_medals == 1650


def test_bonus_gap_extraction():
    result = _scraper().scrape(PLAY_DATE)
    gaps = [e.games_since_prev for e in result.bonus_events if e.dai_number == "2005"]
    assert gaps == [1380, 760, 240]
    # 履歴が空の台は当たりレコードを生まない
    assert not any(e.dai_number == "2011" for e in result.bonus_events)


def test_hyena_analysis_runs():
    result = _scraper().scrape(PLAY_DATE)
    hokuto = next(m for m in result.machines if "北斗" in m.name)
    res = analyze_hyena(result.bonus_events, hokuto.machine_id, bucket_size=200)
    assert res.sample_size == 5  # 北斗 2 台で 3+2 件


def test_jsonl_roundtrip(tmp_path):
    result = _scraper().scrape(PLAY_DATE)
    save_jsonl(result, tmp_path)
    events = load_bonus_events(tmp_path / "bonus_history.jsonl")
    assert len(events) == 20
    assert all(e.games_since_prev is not None for e in events)
