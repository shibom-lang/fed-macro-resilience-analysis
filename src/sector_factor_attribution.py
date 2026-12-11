"""
Project 2: Macro Regime & Sector Factor Attribution (2019-2026)
Real-Data Financial Analysis Pipeline

Measures U.S. & India sector performance and OLS factor sensitivities
(Market beta, US 10Y yield shock beta, DXY dollar shock beta) across 3 rate regimes.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yfinance as yf
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CHARTS_DIR = BASE_DIR / "charts"
DATA_DIR.mkdir(parents=True, exist_ok=True)
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

SECTORS = {
    "XLK": "US Tech (XLK)",
    "XLF": "US Financials (XLF)",
    "XLE": "US Energy (XLE)",
    "XLU": "US Utilities (XLU)",
    "XLI": "US Industrials (XLI)",
    "XLV": "US Healthcare (XLV)",
    "XLY": "US Cons. Disc. (XLY)",
    "XLP": "US Cons. Staples (XLP)",
    "^NSEI": "Nifty 50",
    "^CNXIT": "Nifty IT",
    "^NSEBANK": "Nifty Bank",
}

FACTORS = {
    "^GSPC": "SP500",
    "^TNX": "US10Y",
    "DX-Y.NYB": "DXY",
}


def assign_regime(dt: pd.Timestamp) -> str:
    if dt.year <= 2021:
        return "1. ZIRP & Stimulus (2019-2021)"
    if dt.year <= 2024:
        return "2. Inflation Shock & Tightening (2022-2024)"
    return "3. Tightening Into Strength (2025-2026)"


def calc_max_drawdown(series: pd.Series) -> float:
    s = series.dropna()
    if len(s) < 2:
        return np.nan
    return round(float(((s / s.cummax()) - 1.0).min() * 100), 2)


def run_ols(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
    """Run OLS via numpy lstsq and return (coeffs, R^2)."""
    coeffs, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    y_hat = X @ coeffs
    ss_res = np.sum((y - y_hat) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    return coeffs, float(r2)


def main() -> None:
    all_tickers = list(SECTORS.keys()) + list(FACTORS.keys())
    print("Fetching 2019-2026 sector & factor data via yfinance...")
    raw = yf.download(all_tickers, start="2019-01-01", end="2026-12-12", progress=False)["Close"]
    daily = raw.ffill().dropna(how="all")

    # Weekly Friday-to-Friday returns/changes for clean macro factor attribution
    weekly = daily.resample("W-FRI").last().ffill()
    ret_df = weekly.pct_change() * 100.0
    # 10Y yield change in percentage points (e.g., +0.10 = +10 bps)
    ret_df["US10Y_dPct"] = weekly["^TNX"].diff()
    ret_df["MKT_Ret"] = ret_df["^GSPC"]
    ret_df["DXY_Ret"] = ret_df["DX-Y.NYB"]
    ret_df["Regime"] = [assign_regime(idx) for idx in ret_df.index]

    perf_rows = []
    factor_rows = []

    daily_reg = daily.copy()
    daily_reg["Regime"] = [assign_regime(idx) for idx in daily_reg.index]

    for regime, d_grp in daily_reg.groupby("Regime"):
        years = max((d_grp.index.max() - d_grp.index.min()).days / 365.25, 0.25)
        w_grp = ret_df[ret_df["Regime"] == regime]

        for ticker, label in SECTORS.items():
            s = d_grp[ticker].dropna()
            if len(s) < 20:
                continue
            total_ret = (s.iloc[-1] / s.iloc[0]) - 1.0
            ann_ret = ((1.0 + total_ret) ** (1.0 / years) - 1.0) * 100
            ann_vol = s.pct_change().dropna().std() * np.sqrt(252) * 100
            mdd = calc_max_drawdown(s)
            perf_rows.append(
                {
                    "Regime": regime,
                    "Ticker": ticker,
                    "Sector": label,
                    "Annualized_Return_Pct": round(float(ann_ret), 2),
                    "Annualized_Vol_Pct": round(float(ann_vol), 2),
                    "Max_Drawdown_Pct": mdd,
                }
            )

            sub = w_grp[[ticker, "MKT_Ret", "US10Y_dPct", "DXY_Ret"]].dropna()
            if len(sub) >= 20:
                y = sub[ticker].values
                X = np.column_stack(
                    [
                        np.ones(len(sub)),
                        sub["MKT_Ret"].values,
                        sub["US10Y_dPct"].values,
                        sub["DXY_Ret"].values,
                    ]
                )
                coeffs, r2 = run_ols(y, X)
                factor_rows.append(
                    {
                        "Regime": regime,
                        "Ticker": ticker,
                        "Sector": label,
                        "Alpha_Ann_Pct": round(float(coeffs[0] * 52), 2),
                        "Beta_Market": round(float(coeffs[1]), 3),
                        "Beta_US10Y_1pct": round(float(coeffs[2]), 3),
                        "Beta_DXY": round(float(coeffs[3]), 3),
                        "R_Squared": round(r2, 3),
                        "N_Weeks": len(sub),
                    }
                )

    perf_df = pd.DataFrame(perf_rows)
    factor_df = pd.DataFrame(factor_rows)

    perf_df.to_csv(DATA_DIR / "sector_regime_performance_2019_2026.csv", index=False)
    factor_df.to_csv(DATA_DIR / "sector_factor_attribution_2019_2026.csv", index=False)

    # Export styled Excel workbook
    excel_path = DATA_DIR / "sector_factor_attribution_2019_2026.xlsx"
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for name, df_out in [("Factor_Attribution_OLS", factor_df), ("Sector_Performance", perf_df)]:
            df_out.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            ws.freeze_panes = "A2"
            for col_idx, col_name in enumerate(df_out.columns, start=1):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                max_len = max(len(str(col_name)), int(df_out[col_name].astype(str).str.len().max()))
                ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 42)

    # Chart 5: Sector Factor Betas in Regime 3 (2025-2026)
    r3 = factor_df[factor_df["Regime"].str.startswith("3.")].set_index("Sector")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.6), dpi=300)

    c1 = ["#DC2626" if v < 0 else "#15803D" for v in r3["Beta_US10Y_1pct"]]
    ax1.barh(r3.index, r3["Beta_US10Y_1pct"], color=c1)
    ax1.axvline(0, color="#0F172A", lw=1)
    ax1.set_title("Sensitivity to +1% US 10Y Yield Shock (2025–2026)", fontweight="bold", loc="left")
    ax1.set_xlabel("Weekly Return Impact (%) per +1.0% Yield Move")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", ls="--", alpha=0.4)

    c2 = ["#DC2626" if v < 0 else "#1D4ED8" for v in r3["Beta_DXY"]]
    ax2.barh(r3.index, r3["Beta_DXY"], color=c2)
    ax2.axvline(0, color="#0F172A", lw=1)
    ax2.set_title("Sensitivity to +1% USD (DXY) Shock (2025–2026)", fontweight="bold", loc="left")
    ax2.set_xlabel("Weekly Return Impact (%) per +1.0% DXY Move")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="x", ls="--", alpha=0.4)

    fig.suptitle("Project 2: Sector Macro Factor Attribution (OLS, 2025–2026 Regime)", fontsize=13.5, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(CHARTS_DIR / "05_sector_factor_betas_2025_2026.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Chart 6: Sector Annualized Returns Across 3 Regimes
    piv = perf_df.pivot(index="Sector", columns="Regime", values="Annualized_Return_Pct")
    ax = piv.plot(kind="barh", figsize=(12.8, 6.4), color=["#0D9488", "#D97706", "#1D4ED8"], width=0.75)
    ax.axvline(0, color="#0F172A", lw=1)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", ls="--", alpha=0.4)
    ax.set_title("U.S. & India Sector Annualized Returns Across Rate Regimes (2019–2026)", fontweight="bold", loc="left")
    ax.set_xlabel("Annualized Return (%)")
    ax.set_ylabel("")
    plt.legend(frameon=False, title="")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "06_sector_regime_annualized_returns.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    print("Project 2 complete! 2025-2026 OLS Factor Attribution:")
    print(r3[["Alpha_Ann_Pct", "Beta_Market", "Beta_US10Y_1pct", "Beta_DXY", "R_Squared"]].to_string())


if __name__ == "__main__":
    main()
