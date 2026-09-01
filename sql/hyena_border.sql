-- ハイエナ狙い目（ボーダーG数）を BigQuery 側で算出するクエリ例。
-- Python の analysis/hyena.py と同等のロジックを SQL で表現したもの。
-- <PROJECT> / <DATASET> と @machine_id を置換 / バインドして実行。
--
-- 各当たりの「ハマりG数」を 200G 帯に分け、
--   到達数(reached) と その帯内で当たった数(hit_within) から
--   「その帯まで回った台が、その帯で当たる率」を出す。
-- 率が 50% を超え始める帯 = ハイエナの狙い目。

DECLARE bucket_size INT64 DEFAULT 200;

WITH gaps AS (
  SELECT games_since_prev AS g
  FROM `<PROJECT>.<DATASET>.bonus_history`
  WHERE machine_id = @machine_id
    AND games_since_prev IS NOT NULL
),
buckets AS (
  SELECT bucket_lower
  FROM UNNEST(GENERATE_ARRAY(0, 2000, bucket_size)) AS bucket_lower
),
agg AS (
  SELECT
    b.bucket_lower,
    b.bucket_lower + bucket_size AS bucket_upper,
    -- この帯の下限まで到達した当たり数
    COUNTIF(g.g >= b.bucket_lower) AS reached,
    -- この帯の中で当たった数
    COUNTIF(g.g >= b.bucket_lower AND g.g < b.bucket_lower + bucket_size) AS hit_within
  FROM buckets b
  CROSS JOIN gaps g
  GROUP BY b.bucket_lower
)
SELECT
  bucket_lower,
  bucket_upper,
  reached,
  hit_within,
  SAFE_DIVIDE(hit_within, reached) AS hit_rate
FROM agg
WHERE reached > 0
ORDER BY bucket_lower;
