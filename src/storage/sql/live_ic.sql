-- RankIC thực tế của mô hình theo từng ngày: tương quan hạng (Spearman) giữa điểm dự đoán và lợi nhuận thật.
--
-- Kỹ thuật: window function (RANK ... OVER PARTITION BY), CTE nối tiếp, tổng hợp theo nhóm.
--
-- 1. Hạng trung bình khi có giá trị trùng (giống pandas rank()): RANK() + (số giá trị trùng - 1) / 2.
--    Lợi nhuận bằng 0 xuất hiện nhiều (mã không giao dịch) nên không thể bỏ qua trường hợp trùng.
-- 2. SQLite không có hàm tương quan, nên dùng công thức Pearson trên các hạng:
--       r = (n·Σxy − Σx·Σy) / sqrt((n·Σx² − (Σx)²) · (n·Σy² − (Σy)²))
-- 3. Mỗi (ngày, phiên bản mô hình) tính riêng, để dự đoán của hai phiên bản mô hình không lẫn nhau.
--
-- Tham số: :min_names  số mã tối thiểu mỗi ngày (mặc định của hệ thống: 10)
WITH base AS (
    SELECT trade_date, model_version, probability AS x, actual_return AS y
    FROM predictions
    WHERE actual_return IS NOT NULL AND model_version NOT GLOB 'replay_*'
),
ranked AS (
    SELECT trade_date, model_version,
           RANK() OVER (PARTITION BY trade_date, model_version ORDER BY x)
               + (COUNT(*) OVER (PARTITION BY trade_date, model_version, x) - 1) / 2.0 AS rx,
           RANK() OVER (PARTITION BY trade_date, model_version ORDER BY y)
               + (COUNT(*) OVER (PARTITION BY trade_date, model_version, y) - 1) / 2.0 AS ry
    FROM base
),
stats AS (
    SELECT trade_date, model_version, COUNT(*) AS n,
           SUM(rx) AS sx, SUM(ry) AS sy, SUM(rx * ry) AS sxy, SUM(rx * rx) AS sxx, SUM(ry * ry) AS syy
    FROM ranked
    GROUP BY trade_date, model_version
    HAVING COUNT(*) >= :min_names
)
SELECT trade_date, model_version, n,
       (n * sxy - sx * sy) / sqrt((n * sxx - sx * sx) * (n * syy - sy * sy)) AS rank_ic
FROM stats
WHERE (n * sxx - sx * sx) > 0 AND (n * syy - sy * sy) > 0     -- tránh chia cho 0 khi mọi giá trị bằng nhau
ORDER BY trade_date, model_version;
