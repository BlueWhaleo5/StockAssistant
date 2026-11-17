-- Các chuỗi lần chạy liên tiếp cùng trạng thái của pipeline (bài toán "gaps and islands").
--
-- Kỹ thuật: hai ROW_NUMBER() lệch nhau. Với các dòng liên tiếp cùng trạng thái, hiệu
--   (số thứ tự toàn bộ) − (số thứ tự trong trạng thái đó)
-- không đổi; mỗi lần trạng thái đổi thì hiệu đổi. Gom theo hiệu đó ra từng "đảo" liên tiếp.
--
-- Chỉ xét lần chạy đã kết thúc (success, failed, skipped), giống daily_run.health_warnings.
-- Cột is_current = 1 cho chuỗi đang diễn ra (kết thúc ở lần chạy gần nhất).
WITH finished AS (
    SELECT id, status, started_at,
           ROW_NUMBER() OVER (ORDER BY id) AS rn_all,
           ROW_NUMBER() OVER (PARTITION BY status ORDER BY id) AS rn_status
    FROM runs
    WHERE status IN ('success', 'failed', 'skipped')
),
islands AS (
    SELECT status, rn_all - rn_status AS island,
           MIN(id) AS first_id, MAX(id) AS last_id, COUNT(*) AS length,
           MIN(started_at) AS first_started, MAX(started_at) AS last_started
    FROM finished
    GROUP BY status, island
)
SELECT status, length, first_id, last_id, first_started, last_started,
       CASE WHEN last_id = (SELECT MAX(id) FROM finished) THEN 1 ELSE 0 END AS is_current
FROM islands
ORDER BY first_id;
