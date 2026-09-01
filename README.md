# pachislot-scraper 🎰

パチスロのホール公式データを収集し、**ハイエナポイント（天井・ゾーン狙いの狙い目G数）を実データから分析する**システム。

## 目的

台ごとの「当たり履歴（スランプ）」を大量に集め、次の問いに統計で答える:

- この機種は **何G ハマった台を打てば期待値プラス** なのか（ボーダーG数）
- **天井到達率** はどれくらいか、ゾーンはどこか
- ヤメられやすい（＝拾いやすい）G数帯はどこか

## データモデル

2 階層で持つ。ハイエナ分析の本命は **大当り履歴** テーブル。

| テーブル | 内容 | 用途 |
|---|---|---|
| `halls` | 店舗マスタ | 店舗の特定 |
| `machines` | 機種マスタ（天井G数・タイプ等） | スペック基準 |
| `units` | 台マスタ（店舗×機種×台番号） | 個体の追跡 |
| `daily_records` | 日別サマリー（総G数・BB/RB・ART・差枚） | 傾向把握 |
| `bonus_history` | **大当り履歴（当たり間ハマりG数の列）** | **ハイエナ分析** |

詳細な列定義は [`sql/bigquery_schema.sql`](sql/bigquery_schema.sql)。

## アーキテクチャ

```
 ホール公式サイト
        │  (HTTP; robots.txt / レート制限 遵守)
        ▼
 scrapers/<hall>.py  ──── BaseScraper を実装（サイトごとに差し替え）
        │  → 正規化された dataclass (models.py)
        ▼
 storage/bigquery.py  ──── BigQuery へロード
        │
        ▼
 analysis/hyena.py    ──── ボーダーG数・天井到達率を算出
```

スクレイパーは**プラガブル**。対象ホールごとに `scrapers/` にクラスを追加し、
共通の正規化モデルに変換すれば、保存・分析は共通コードで動く。

## セットアップ

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp config/settings.example.yaml config/settings.yaml   # 対象サイト・GCP設定を記入
```

## 使い方（予定）

```bash
# 収集（1日分）
python -m pachislot_scraper collect --hall example_hall --date 2026-09-01

# BigQuery へロード
python -m pachislot_scraper load --date 2026-09-01

# ハイエナ分析（機種ごとのボーダーG数を算出）
python -m pachislot_scraper analyze --machine "機種名"
```

## コンプライアンス

- **robots.txt を尊重**し、`Crawl-delay` / 独自レート制限（デフォルト 1 req/秒）を守る
- 各サイトの**利用規約**を確認したうえで対象に追加する
- 個人情報は収集しない（台データ・機種データのみ）
- `User-Agent` を明示し、過度な負荷をかけない

## ステータス

🚧 土台構築中。

- サンプルパーサー (`scrapers/example_hall.py`) で全体フローが通ることを確認済み。
- **キング久山**（キング3久山店1700）用スクレイパー `scrapers/king_hisayama.py` を実装。
  `--hall king_hisayama` で収集できる。実データは PS Cube
  (`www.pscube.jp/.../c764902/`) 上にあり、この Trusted 環境では egress
  ブロックされるため、ローカルフィクスチャで動作確認している。
  ライブ取得には `www.pscube.jp` の許可と実 HTML でのセレクタ検証が必要
  （[`docs/data-source.md`](docs/data-source.md) 参照）。
