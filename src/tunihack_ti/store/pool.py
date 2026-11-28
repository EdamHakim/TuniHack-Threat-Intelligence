"""SQL for the model's daily pool: one row per (day, cve_id) with its 90-day KEV label."""

# published = cve.first_seen. Same window as POOL_QUERY, so a CVE published on D is in the pool.
POOL_SQL = """
WITH d AS (SELECT unnest($days::DATE[]) AS day)
SELECT d.day, c.cve_id, c.first_seen AS published, c.vendors, c.products,
       coalesce(k.first_seen > d.day AND k.first_seen <= d.day + to_days($label_days), false)
         AS label,
       k.first_seen AS kev_date
FROM d
JOIN cve c ON c.first_seen BETWEEN d.day - to_days($pool_days - 1) AND d.day
LEFT JOIN kev k ON k.cve_id = c.cve_id
WHERE k.first_seen IS NULL OR k.first_seen > d.day
ORDER BY d.day, c.cve_id
"""
