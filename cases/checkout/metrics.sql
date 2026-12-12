-- Timestamps are UTC seconds. One checkout assignment and one order per user.
-- Both metrics use the same cohort, with the full follow-up window.
WITH first_entry AS (
    SELECT user_id, MIN(ts) AS start_ts
    FROM events
    WHERE event = 'checkout'
    GROUP BY user_id
    HAVING MIN(ts) + 604800 <= :as_of
),
orders AS (
    SELECT f.user_id, a.arm, f.start_ts,
           MIN(CASE WHEN e.event = 'paid' THEN e.ts END) AS paid_ts,
           MAX(CASE WHEN e.event = 'cancel' THEN e.ts END) AS cancel_ts
    FROM first_entry AS f
    JOIN assignments AS a USING (user_id)
    LEFT JOIN events AS e
        ON e.user_id = f.user_id
       AND e.ts BETWEEN f.start_ts AND f.start_ts + 604800
    GROUP BY f.user_id, a.arm, f.start_ts
)
SELECT arm, COUNT(*) AS users,
       SUM(CASE WHEN paid_ts <= start_ts + 86400 THEN 1 ELSE 0 END) AS paid_24h,
       SUM(CASE WHEN cancel_ts >= paid_ts THEN 1 ELSE 0 END) AS cancelled_7d
FROM orders
GROUP BY arm
ORDER BY arm;
