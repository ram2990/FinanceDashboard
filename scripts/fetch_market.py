"""Builds market-data.json for the Finance Dashboard's Portfolio Analyser.

Runs in GitHub Actions on weekdays after the NSE close. Universe: the Nifty 500
plus any extra NSE symbols listed in symbols.txt. Prices and fundamentals come
from Yahoo Finance through the yfinance package. No personal data is read or written.
"""
import csv, io, json, math, os, sys, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import requests
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "market-data.json")
CACHE = os.path.join(ROOT, "data", "nifty500.csv")
LISTS = [
    "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv",
    "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv",
]
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}


def universe():
    text = None
    for url in LISTS:
        try:
            r = requests.get(url, headers=UA, timeout=30)
            if r.ok and "Symbol" in r.text[:500]:
                text = r.text
                os.makedirs(os.path.dirname(CACHE), exist_ok=True)
                open(CACHE, "w", encoding="utf-8").write(text)
                break
        except Exception as e:  # network hiccup: try the next source
            print("list fetch failed", url, e, file=sys.stderr)
    if text is None and os.path.exists(CACHE):
        text = open(CACHE, encoding="utf-8").read()
    rows = {}
    if text:
        for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
            sym = (r.get("Symbol") or "").strip().upper()
            if sym:
                rows[sym] = {"symbol": sym, "name": (r.get("Company Name") or "").strip(),
                             "sector": (r.get("Industry") or "").strip() or None,
                             "isin": (r.get("ISIN Code") or "").strip() or None}
    extra = os.path.join(ROOT, "symbols.txt")
    if os.path.exists(extra):
        for line in open(extra, encoding="utf-8"):
            sym = line.split("#")[0].strip().upper()
            if sym and sym not in rows:
                rows[sym] = {"symbol": sym, "name": None, "sector": None, "isin": None}
    return rows


def clean(x, scale=1.0, nd=2):
    try:
        v = float(x) * scale
    except (TypeError, ValueError):
        return None
    return round(v, nd) if math.isfinite(v) else None


def prices(symbols):
    """One batch download of a year of daily closes: price, 1y return, 52-week range."""
    out = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:i + 100]
        tick = [s + ".NS" for s in chunk]
        try:
            df = yf.download(tick, period="1y", interval="1d", auto_adjust=True, progress=False, group_by="ticker", threads=True)
        except Exception as e:
            print("download failed", e, file=sys.stderr)
            continue
        for s, t in zip(chunk, tick):
            try:
                sub = df[t] if len(tick) > 1 else df
                c = sub["Close"].dropna()
                if len(c) < 2:
                    continue
                out[s] = {"price": clean(c.iloc[-1]), "prevClose": clean(c.iloc[-2]),
                          "high52": clean(sub["High"].dropna().max()), "low52": clean(sub["Low"].dropna().min()),
                          "ret1y": clean((c.iloc[-1] / c.iloc[0] - 1) * 100, nd=1) if len(c) > 200 else None,
                          "asOf": str(c.index[-1].date())}
            except Exception:
                pass
        time.sleep(1)
    return out


def fundamentals(sym):
    for attempt in range(3):
        try:
            i = yf.Ticker(sym + ".NS").info or {}
            de = clean(i.get("debtToEquity"))
            return sym, {
                "name": i.get("longName") or i.get("shortName"),
                "yahooSector": i.get("sector"), "industry": i.get("industry"),
                "marketCap": clean(i.get("marketCap"), nd=0),
                "pe": clean(i.get("trailingPE")), "forwardPe": clean(i.get("forwardPE")),
                "pb": clean(i.get("priceToBook")),
                "roe": clean(i.get("returnOnEquity"), 100, 1),
                "de": round(de / 100, 2) if de is not None else None,
                "divYield": clean(i.get("dividendYield"), 1, 2),
                "profitMargin": clean(i.get("profitMargins"), 100, 1),
                "earningsGrowth": clean(i.get("earningsGrowth"), 100, 1),
                "revenueGrowth": clean(i.get("revenueGrowth"), 100, 1),
                "beta": clean(i.get("beta")),
            }
        except Exception as e:
            time.sleep(2 + attempt * 3)
            err = e
    print("fundamentals failed", sym, err, file=sys.stderr)
    return sym, {}


def main():
    base = universe()
    if not base:
        sys.exit("No stock list available")
    syms = sorted(base)
    px = prices(syms)
    with ThreadPoolExecutor(max_workers=6) as ex:
        fu = dict(ex.map(fundamentals, syms))
    old = {}
    if os.path.exists(OUT):
        try:
            old = {s["symbol"]: s for s in json.load(open(OUT, encoding="utf-8")).get("stocks", [])}
        except Exception:
            pass
    stocks = []
    for s in syms:
        row = dict(base[s])
        f = {k: v for k, v in fu.get(s, {}).items() if v is not None}
        if not f and s in old:  # keep yesterday's fundamentals if today's call failed
            f = {k: old[s].get(k) for k in ("marketCap", "pe", "forwardPe", "pb", "roe", "de", "divYield", "profitMargin", "earningsGrowth", "revenueGrowth", "beta", "industry")}
        row.update({k: v for k, v in f.items() if k not in ("name",) or not row.get("name")})
        row["sector"] = row.get("sector") or f.get("yahooSector") or "Other"
        row.pop("yahooSector", None)
        p = px.get(s) or ({k: old[s].get(k) for k in ("price", "prevClose", "high52", "low52", "ret1y", "asOf")} if s in old else {})
        row.update(p)
        if row.get("price") is None:
            continue
        stocks.append(row)
    if len(stocks) < len(syms) * 0.5:
        sys.exit(f"Only {len(stocks)} of {len(syms)} stocks have prices; keeping the previous file")
    data = {"app": "BharaniramMarketData", "version": 1,
            "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "source": "Yahoo Finance (yfinance), Nifty 500 list from NSE",
            "stocks": stocks}
    json.dump(data, open(OUT, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    print(f"wrote {len(stocks)} stocks")


if __name__ == "__main__":
    main()
