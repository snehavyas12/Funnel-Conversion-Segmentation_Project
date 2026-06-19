-- User Behavior & Conversion Analysis for a Web App
-- PostgreSQL syntax.
-- Assumption used in this project: "returned within 7 days" means any event on day 1 to day 7 after signup, excluding signup day.

-- 0. Recommended table definitions
CREATE TABLE users (
    user_id INT PRIMARY KEY,
    signup_date DATE,
    country TEXT,
    device TEXT,
    source TEXT
);

CREATE TABLE events (
    user_id INT REFERENCES users(user_id),
    event_name TEXT,
    event_time TIMESTAMP
);

CREATE TABLE payments (
    user_id INT REFERENCES users(user_id),
    plan_type TEXT,
    amount NUMERIC,
    payment_date DATE
);

-- 1. Product funnel: signed up -> viewed feature -> returned within 7 days -> paid
WITH user_flags AS (
    SELECT
        u.user_id,
        MAX(CASE WHEN e.event_name = 'viewed_feature' THEN 1 ELSE 0 END) AS viewed_feature,
        MAX(CASE
            WHEN DATE(e.event_time) > u.signup_date
             AND DATE(e.event_time) <= u.signup_date + INTERVAL '7 days'
            THEN 1 ELSE 0 END) AS returned_7d,
        MAX(CASE WHEN p.user_id IS NOT NULL THEN 1 ELSE 0 END) AS upgraded
    FROM users u
    LEFT JOIN events e ON u.user_id = e.user_id
    LEFT JOIN payments p ON u.user_id = p.user_id
    GROUP BY u.user_id
), nested AS (
    SELECT
        user_id,
        1 AS signed_up,
        CASE WHEN viewed_feature = 1 THEN 1 ELSE 0 END AS step2_viewed,
        CASE WHEN viewed_feature = 1 AND returned_7d = 1 THEN 1 ELSE 0 END AS step3_returned,
        CASE WHEN viewed_feature = 1 AND returned_7d = 1 AND upgraded = 1 THEN 1 ELSE 0 END AS step4_paid
    FROM user_flags
), funnel AS (
    SELECT 1 AS step_order, 'Signed up' AS funnel_step, SUM(signed_up) AS users FROM nested
    UNION ALL SELECT 2, 'Viewed feature', SUM(step2_viewed) FROM nested
    UNION ALL SELECT 3, 'Returned within 7 days', SUM(step3_returned) FROM nested
    UNION ALL SELECT 4, 'Upgraded to paid', SUM(step4_paid) FROM nested
)
SELECT
    step_order,
    funnel_step,
    users,
    ROUND(users::numeric / LAG(users) OVER (ORDER BY step_order), 4) AS conversion_from_previous,
    ROUND(users::numeric / FIRST_VALUE(users) OVER (ORDER BY step_order), 4) AS conversion_from_signup,
    LAG(users) OVER (ORDER BY step_order) - users AS dropoff_users
FROM funnel
ORDER BY step_order;

-- 2. Weekly retention: users active in week 1, week 2, etc. after signup
WITH activity AS (
    SELECT DISTINCT
        u.user_id,
        FLOOR((DATE(e.event_time) - u.signup_date) / 7) + 1 AS week_number
    FROM users u
    JOIN events e ON u.user_id = e.user_id
    WHERE DATE(e.event_time) >= u.signup_date
)
SELECT
    week_number,
    COUNT(DISTINCT user_id) AS active_users,
    ROUND(COUNT(DISTINCT user_id)::numeric / (SELECT COUNT(*) FROM users), 4) AS retention_rate
FROM activity
GROUP BY week_number
ORDER BY week_number;

-- 3. Upgrade rate within 30 days of signup
SELECT
    COUNT(DISTINCT u.user_id) AS total_users,
    COUNT(DISTINCT p.user_id) FILTER (
        WHERE p.payment_date >= u.signup_date
          AND p.payment_date <= u.signup_date + INTERVAL '30 days'
    ) AS upgraded_30d_users,
    ROUND(COUNT(DISTINCT p.user_id) FILTER (
        WHERE p.payment_date >= u.signup_date
          AND p.payment_date <= u.signup_date + INTERVAL '30 days'
    )::numeric / COUNT(DISTINCT u.user_id), 4) AS upgrade_30d_rate
FROM users u
LEFT JOIN payments p ON u.user_id = p.user_id;

-- 4. Segment funnel by country/device/source. Replace country with device or source as needed.
WITH user_flags AS (
    SELECT
        u.user_id,
        u.country,
        u.device,
        u.source,
        MAX(CASE WHEN e.event_name = 'viewed_feature' THEN 1 ELSE 0 END) AS viewed_feature,
        MAX(CASE
            WHEN DATE(e.event_time) > u.signup_date
             AND DATE(e.event_time) <= u.signup_date + INTERVAL '7 days'
            THEN 1 ELSE 0 END) AS returned_7d,
        MAX(CASE WHEN p.user_id IS NOT NULL THEN 1 ELSE 0 END) AS upgraded
    FROM users u
    LEFT JOIN events e ON u.user_id = e.user_id
    LEFT JOIN payments p ON u.user_id = p.user_id
    GROUP BY u.user_id, u.country, u.device, u.source
)
SELECT
    country,
    COUNT(*) AS users,
    SUM(viewed_feature) AS viewed_feature_users,
    SUM(returned_7d) AS returned_7d_users,
    SUM(upgraded) AS upgraded_users,
    ROUND(SUM(viewed_feature)::numeric / COUNT(*), 4) AS view_rate,
    ROUND(SUM(returned_7d)::numeric / COUNT(*), 4) AS return_7d_rate,
    ROUND(SUM(upgraded)::numeric / COUNT(*), 4) AS signup_to_upgrade_rate
FROM user_flags
GROUP BY country
ORDER BY signup_to_upgrade_rate DESC;

-- 5. Conversion signals: upgraded vs non-upgraded users
WITH event_features AS (
    SELECT
        u.user_id,
        COUNT(e.event_name) AS events_per_user,
        COUNT(DISTINCT e.event_name) AS distinct_actions,
        DATE_PART('day', DATE(MAX(e.event_time)) - DATE(MIN(e.event_time))) + 1 AS active_days,
        MIN(CASE WHEN e.event_name = 'viewed_feature' THEN e.event_time END) AS first_viewed_feature
    FROM users u
    LEFT JOIN events e ON u.user_id = e.user_id
    GROUP BY u.user_id
), features AS (
    SELECT
        u.user_id,
        COALESCE(ef.events_per_user, 0) AS events_per_user,
        COALESCE(ef.distinct_actions, 0) AS distinct_actions,
        COALESCE(ef.active_days, 0) AS active_days,
        DATE_PART('day', DATE(ef.first_viewed_feature) - u.signup_date) AS days_to_first_feature,
        CASE WHEN p.user_id IS NOT NULL THEN 1 ELSE 0 END AS upgraded,
        DATE_PART('day', p.payment_date - u.signup_date) AS days_to_upgrade
    FROM users u
    LEFT JOIN event_features ef ON u.user_id = ef.user_id
    LEFT JOIN payments p ON u.user_id = p.user_id
)
SELECT
    upgraded,
    COUNT(*) AS users,
    ROUND(AVG(events_per_user), 2) AS avg_events,
    ROUND(AVG(distinct_actions), 2) AS avg_distinct_actions,
    ROUND(AVG(active_days), 2) AS avg_active_days,
    ROUND(AVG(days_to_first_feature), 2) AS avg_days_to_first_feature,
    ROUND(AVG(days_to_upgrade), 2) AS avg_days_to_upgrade
FROM features
GROUP BY upgraded
ORDER BY upgraded;

-- 6. Revenue / plan mix
SELECT
    plan_type,
    COUNT(DISTINCT user_id) AS paid_users,
    SUM(amount) AS revenue,
    AVG(amount) AS avg_payment
FROM payments
GROUP BY plan_type
ORDER BY revenue DESC;
