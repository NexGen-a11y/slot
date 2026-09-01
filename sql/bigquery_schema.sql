-- BigQuery スキーマ定義（ハイエナ分析用）
-- 実行前に <PROJECT> / <DATASET> を置換してください。
--   bq query --use_legacy_sql=false < sql/bigquery_schema.sql
-- または google-cloud-bigquery から実行。

-- 店舗マスタ
CREATE TABLE IF NOT EXISTS `<PROJECT>.<DATASET>.halls` (
  hall_id     STRING NOT NULL,
  name        STRING,
  prefecture  STRING,
  address     STRING,
  source      STRING,           -- 由来スクレイパー
  updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
);

-- 機種マスタ（天井・タイプはハイエナ判定の基準）
CREATE TABLE IF NOT EXISTS `<PROJECT>.<DATASET>.machines` (
  machine_id     STRING NOT NULL,
  name           STRING,
  maker          STRING,
  machine_type   STRING,        -- AT / ART / A_TYPE / A_PLUS_AT / UNKNOWN
  ceiling_games  INT64,         -- 天井G数（無い機種は NULL）
  updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
);

-- 台マスタ
CREATE TABLE IF NOT EXISTS `<PROJECT>.<DATASET>.units` (
  unit_id     STRING NOT NULL,  -- "<hall_id>:<dai_number>"
  hall_id     STRING NOT NULL,
  dai_number  STRING NOT NULL,
  machine_id  STRING,
  updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
);

-- 日別サマリー（1台1日）。play_date でパーティション。
CREATE TABLE IF NOT EXISTS `<PROJECT>.<DATASET>.daily_records` (
  unit_id      STRING NOT NULL,
  hall_id      STRING NOT NULL,
  dai_number   STRING NOT NULL,
  machine_id   STRING,
  play_date    DATE   NOT NULL,
  total_games  INT64,
  bb_count     INT64,
  rb_count     INT64,
  art_count    INT64,
  diff_coins   INT64,
  max_medals   INT64,
  loaded_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
)
PARTITION BY play_date
CLUSTER BY machine_id, hall_id;

-- 大当り履歴（ハイエナ分析の本命）。play_date でパーティション。
CREATE TABLE IF NOT EXISTS `<PROJECT>.<DATASET>.bonus_history` (
  unit_id           STRING NOT NULL,
  hall_id           STRING NOT NULL,
  dai_number        STRING NOT NULL,
  machine_id        STRING,
  play_date         DATE   NOT NULL,
  seq_no            INT64,          -- その日の何回目の当たりか
  games_since_prev  INT64,          -- 当たり間ハマりG数 ★分析キー
  bonus_type        STRING,         -- BIG / REG / ART / AT / UNKNOWN
  payout            INT64,
  loaded_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
)
PARTITION BY play_date
CLUSTER BY machine_id;
