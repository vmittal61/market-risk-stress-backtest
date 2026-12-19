-- Sector-level notional and Component VaR concentration check.

SELECT
    sector,
    COUNT(*) AS positions,
    ROUND(SUM(notional_cr), 2) AS gross_notional_cr,
    ROUND(100.0 * SUM(notional_cr) / SUM(SUM(notional_cr)) OVER (), 2) AS notional_share_pct,
    ROUND(SUM(component_var_99_cr), 4) AS component_var_99_cr,
    ROUND(SUM(var_contribution_pct), 2) AS var_share_pct
FROM component_var
GROUP BY sector
ORDER BY component_var_99_cr DESC;
