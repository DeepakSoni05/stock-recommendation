"""Opt-in end-to-end provider check. No market figures printed or stored."""
import argparse
from . import market, research


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--symbol", default="TCS.NS", help="Supported ticker, e.g. TCS.NS")
    args=p.parse_args()
    s=args.symbol.strip().upper()
    try:
        matches=market.search(s)
        if not any(row["symbol"] == s for row in matches):
            print("Search did not return the exact requested listing; verify ticker and provider coverage.")
        else:
            print("Company search: OK")
        market.analyze_market([s])
        print("Daily history and index comparison: OK")
        data=research.company(s)
        for section in ("fundamentals","quarterly","news"):
            print(f"{section}: {'unavailable' if section in data['errors'] else 'OK'}")
    except (ValueError, market.MarketDataError) as exc:
        print("Provider check failed: "+str(exc))
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
