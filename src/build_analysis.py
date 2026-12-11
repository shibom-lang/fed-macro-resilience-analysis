"""
U.S. Economic Resilience & Rate Cycles (2019-2026)
Real-Data Financial Data Analyst Pipeline

Sources:
1. World Bank Open Data API (USA & India: GDP Growth, CPI Inflation, Unemployment)
2. Yahoo Finance (yfinance: ^GSPC, ^IXIC, ^TNX, ^IRX, DX-Y.NYB, GC=F, ^NSEI)
3. Federal Reserve Summary of Economic Projections (Dec 9, 2026 & Sept 16, 2026)
"""

import json
import ssl
import urllib.request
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

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def fetch_worldbank_indicator(indicator: str, countries: str = "USA;IND") -> pd.DataFrame:
    """Fetch annual indicator data (2019-2025) from the World Bank v2 JSON API."""
    url = (
        f"https://api.worldbank.org/v2/country/{countries}/indicator/{indicator}"
        "?date=2019:2025&format=json&per_page=100"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, context=SSL_CTX, timeout=20).read().decode("utf-8")
    payload = json.loads(raw)
    rows = []
    for entry in payload[1] or []:
        if entry.get("value") is not None:
            rows.append(
                {
                    "Country": entry["countryiso3code"],
                    "Year": int(entry["date"]),
                    "Value": round(float(entry["value"]), 2),
                }
            )
    return pd.DataFrame(rows)


def build_macro_annual_df() -> pd.DataFrame:
    """Combine World Bank annual macro series for USA & India (2019-2025)."""
    indicators = {
        "Real_GDP_Growth_Pct": "NY.GDP.MKTP.KD.ZG",
        "CPI_Inflation_Pct": "FP.CPI.TOTL.ZG",
        "Unemployment_Pct": "SL.UEM.TOTL.ZS",
    }
    merged = None
    for col_name, code in indicators.items():
        df = fetch_worldbank_indicator(code)
        df = df.rename(columns={"Value": col_name})
        if merged is None:
            merged = df
        else:
            merged = pd.merge(merged, df, on=["Country", "Year"], how="outer")

    merged = merged.sort_values(["Country", "Year"]).reset_index(drop=True)
    return merged


def build_fomc_sep_df() -> pd.DataFrame:
    """Official Federal Reserve SEP Table 1 medians (Sept 2026 vs. Dec 9, 2026)."""
    rows = [
        ("Real GDP Growth (%)", 2026, 2.3, 2.9),
        ("Real GDP Growth (%)", 2027, 2.4, 2.5),
        ("Real GDP Growth (%)", 2028, 2.2, 2.2),
        ("Real GDP Growth (%)", 2029, 2.1, 2.3),
        ("Real GDP Growth (%)", "Longer Run", 2.0, 2.2),
        ("Unemployment Rate (%)", 2026, 4.1, 4.1),
        ("Unemployment Rate (%)", 2027, 4.1, 4.2),
        ("Unemployment Rate (%)", 2028, 4.1, 4.2),
        ("Unemployment Rate (%)", 2029, 4.1, 4.2),
        ("Unemployment Rate (%)", "Longer Run", 4.2, 4.2),
        ("Headline PCE Inflation (%)", 2026, 3.7, 3.7),
        ("Headline PCE Inflation (%)", 2027, 2.3, 2.4),
        ("Headline PCE Inflation (%)", 2028, 2.1, 2.2),
        ("Headline PCE Inflation (%)", 2029, 2.0, 2.0),
        ("Headline PCE Inflation (%)", "Longer Run", 2.0, 2.0),
        ("Core PCE Inflation (%)", 2026, 3.4, 3.3),
        ("Core PCE Inflation (%)", 2027, 2.5, 2.7),
        ("Core PCE Inflation (%)", 2028, 2.2, 2.3),
        ("Core PCE Inflation (%)", 2029, 2.0, 2.0),
        ("Federal Funds Rate (%)", 2026, 4.1, 4.1),
        ("Federal Funds Rate (%)", 2027, 4.1, 4.6),
        ("Federal Funds Rate (%)", 2028, 3.9, 4.1),
        ("Federal Funds Rate (%)", 2029, 3.6, 3.6),
        ("Federal Funds Rate (%)", "Longer Run", 3.2, 3.4),
    ]
    df = pd.DataFrame(rows, columns=["Variable", "Horizon", "Sept_2026_Median", "Dec_2026_Median"])
    df["Shift_Pct_Pts"] = (df["Dec_2026_Median"] - df["Sept_2026_Median"]).round(2)
    return df


def fetch_market_daily() -> pd.DataFrame:
    """Fetch daily market & Treasury yield data (2019-2026) via yfinance."""
    tickers = {
        "^GSPC": "SP500",
        "^IXIC": "Nasdaq",
        "^TNX": "US10Y_Yield",
        "^IRX": "US3M_Yield",
        "DX-Y.NYB": "DXY",
        "GC=F": "Gold",
        "^NSEI": "Nifty50",
    }
    raw = yf.download(list(tickers.keys()), start="2019-01-01", end="2026-12-12", progress=False)["Close"]
    df = raw.rename(columns=tickers).sort_index()
    df = df.ffill().dropna(how="all")
    df["Spread_10Y_3M"] = (df["US10Y_Yield"] - df["US3M_Yield"]).round(3)
    df.index.name = "Date"
    return df


def build_monthly_df(daily: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily data to month-end closes, returns, and 12m rolling volatility."""
    monthly = daily.resample("ME").last()
    for asset in ["SP500", "Nasdaq", "DXY", "Gold", "Nifty50"]:
        monthly[f"{asset}_MoM_Pct"] = (monthly[asset].pct_change() * 100).round(2)
        monthly[f"{asset}_12M_Vol_Pct"] = (
            monthly[asset].pct_change().rolling(12).std() * np.sqrt(12) * 100
        ).round(2)
    return monthly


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
    roll_max = s.cummax()
    dd = (s / roll_max) - 1.0
    return round(float(dd.min() * 100), 2)


def build_regime_scorecard(daily: pd.DataFrame) -> pd.DataFrame:
    """Compute annualized return, volatility, max drawdown, and yield stats by regime."""
    df = daily.copy()
    df["Regime"] = [assign_regime(idx) for idx in df.index]
    assets = ["SP500", "Nasdaq", "Gold", "DXY", "Nifty50"]
    rows = []

    for regime, grp in df.groupby("Regime"):
        years = max((grp.index.max() - grp.index.min()).days / 365.25, 0.25)
        avg_10y = round(float(grp["US10Y_Yield"].mean()), 2)
        avg_spread = round(float(grp["Spread_10Y_3M"].mean()), 2)
        for asset in assets:
            s = grp[asset].dropna()
            total_ret = (s.iloc[-1] / s.iloc[0]) - 1.0
            ann_ret = ((1.0 + total_ret) ** (1.0 / years) - 1.0) * 100
            ann_vol = s.pct_change().dropna().std() * np.sqrt(252) * 100
            mdd = calc_max_drawdown(s)
            rows.append(
                {
                    "Regime": regime,
                    "Asset": asset,
                    "Start_Price": round(float(s.iloc[0]), 2),
                    "End_Price": round(float(s.iloc[-1]), 2),
                    "Annualized_Return_Pct": round(float(ann_ret), 2),
                    "Annualized_Vol_Pct": round(float(ann_vol), 2),
                    "Max_Drawdown_Pct": mdd,
                    "Avg_US10Y_Pct": avg_10y,
                    "Avg_10Y_3M_Spread_Pct": avg_spread,
                }
            )
    return pd.DataFrame(rows)


def export_styled_excel(
    path: Path,
    scorecard: pd.DataFrame,
    macro_annual: pd.DataFrame,
    fomc_sep: pd.DataFrame,
    monthly: pd.DataFrame,
) -> None:
    """Write a clean, formatted multi-tab Excel workbook."""
    sheets = {
        "Regime_Scorecard": scorecard,
        "Macro_Annual_WB": macro_annual,
        "FOMC_SEP_2026_2029": fomc_sep,
        "Market_Monthly": monthly.reset_index(),
    }
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df_out = df.copy()
            if "Date" in df_out.columns:
                df_out["Date"] = pd.to_datetime(df_out["Date"]).dt.strftime("%Y-%m-%d")
            df_out.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            ws.freeze_panes = "A2"
            for col_idx, col_name in enumerate(df_out.columns, start=1):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                max_len = max(
                    len(str(col_name)),
                    int(df_out[col_name].astype(str).str.len().max() if len(df_out) else 10),
                )
                ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 42)


def style_ax(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", linestyle="--", alpha=0.45, color="#CBD5E1")
    ax.set_axisbelow(True)


def generate_charts(
    macro_annual: pd.DataFrame,
    daily: pd.DataFrame,
    fomc_sep: pd.DataFrame,
    scorecard: pd.DataFrame,
) -> None:
    plt.rcParams.update({
        "font.sans-serif": "DejaVu Sans",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#CBD5E1",
    })

    # Chart 1: US vs India Macro Resilience (World Bank 2019-2025)
    us = macro_annual[macro_annual["Country"] == "USA"].dropna(subset=["Real_GDP_Growth_Pct"])
    ind = macro_annual[macro_annual["Country"] == "IND"].dropna(subset=["Real_GDP_Growth_Pct"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), dpi=300)
    ax1.plot(us["Year"], us["Real_GDP_Growth_Pct"], marker="o", lw=2.4, color="#1D4ED8", label="U.S. Real GDP (%)")
    ax1.plot(ind["Year"], ind["Real_GDP_Growth_Pct"], marker="s", lw=2.4, color="#0D9488", label="India Real GDP (%)")
    ax1.axhline(0, color="#64748B", ls=":", lw=1.2)
    style_ax(ax1)
    ax1.set_title("Real GDP Growth: U.S. vs. India (2019–2025)", fontweight="bold", loc="left")
    ax1.set_ylabel("Annual % Change")
    ax1.legend(frameon=False)

    ax2.plot(us["Year"], us["CPI_Inflation_Pct"], marker="o", lw=2.4, color="#DC2626", label="U.S. CPI Inflation (%)")
    ax2.plot(us["Year"], us["Unemployment_Pct"], marker="^", lw=2.2, color="#0F172A", label="U.S. Unemployment (%)")
    ax2.axhline(2.0, color="#64748B", ls=":", lw=1.2, label="Fed 2.0% Target")
    style_ax(ax2)
    ax2.set_title("U.S. Inflation vs. Labor Resilience (2019–2025)", fontweight="bold", loc="left")
    ax2.set_ylabel("Percent (%)")
    ax2.legend(frameon=False)

    fig.suptitle("Macro Resilience Through Shocks & Rate Cycles (World Bank Data)", fontsize=13.5, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(CHARTS_DIR / "01_macro_resilience_us_vs_india.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Chart 2: Yield Curve Spread (10Y-3M) vs S&P 500
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.5, 6.8), dpi=300, sharex=True)
    ax1.plot(daily.index, daily["SP500"], color="#0F172A", lw=1.8, label="S&P 500 (^GSPC)")
    style_ax(ax1)
    ax1.set_title("S&P 500 Through Three Rate Regimes (2019–2026)", fontweight="bold", loc="left")
    ax1.set_ylabel("Index Level")
    ax1.legend(frameon=False, loc="upper left")

    spread = daily["Spread_10Y_3M"]
    ax2.plot(daily.index, spread, color="#1D4ED8", lw=1.6, label="10Y – 3M Treasury Spread (%)")
    ax2.fill_between(daily.index, spread, 0, where=(spread < 0), color="#FCA5A5", alpha=0.55, label="Inverted Curve (<0%)")
    ax2.axhline(0, color="#DC2626", ls="--", lw=1.2)
    style_ax(ax2)
    ax2.set_title("U.S. Yield Curve Spread (10Y ^TNX minus 3M ^IRX)", fontweight="bold", loc="left")
    ax2.set_ylabel("Spread (%)")
    ax2.legend(frameon=False, loc="lower left")

    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_yield_curve_vs_sp500_drawdown.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Chart 3: FOMC SEP Sept vs Dec 2026
    ff = fomc_sep[fomc_sep["Variable"] == "Federal Funds Rate (%)"]
    cp = fomc_sep[fomc_sep["Variable"] == "Core PCE Inflation (%)"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.2), dpi=300)
    x = np.arange(len(ff))
    w = 0.36
    ax1.bar(x - w / 2, ff["Sept_2026_Median"], width=w, color="#94A3B8", label="Sept 2026 SEP")
    ax1.bar(x + w / 2, ff["Dec_2026_Median"], width=w, color="#DC2626", label="Dec 9, 2026 SEP")
    ax1.set_xticks(x)
    ax1.set_xticklabels(ff["Horizon"].astype(str))
    style_ax(ax1)
    ax1.set_title("Fed Funds Median Path: Sept vs. Dec 2026", fontweight="bold", loc="left")
    ax1.set_ylabel("Rate (%)")
    ax1.legend(frameon=False)

    x2 = np.arange(len(cp))
    ax2.plot(x2, cp["Sept_2026_Median"], marker="o", ls="--", lw=2.0, color="#64748B", label="Sept 2026 Core PCE")
    ax2.plot(x2, cp["Dec_2026_Median"], marker="s", lw=2.4, color="#1D4ED8", label="Dec 2026 Core PCE")
    ax2.axhline(2.0, color="#0F172A", ls=":", lw=1.2, label="2.0% Target")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(cp["Horizon"].astype(str))
    style_ax(ax2)
    ax2.set_title("Core PCE Convergence Delayed Until 2029", fontweight="bold", loc="left")
    ax2.set_ylabel("Percent (%)")
    ax2.legend(frameon=False)

    fig.suptitle("Federal Reserve Summary of Economic Projections (Dec 9, 2026)", fontsize=13.5, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(CHARTS_DIR / "03_fomc_sep_sept_vs_dec2026.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Chart 4: Cross-Asset Annualized Return by Regime
    piv = scorecard.pivot(index="Asset", columns="Regime", values="Annualized_Return_Pct")
    ax = piv.plot(kind="bar", figsize=(12.2, 5.4), color=["#0D9488", "#D97706", "#1D4ED8"], width=0.72)
    ax.axhline(0, color="#0F172A", lw=1.0)
    style_ax(ax)
    ax.set_title("Cross-Asset Annualized Return (%) Across Three Fed Regimes (2019–2026)", fontweight="bold", loc="left", pad=12)
    ax.set_ylabel("Annualized Return (%)")
    ax.set_xlabel("")
    plt.xticks(rotation=0)
    plt.legend(frameon=False, title="")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "04_cross_asset_regime_scorecard.png", dpi=300, bbox_inches="tight")
    plt.close()


def main() -> None:
    print("Fetching World Bank macro data (2019-2025)...")
    macro_annual = build_macro_annual_df()
    macro_annual.to_csv(DATA_DIR / "macro_annual_worldbank.csv", index=False)

    print("Building Official FOMC SEP table (Sept vs. Dec 2026)...")
    fomc_sep = build_fomc_sep_df()
    fomc_sep.to_csv(DATA_DIR / "fomc_sep_dec2026_vs_sept2026.csv", index=False)

    print("Fetching daily market & Treasury yield data (2019-2026) via yfinance...")
    daily = fetch_market_daily()
    daily.to_csv(DATA_DIR / "market_daily_2019_2026.csv")

    monthly = build_monthly_df(daily)
    monthly.to_csv(DATA_DIR / "market_monthly_2019_2026.csv")

    scorecard = build_regime_scorecard(daily)
    scorecard.to_csv(DATA_DIR / "regime_scorecard_2019_2026.csv", index=False)

    excel_path = DATA_DIR / "us_macro_resilience_2019_2026.xlsx"
    export_styled_excel(excel_path, scorecard, macro_annual, fomc_sep, monthly)
    print(f"Exported Excel workbook -> {excel_path}")

    print("Generating 4 charts...")
    generate_charts(macro_annual, daily, fomc_sep, scorecard)
    print("Done! Regime Scorecard preview:")
    print(scorecard.to_string(index=False))


if __name__ == "__main__":
    main()
