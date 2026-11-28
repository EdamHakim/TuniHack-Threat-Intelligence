"""SQL for the model's daily pool: one row per (day, cve_id) with its 90-day KEV label and its
point-in-time features. Every feature join is bounded by first_seen <= day (< day: vendor KEV)."""

# published = cve.first_seen. Same window as POOL_QUERY, so a CVE published on D is in the pool.
# nvd_cvss is today's NVD score: eval-only (CVSS baseline), never a feature.
_NORM = r"""
CREATE OR REPLACE TEMP MACRO norm(x) AS trim(regexp_replace(regexp_replace(regexp_replace(
  lower(x), '[^a-z0-9]+', ' ', 'g'),
  '\b(inc|corp|corporation|co|ltd|llc|limited|networks|software|technologies|systems|gmbh|sa|ag)\b',
  '', 'g'), ' +', ' ', 'g'))
"""

_POOL = """
WITH d AS (SELECT unnest($days::DATE[]) AS day),
base AS (
  SELECT d.day, d.day - 7 AS day7, c.cve_id, c.first_seen AS published, c.vendors, c.products,
         c.cwes[1] AS cwe, c.cvss_score AS cvss,
         list_distinct(list_transform(c.vendors, lambda v: norm(v))) AS nvs,
         coalesce(k.first_seen > d.day AND k.first_seen <= d.day + to_days($label_days), false)
           AS label,
         k.first_seen AS kev_date
  FROM d
  JOIN cve c ON c.first_seen BETWEEN d.day - to_days($pool_days - 1) AND d.day
  LEFT JOIN kev k ON k.cve_id = c.cve_id
  WHERE k.first_seen IS NULL OR k.first_seen > d.day
),
epss_max AS (
  SELECT b.day, b.cve_id, max(e.percentile) AS epss_max
  FROM base b JOIN epss e ON e.cve_id = b.cve_id AND e.first_seen <= b.day
  GROUP BY ALL
),
poc_agg AS (
  SELECT b.day, b.cve_id, count(*) AS poc_count, max(p.first_seen) AS poc_seen
  FROM base b JOIN poc p ON p.cve_id = b.cve_id AND p.first_seen <= b.day AND NOT p.fork
  GROUP BY ALL
),
adv_flat AS (SELECT advisory_id, first_seen, source, unnest(cve_ids) AS cve_id FROM advisory),
adv AS (
  SELECT b.day, b.cve_id, count(DISTINCT a.advisory_id) AS advisory_count,
         max(a.first_seen) AS advisory_seen, list(DISTINCT a.source ORDER BY a.source) AS sources
  FROM base b JOIN adv_flat a ON a.cve_id = b.cve_id AND a.first_seen <= b.day
  GROUP BY ALL
),
kev_n AS (SELECT first_seen, norm(vendor) AS nv FROM kev),
vkev AS (
  SELECT b.day, b.cve_id, count(*) AS vendor_kev_count, max(k.first_seen) AS vendor_kev_seen
  FROM base b JOIN kev_n k ON k.first_seen < b.day AND k.nv <> '' AND list_contains(b.nvs, k.nv)
  GROUP BY ALL
)
SELECT b.day, b.cve_id, b.published, b.vendors, b.products, b.label, b.kev_date,
       b.cwe, b.cvss, n.cvss_score AS nvd_cvss,
       e.epss, e.percentile AS epss_percentile, e.first_seen AS epss_seen,
       CASE WHEN e.model_version LIKE 'v2023.%' THEN 0 WHEN e.model_version LIKE 'v2025.%' THEN 1
            WHEN e.model_version LIKE 'v2026.%' THEN 2 END::INTEGER AS epss_model,
       e.percentile - e7.percentile AS epss_trend, e.epss - e7.epss AS epss_raw_trend,
       em.epss_max,
       coalesce(p.poc_count, 0)::INTEGER AS poc_count, p.poc_seen,
       coalesce(a.advisory_count, 0)::INTEGER AS advisory_count, a.advisory_seen,
       coalesce(a.sources, []::VARCHAR[]) AS advisory_sources,
       coalesce(vk.vendor_kev_count, 0)::INTEGER AS vendor_kev_count, vk.vendor_kev_seen,
       (b.day - b.published)::INTEGER AS age_days
FROM base b
LEFT JOIN nvd_cvss n ON n.cve_id = b.cve_id
ASOF LEFT JOIN epss e ON b.cve_id = e.cve_id AND b.day >= e.first_seen
ASOF LEFT JOIN epss e7 ON b.cve_id = e7.cve_id AND b.day7 >= e7.first_seen
LEFT JOIN epss_max em ON em.day = b.day AND em.cve_id = b.cve_id
LEFT JOIN poc_agg p ON p.day = b.day AND p.cve_id = b.cve_id
LEFT JOIN adv a ON a.day = b.day AND a.cve_id = b.cve_id
LEFT JOIN vkev vk ON vk.day = b.day AND vk.cve_id = b.cve_id
ORDER BY b.day, b.cve_id
"""
POOL_SQL = _POOL
POOL_MACRO = _NORM
