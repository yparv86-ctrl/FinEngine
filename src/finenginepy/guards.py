from math import isfinite
import re
import pandas as pd

TICKER_REGEX = re.compile(r"^[A-Z0-9.\-]{1,10}$")


class ValuationError(Exception):
    """Custom exception raised when a company cannot be reliably valued."""
    pass


def positive_share_count(value):
    try:
        shares = float(value)
    except (TypeError, ValueError, OverflowError):
        return False
    return not isinstance(value, bool) and isfinite(shares) and shares > 0


def sanitize_ticker(raw_ticker: str) -> str:
    """
    Validates and normalizes a stock ticker symbol.
    Blocks XSS payloads, SQL/command characters, and malformed inputs.
    """
    cleaned = (raw_ticker or "").strip().upper()
    if not cleaned or not TICKER_REGEX.match(cleaned):
        raise ValuationError(
            "Security Guardrail: Invalid ticker format. "
            "Tickers must be 1–10 standard alphanumeric characters (e.g., AAPL, BRK-B)."
        )
    return cleaned


def sanitize_peer_list(raw_peers: str, max_peers: int = 8) -> tuple[str, ...]:
    """
    Validates a comma-separated peer string, deduplicates entries, and caps
    the total count to prevent API rate-limit exhaustion / DoS.
    """
    if not raw_peers or not raw_peers.strip():
        return ()

    tokens = [t.strip().upper() for t in raw_peers.split(",") if t.strip()]
    valid_peers: list[str] = []

    for token in tokens:
        if not TICKER_REGEX.match(token):
            raise ValuationError(
                "Security Guardrail: Invalid peer ticker format detected. "
                "Only standard alphanumeric ticker symbols (1–10 chars) are permitted."
            )
        if token not in valid_peers:
            valid_peers.append(token)
        if len(valid_peers) >= max_peers:
            break

    return tuple(valid_peers)


def validate_company(info: dict, clean_data: pd.DataFrame) -> str:
    """
    Inspects company metadata and financial statements to enforce institutional
    guardrails and route the asset to either DDM (Financials) or 3-Stage DCF.
    """
    print("\n[+] Inspecting company profile and routing...")

    if not info or not isinstance(info, dict):
        raise ValuationError("Valuation Halted: No fundamental market profile found for this ticker.")

    quote_type = str(info.get("quoteType") or "EQUITY").upper()
    if quote_type not in ("EQUITY", "ADR"):
        raise ValuationError(
            f"Valuation Halted: Asset type '{quote_type}' is not a standard operating equity. "
            "ETFs, Mutual Funds, Indices, and Options cannot be valued via corporate DCF/DDM."
        )

    sector = str(info.get("sector") or "Unknown")
    industry = str(info.get("industry") or "Unknown")

    forbidden_sectors = {"Financial Services", "Financial"}
    forbidden_industries = (
        "Banks—Diversified",
        "Banks—Regional",
        "Insurance—Life",
        "Insurance—Diversified",
        "Insurance—Property & Casualty",
        "Capital Markets",
    )

    # ROUTE 1: Financial Institutions -> DDM
    if sector in forbidden_sectors or any(ind in industry for ind in forbidden_industries):
        div_rate = float(info.get("dividendRate") or info.get("trailingAnnualDividendRate") or 0.0)
        if div_rate <= 0:
            raise ValuationError(
                f"Valuation Halted: Financial institution ({sector}) does not currently pay a positive dividend, "
                "making the Dividend Discount Model (DDM) inapplicable."
            )
        print(f"[*] ROUTER: {sector} detected. Bypassing DCF and routing to Dividend Discount Model (DDM).")
        return "DDM"

    # ROUTE 2: Standard Operating Companies -> 3-Stage DCF
    if clean_data is None or clean_data.empty or "FCFF" not in clean_data.columns:
        raise ValuationError(
            "Valuation Halted: Annual cash-flow statements are unavailable for this ticker. Check the symbol (Apple is AAPL) or retry later."
        )

    valid_fcf = clean_data["FCFF"].tail(1).dropna()
    if valid_fcf.empty:
        raise ValuationError(
            "Valuation Halted: Latest FCFF cannot be reconciled from the available statements."
        )

    latest_fcf = float(valid_fcf.iloc[-1])
    if latest_fcf <= 0:
        raise ValuationError(
            f"Valuation Halted: Latest annual Free Cash Flow is non-positive (${latest_fcf / 1e6:,.2f}M). "
            "Standard 3-Stage DCF requires positive baseline cash generation."
        )

    if not positive_share_count(info.get("sharesOutstanding")):
        raise ValuationError(
            "Valuation Halted: A valid outstanding share count is unavailable. Retry when the provider has share data."
        )

    print(f"[✓] ROUTER: Sector is '{sector}'. Routing to 3-Stage DCF.")
    return "DCF"