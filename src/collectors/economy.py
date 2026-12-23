"""Coletores de indicadores macroeconômicos (World Bank + câmbio via yfinance)."""

import time
import pandas as pd
import wbgapi as wb
import yfinance as yf

COUNTRY_ISO3 = {"KR": "KOR", "JP": "JPN", "TH": "THA"}
ISO3_TO_ISO2 = {v: k for k, v in COUNTRY_ISO3.items()}

WB_INDICATORS = {
    "NY.GDP.PCAP.PP.CD": "PIB per capita (PPP, US$)",
    "IT.NET.USER.ZS": "Usuários de Internet (% pop.)",
    "SP.URB.TOTL.IN.ZS": "População Urbana (%)",
    "FP.CPI.TOTL.ZG": "Inflação anual (%)",
}

FX_TICKERS = {
    "KR": ("KRW=X", "USD/KRW"),
    "JP": ("JPY=X", "USD/JPY"),
    "TH": ("THB=X", "USD/THB"),
}


def fetch_world_bank_indicators(start_year: int = 2018, end_year: int = 2025) -> pd.DataFrame:
    """Busca indicadores estruturais recentes do Banco Mundial para KR, JP e TH."""
    records = []
    economies = list(COUNTRY_ISO3.values())
    years = range(start_year, end_year + 1)

    for code, name in WB_INDICATORS.items():
        df = None
        for attempt in range(3):
            try:
                df = wb.data.DataFrame(code, economies, years, numericTimeKeys=True)
                break
            except Exception:
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
        if df is None:
            continue
        time.sleep(1.5)
        for iso3, row in df.iterrows():
            iso2 = ISO3_TO_ISO2.get(str(iso3), str(iso3))
            for yr, val in row.items():
                if pd.notna(val):
                    records.append(
                        {
                            "period": str(yr),
                            "country_code": iso2,
                            "indicator_code": code,
                            "indicator_name": name,
                            "value": float(val),
                            "source": "world_bank",
                        }
                    )

    return pd.DataFrame(records)


def fetch_fx_momentum(period: str = "1mo") -> pd.DataFrame:
    """Calcula a variação cambial recente (proxy de pressão econômica de curto prazo)."""
    records = []
    for country_code, (ticker, label) in FX_TICKERS.items():
        hist = yf.Ticker(ticker).history(period=period)
        if hist.empty or len(hist) < 2:
            continue
        latest_date = hist.index[-1].strftime("%Y-%m-%d")
        close_now = float(hist["Close"].iloc[-1])
        close_start = float(hist["Close"].iloc[0])
        pct_change = ((close_now - close_start) / close_start) * 100.0

        records.extend(
            [
                {
                    "period": latest_date,
                    "country_code": country_code,
                    "indicator_code": f"FX_{label}",
                    "indicator_name": f"Câmbio {label}",
                    "value": round(close_now, 4),
                    "source": "yfinance",
                },
                {
                    "period": latest_date,
                    "country_code": country_code,
                    "indicator_code": f"FX_{label}_30D_PCT",
                    "indicator_name": f"Variação 30d {label} (%)",
                    "value": round(pct_change, 4),
                    "source": "yfinance",
                },
            ]
        )

    return pd.DataFrame(records)
