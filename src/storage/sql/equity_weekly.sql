-- Kết quả theo tuần của từng danh mục tiền ảo: giá trị cuối tuần, lợi nhuận tuần, sụt giảm so với đỉnh.
--
-- Kỹ thuật: gom nhóm theo tuần, LAG() lấy giá trị tuần trước, MAX() OVER (ROWS UNBOUNDED PRECEDING)
-- cho đỉnh chạy (running maximum) → sụt giảm từng ngày.
--
-- Tuần tính từ thứ Hai: lùi (thứ trong tuần + 6) % 7 ngày. strftime('%w') cho 0 = Chủ nhật … 6 = thứ Bảy.
-- (strftime('%W') là tuần theo năm dương lịch, không phải tuần ISO nên không dùng.)
--
-- Tham số: :start_capital  vốn ban đầu, dùng cho tuần đầu tiên (chưa có tuần trước)
WITH daily AS (
    SELECT portfolio, date, equity,
           date(date, '-' || ((CAST(strftime('%w', date) AS INTEGER) + 6) % 7) || ' days') AS week_start,
           MAX(equity) OVER (PARTITION BY portfolio ORDER BY date
                             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS peak
    FROM paper_equity
),
weekly AS (
    SELECT portfolio, week_start,
           MIN(date) AS first_date, MAX(date) AS last_date, COUNT(*) AS sessions,
           MIN(equity / peak - 1) AS worst_drawdown          -- sụt giảm sâu nhất so với đỉnh chạy, trong tuần
    FROM daily
    GROUP BY portfolio, week_start
),
closing AS (
    SELECT w.portfolio, w.week_start, w.first_date, w.last_date, w.sessions, w.worst_drawdown,
           d.equity AS end_equity,
           LAG(d.equity) OVER (PARTITION BY w.portfolio ORDER BY w.week_start) AS prev_equity
    FROM weekly w
    JOIN daily d ON d.portfolio = w.portfolio AND d.date = w.last_date
)
SELECT portfolio, week_start, first_date, last_date, sessions, end_equity,
       end_equity / COALESCE(prev_equity, :start_capital) - 1 AS week_return,
       worst_drawdown
FROM closing
ORDER BY portfolio, week_start;
