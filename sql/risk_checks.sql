-- DuckDB SQL analytics over daily VaR backtest log & position risk breakdown.

-- 1. Annual breach counts & excess losses by VaR methodology
SELECT
    SUBSTR(date, 1, 4) AS year,
    COUNT(*) AS trading_days,
    SUM(hist_breach) AS hist_var_breaches,
    SUM(param_breach) AS param_var_breaches,
    ROUND(100.0 * AVG(hist_breach), 2) AS hist_breach_rate_pct,
    ROUND(100.0 * AVG(param_breach), 2) AS param_breach_rate_pct,
    ROUND(MIN(actual_pnl_cr), 2) AS worst_day_pnl_cr,
    ROUND(MAX(hist_excess_loss_cr), 2) AS max_hist_excess_loss_cr
FROM backtest_log
GROUP BY SUBSTR(date, 1, 4)
ORDER BY year;
