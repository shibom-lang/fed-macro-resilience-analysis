# U.S. Economic Resilience & Rate Cycles (2019–2026)

A real-data Financial Data Analysis project examining how U.S. growth, inflation, the Treasury yield curve, and global cross-asset markets performed across three distinct Federal Reserve policy regimes from **2019 to 2026**.

---

## Key Findings (2019–2026 Real Data)

| Regime | Avg US 10Y | Avg 10Y–3M Spread | S&P 500 Ann. Return (Max DD) | Nasdaq Ann. Return (Max DD) | Gold Ann. Return | Nifty 50 Ann. Return |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. ZIRP & Stimulus (2019–2021)** | `1.49%` | `+0.68%` | `+23.87%` (`-33.92%`) | `+32.95%` (`-30.12%`) | `+12.62%` | `+17.18%` |
| **2. Inflation Shock & Tightening (2022–2024)** | `3.71%` | `-0.29%` | `+7.05%` (`-25.43%`) | `+6.86%` (`-35.49%`) | `+13.67%` | `+10.32%` |
| **3. Tightening Into Strength (2025–2026)** | `4.43%` | `+0.52%` | `+9.76%` (`-18.90%`) | `+10.24%` (`-23.87%`) | `+18.43%` | `+4.20%` |

1. **Higher Rates, Lower Equity Drawdowns in 2025–2026:** Despite average 10Y yields climbing to `4.43%` (versus `1.49%` in 2019–2021), S&P 500 max drawdown narrowed to `-18.90%` as growth stayed resilient (`+2.9%` 2026 SEP GDP median).
2. **Yield Curve Re-Steepening:** The 10Y–3M Treasury spread averaged `-0.29%` during 2022–2024 before normalizing to `+0.52%` in 2025–2026.
3. **December 2026 FOMC Hawkish Shift:** The 2027 median dot jumped `+50 bps` from `4.1%` (Sept) to `4.6%` (Dec), with longer-run neutral moving up from `3.2%` to `3.4%` and Core PCE not returning to `2.0%` until `2029`.

---

## Project 2: Macro Regime & Sector Factor Attribution (2019–2026)

Weekly (`W-FRI`) 3-factor OLS regression across 8 U.S. sector ETFs (`XLK`, `XLF`, `XLE`, `XLU`, `XLI`, `XLV`, `XLY`, `XLP`) and 3 India proxies (`^NSEI`, `^CNXIT`, `^NSEBANK`):

$$R_{i,t} = \alpha_i + \beta_{\text{MKT}} R_{\text{MKT},t} + \beta_{10\text{Y}} \Delta y_{10\text{Y},t} + \beta_{\text{DXY}} R_{\text{DXY},t} + \varepsilon_{i,t}$$

**2025–2026 Regime Highlights:**
- **US Energy (`XLE`):** `+22.33%` annualized alpha, `+9.333` sensitivity to `+1%` 10Y yield move.
- **US Tech (`XLK`):** `1.480` market beta (`R² = 0.840`), `+2.415` 10Y yield beta.
- **India Divergence:** **Nifty Bank (`^NSEBANK`)** delivered `+12.15%` annualized alpha vs. **Nifty IT (`^CNXIT`)** at `-12.76%` annualized alpha.

---

## Data Sources
- **World Bank Open Data API:** U.S. & India Real GDP Growth (`NY.GDP.MKTP.KD.ZG`), CPI Inflation (`FP.CPI.TOTL.ZG`), Unemployment (`SL.UEM.TOTL.ZS`).
- **Yahoo Finance (`yfinance`):** Daily closes (2019–2026) for `^GSPC`, `^IXIC`, `^TNX`, `^IRX`, `DX-Y.NYB`, `GC=F`, `XLK`–`XLP`, `^NSEI`, `^CNXIT`, `^NSEBANK`.
- **Federal Reserve Board:** *Summary of Economic Projections* (December 9, 2026 & September 16, 2026) — [Official PDF](https://www.federalreserve.gov/monetarypolicy/files/fomcprojtabl20261209.pdf).

---

## How to Reproduce

```bash
pip install -r requirements.txt
python3 src/build_analysis.py
python3 src/sector_factor_attribution.py
```
