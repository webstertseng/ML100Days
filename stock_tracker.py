#!/usr/bin/env python3
"""
股市追蹤程式 - Stock Market Tracker
支援即時行情查詢、歷史走勢、股票比較、監看模式

資料來源：
  - 預設使用模擬資料（隨機遊走），方便離線展示與測試
  - 可在 fetch_quote() / fetch_history() 中接入真實 API
    例如 yfinance、Alpha Vantage、Fugle 等
"""

import json
import math
import random
import time
import argparse
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box

console = Console()

# ─────────────────────────────────────────────
#  模擬資料 (Simulated Data)
# ─────────────────────────────────────────────

STOCK_INFO: dict[str, dict] = {
    # 美股
    "AAPL":  {"name": "Apple Inc.",            "base": 189.50, "currency": "USD", "exchange": "NASDAQ"},
    "MSFT":  {"name": "Microsoft Corp.",        "base": 415.20, "currency": "USD", "exchange": "NASDAQ"},
    "GOOGL": {"name": "Alphabet Inc.",          "base": 165.30, "currency": "USD", "exchange": "NASDAQ"},
    "AMZN":  {"name": "Amazon.com Inc.",        "base": 182.40, "currency": "USD", "exchange": "NASDAQ"},
    "TSLA":  {"name": "Tesla Inc.",             "base": 248.70, "currency": "USD", "exchange": "NASDAQ"},
    "NVDA":  {"name": "NVIDIA Corp.",           "base": 875.60, "currency": "USD", "exchange": "NASDAQ"},
    "META":  {"name": "Meta Platforms Inc.",    "base": 505.30, "currency": "USD", "exchange": "NASDAQ"},
    "NFLX":  {"name": "Netflix Inc.",           "base": 628.10, "currency": "USD", "exchange": "NASDAQ"},
    "BRK-B": {"name": "Berkshire Hathaway B",  "base": 407.80, "currency": "USD", "exchange": "NYSE"},
    "JPM":   {"name": "JPMorgan Chase & Co.",  "base": 202.50, "currency": "USD", "exchange": "NYSE"},
    # 指數
    "^GSPC": {"name": "S&P 500",               "base": 5100.0, "currency": "USD", "exchange": "INDEX"},
    "^DJI":  {"name": "道瓊工業平均指數",       "base": 38500.0,"currency": "USD", "exchange": "INDEX"},
    "^IXIC": {"name": "那斯達克綜合指數",       "base": 16200.0,"currency": "USD", "exchange": "INDEX"},
    "^N225": {"name": "日經225",                "base": 39000.0,"currency": "JPY", "exchange": "INDEX"},
    "^HSI":  {"name": "恆生指數",               "base": 17800.0,"currency": "HKD", "exchange": "INDEX"},
    "^TWII": {"name": "台灣加權指數",           "base": 20500.0,"currency": "TWD", "exchange": "INDEX"},
    # 台股
    "2330.TW": {"name": "台積電",              "base": 910.0,  "currency": "TWD", "exchange": "TWSE"},
    "2317.TW": {"name": "鴻海",                "base": 185.0,  "currency": "TWD", "exchange": "TWSE"},
    "2454.TW": {"name": "聯發科",              "base": 1320.0, "currency": "TWD", "exchange": "TWSE"},
    "2308.TW": {"name": "台達電",              "base": 380.0,  "currency": "TWD", "exchange": "TWSE"},
    "2412.TW": {"name": "中華電信",            "base": 124.0,  "currency": "TWD", "exchange": "TWSE"},
    # 加密貨幣 / 大宗商品
    "BTC-USD": {"name": "Bitcoin",             "base": 68000.0,"currency": "USD", "exchange": "CRYPTO"},
    "ETH-USD": {"name": "Ethereum",            "base": 3600.0, "currency": "USD", "exchange": "CRYPTO"},
    "GC=F":    {"name": "黃金期貨",             "base": 2320.0, "currency": "USD", "exchange": "CME"},
}

DEFAULT_WATCHLIST = ["AAPL", "MSFT", "GOOGL", "TSLA", "NVDA", "META", "^GSPC", "^DJI"]
TAIWAN_STOCKS     = ["2330.TW", "2317.TW", "2454.TW", "2308.TW", "2412.TW", "^TWII"]
MARKET_INDICES    = ["^GSPC", "^DJI", "^IXIC", "^N225", "^HSI", "^TWII", "GC=F", "BTC-USD"]


def _sim_price(base: float, seed: int, vol: float = 0.015) -> float:
    """以 seed 產生確定性的模擬現價（可重現）"""
    rng = random.Random(seed)
    drift = rng.gauss(0.0002, vol)
    return round(base * (1 + drift), 2)


def _sim_history(base: float, days: int, vol: float = 0.012) -> list[float]:
    """產生模擬歷史收盤價序列（隨機遊走）"""
    rng = random.Random(int(base * 137))
    prices = [base]
    for _ in range(days - 1):
        ret = rng.gauss(0.0003, vol)
        prices.append(round(prices[-1] * (1 + ret), 2))
    return prices


def fetch_quote(symbol: str) -> Optional[dict]:
    """
    取得單一股票即時報價。
    目前使用模擬資料；替換為真實 API 時只需修改此函式。
    """
    info = STOCK_INFO.get(symbol.upper())
    if not info:
        return None

    base = info["base"]
    seed = int(datetime.now().timestamp() / 60)   # 每分鐘固定值
    price = _sim_price(base, seed)
    prev  = _sim_price(base, seed - 1)
    day_high = round(max(price, prev) * random.uniform(1.001, 1.015), 2)
    day_low  = round(min(price, prev) * random.uniform(0.985, 0.999), 2)
    open_p   = round(prev * random.uniform(0.995, 1.005), 2)

    hist_90 = _sim_history(base, 90)
    w52_high = round(max(hist_90) * 1.05, 2)
    w52_low  = round(min(hist_90) * 0.95, 2)

    volume   = int(random.uniform(5e6, 80e6))
    mkt_cap  = price * random.uniform(5e9, 3e12) if "." not in symbol else 0

    return {
        "symbol":       symbol.upper(),
        "name":         info["name"],
        "price":        price,
        "prev_close":   prev,
        "open":         open_p,
        "high":         day_high,
        "low":          day_low,
        "volume":       volume,
        "market_cap":   mkt_cap,
        "currency":     info["currency"],
        "exchange":     info["exchange"],
        "market_state": "REGULAR",
        "52w_high":     w52_high,
        "52w_low":      w52_low,
    }


def fetch_quotes_batch(symbols: list[str]) -> list[dict]:
    results = []
    for s in symbols:
        q = fetch_quote(s)
        if q:
            results.append(q)
        else:
            console.print(f"[yellow]找不到股票代號: {s}[/yellow]")
    return results


def fetch_history(symbol: str, period: str = "1mo") -> Optional[pd.DataFrame]:
    """
    取得歷史收盤價。
    目前使用模擬資料；替換為真實 API 時只需修改此函式。
    """
    info = STOCK_INFO.get(symbol.upper())
    if not info:
        return None

    days_map = {"1w": 7, "1mo": 30, "3mo": 90, "6mo": 180, "1y": 252}
    days = days_map.get(period, 30)

    closes = _sim_history(info["base"], days)
    end    = datetime.today().date()
    dates  = [end - timedelta(days=days - 1 - i) for i in range(days)]

    df = pd.DataFrame({"date": pd.to_datetime(dates), "close": closes})
    return df


# ─────────────────────────────────────────────
#  格式化工具
# ─────────────────────────────────────────────

def format_number(n: float, decimals: int = 2) -> str:
    if not n:
        return "N/A"
    for threshold, suffix in [(1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")]:
        if abs(n) >= threshold:
            return f"{n / threshold:.{decimals}f}{suffix}"
    return f"{n:.{decimals}f}"


def draw_sparkline(values: list[float], width: int = 30) -> str:
    """繪製 Braille 風格的 ASCII 走勢圖"""
    bars = "▁▂▃▄▅▆▇█"
    valid = [v for v in values if v is not None]
    if len(valid) < 2:
        return "-" * width

    step    = max(1, len(valid) // width)
    sampled = valid[::step][:width]
    lo, hi  = min(sampled), max(sampled)
    rng     = hi - lo or 1

    result = "".join(bars[int((v - lo) / rng * (len(bars) - 1))] for v in sampled)
    color  = "bright_green" if sampled[-1] >= sampled[0] else "bright_red"
    return f"[{color}]{result}[/{color}]"


# ─────────────────────────────────────────────
#  UI 元件
# ─────────────────────────────────────────────

def build_quote_table(quotes: list[dict], title: str = "股市追蹤") -> Table:
    table = Table(
        title=title,
        box=box.ROUNDED,
        header_style="bold cyan",
        border_style="bright_blue",
        expand=True,
    )
    table.add_column("代號",   style="bold white",   width=10)
    table.add_column("名稱",                          width=22)
    table.add_column("現價",   justify="right",       width=12)
    table.add_column("漲跌",   justify="right",       width=10)
    table.add_column("漲跌%",  justify="right",       width=9)
    table.add_column("開盤",   justify="right",       width=10)
    table.add_column("最高",   justify="right",       width=10)
    table.add_column("最低",   justify="right",       width=10)
    table.add_column("成交量", justify="right",       width=9)
    table.add_column("市值",   justify="right",       width=9)
    table.add_column("狀態",   justify="center",      width=6)

    for q in quotes:
        price  = q["price"]
        prev   = q["prev_close"]
        change = price - prev if prev else 0
        pct    = (change / prev * 100) if prev else 0
        curr   = q["currency"]

        color = "bright_green" if change >= 0 else "bright_red"
        arrow = "▲" if change >= 0 else "▼"
        sign  = "+" if change >= 0 else ""

        state_map = {
            "REGULAR": ("OPEN", "green"),
            "PRE":     ("盤前",  "yellow"),
            "POST":    ("盤後",  "blue"),
            "CLOSED":  ("收盤",  "red"),
        }
        state_label, state_color = state_map.get(q["market_state"], ("N/A", "white"))

        table.add_row(
            q["symbol"],
            q["name"][:22],
            f"[{color}]{curr} {price:,.2f}[/{color}]",
            f"[{color}]{arrow} {sign}{change:,.2f}[/{color}]",
            f"[{color}]{sign}{pct:.2f}%[/{color}]",
            f"{q['open']:,.2f}" if q["open"] else "N/A",
            f"[green]{q['high']:,.2f}[/green]" if q["high"] else "N/A",
            f"[red]{q['low']:,.2f}[/red]" if q["low"] else "N/A",
            format_number(q["volume"], 0),
            format_number(q["market_cap"]),
            f"[{state_color}]{state_label}[/{state_color}]",
        )
    return table


def show_detail(symbol: str) -> None:
    """顯示單支股票詳細資料 + 走勢圖"""
    q = fetch_quote(symbol)
    if not q:
        console.print(f"[red]找不到股票代號: {symbol}[/red]")
        return

    price  = q["price"]
    prev   = q["prev_close"]
    change = price - prev if prev else 0
    pct    = (change / prev * 100) if prev else 0
    curr   = q["currency"]
    color  = "bright_green" if change >= 0 else "bright_red"
    sign   = "+" if change >= 0 else ""

    title_txt = Text()
    title_txt.append(f"{q['symbol']}  ", style="bold white")
    title_txt.append(f"{q['name']}  ", style="dim white")
    title_txt.append(f"[{q['exchange']}]", style="dim cyan")
    title_txt.append(f"\n{curr} {price:,.2f}  ", style=f"bold {color}")
    title_txt.append(f"{sign}{change:,.2f} ({sign}{pct:.2f}%)", style=color)
    console.print(Panel(title_txt, border_style="bright_blue"))

    # 關鍵指標
    items = [
        ("開盤",    f"{q['open']:,.2f}"),
        ("最高",    f"[green]{q['high']:,.2f}[/green]"),
        ("最低",    f"[red]{q['low']:,.2f}[/red]"),
        ("前收盤",  f"{prev:,.2f}"),
        ("52週高",  f"{q['52w_high']:,.2f}"),
        ("52週低",  f"{q['52w_low']:,.2f}"),
        ("成交量",  format_number(q["volume"], 0)),
        ("市值",    format_number(q["market_cap"])),
    ]
    stat = Table(box=box.SIMPLE, show_header=False, expand=True)
    stat.add_column("k", style="dim cyan", width=10)
    stat.add_column("v", justify="right")
    stat.add_column("k", style="dim cyan", width=10)
    stat.add_column("v", justify="right")
    for i in range(0, len(items), 2):
        row = list(items[i]) + (list(items[i+1]) if i+1 < len(items) else ["", ""])
        stat.add_row(*row)
    console.print(stat)

    # 歷史走勢
    for period, label in [("3mo", "近3個月"), ("1y", "近1年")]:
        df = fetch_history(symbol, period)
        if df is not None and not df.empty:
            spark = draw_sparkline(df["close"].tolist(), width=60)
            d0 = df["date"].iloc[0].date()
            d1 = df["date"].iloc[-1].date()
            console.print(Panel(
                Text.from_markup(f"{d0} ~ {d1}\n{spark}"),
                title=f"{label}走勢圖",
                border_style="dim blue",
            ))

    # 近10日收盤表格
    df = fetch_history(symbol, "1mo")
    if df is not None and not df.empty:
        hist_tbl = Table(title="近10日收盤", box=box.SIMPLE, header_style="bold cyan")
        hist_tbl.add_column("日期", style="dim white")
        hist_tbl.add_column("收盤價", justify="right")
        hist_tbl.add_column("日漲跌%", justify="right")
        recent = df.tail(10).reset_index(drop=True)
        for i, row in recent.iterrows():
            day_pct = 0.0 if i == 0 else (
                (row["close"] - recent.loc[i-1, "close"]) / recent.loc[i-1, "close"] * 100
            )
            c = "bright_green" if day_pct >= 0 else "bright_red"
            s = "+" if day_pct >= 0 else ""
            hist_tbl.add_row(
                str(row["date"].date()),
                f"{row['close']:,.2f}",
                f"[{c}]{s}{day_pct:.2f}%[/{c}]",
            )
        console.print(hist_tbl)


def compare_stocks(symbols: list[str]) -> None:
    """月度走勢比較表"""
    table = Table(
        title="股票月度比較",
        box=box.ROUNDED,
        header_style="bold cyan",
        border_style="bright_blue",
    )
    table.add_column("代號",   style="bold white", width=12)
    table.add_column("現價",   justify="right",    width=14)
    table.add_column("月漲跌%", justify="right",   width=10)
    table.add_column("月高",   justify="right",    width=10)
    table.add_column("月低",   justify="right",    width=10)
    table.add_column("走勢",                        width=35)

    for sym in symbols:
        q  = fetch_quote(sym)
        df = fetch_history(sym, "1mo")
        if not q or df is None or df.empty:
            table.add_row(sym, "N/A", "N/A", "N/A", "N/A", "N/A")
            continue

        first     = df["close"].iloc[0]
        last      = df["close"].iloc[-1]
        month_pct = (last - first) / first * 100 if first else 0
        c  = "bright_green" if month_pct >= 0 else "bright_red"
        s  = "+" if month_pct >= 0 else ""
        table.add_row(
            sym,
            f"{q['currency']} {q['price']:,.2f}",
            f"[{c}]{s}{month_pct:.2f}%[/{c}]",
            f"[green]{df['close'].max():,.2f}[/green]",
            f"[red]{df['close'].min():,.2f}[/red]",
            Text.from_markup(draw_sparkline(df["close"].tolist(), width=30)),
        )
    console.print(table)


def watch_mode(symbols: list[str], interval: int = 30) -> None:
    """每隔 interval 秒重新整理報價"""
    console.print(f"[cyan]監看模式 - 每 {interval} 秒更新，Ctrl+C 結束[/cyan]\n")
    try:
        while True:
            quotes = fetch_quotes_batch(symbols)
            now    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            console.clear()
            console.print(build_quote_table(quotes, f"即時監看 - {now}"))
            console.print(f"[dim]下次更新: {interval} 秒後  |  Ctrl+C 結束[/dim]")
            time.sleep(interval)
    except KeyboardInterrupt:
        console.print("\n[yellow]已結束監看模式[/yellow]")


def list_supported_symbols() -> None:
    """列出所有支援的股票代號"""
    tbl = Table(title="支援的股票代號", box=box.ROUNDED,
                header_style="bold cyan", border_style="bright_blue")
    tbl.add_column("代號",   style="bold white", width=12)
    tbl.add_column("名稱",                        width=24)
    tbl.add_column("貨幣",   justify="center",    width=6)
    tbl.add_column("交易所", justify="center",    width=8)
    tbl.add_column("基準價", justify="right",     width=12)
    for sym, info in STOCK_INFO.items():
        tbl.add_row(sym, info["name"], info["currency"],
                    info["exchange"], f"{info['base']:,.2f}")
    console.print(tbl)


# ─────────────────────────────────────────────
#  互動選單
# ─────────────────────────────────────────────

def interactive_menu() -> None:
    watchlist = list(DEFAULT_WATCHLIST)

    while True:
        console.print("\n[bold cyan]╔══════════════════════════╗[/bold cyan]")
        console.print("[bold cyan]║    股市追蹤程式 v1.0     ║[/bold cyan]")
        console.print("[bold cyan]╚══════════════════════════╝[/bold cyan]")
        console.print(" [1] 查看自選清單")
        console.print(" [2] 全球市場總覽")
        console.print(" [3] 台股追蹤")
        console.print(" [4] 查詢股票詳情")
        console.print(" [5] 比較多支股票")
        console.print(" [6] 即時監看模式")
        console.print(" [7] 管理自選清單")
        console.print(" [8] 查看所有支援代號")
        console.print(" [0] 離開")

        choice = console.input("\n[yellow]請選擇功能 (0-8): [/yellow]").strip()

        if choice == "1":
            quotes = fetch_quotes_batch(watchlist)
            now    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            console.print(build_quote_table(quotes, f"自選清單 - {now}"))

        elif choice == "2":
            quotes = fetch_quotes_batch(MARKET_INDICES)
            console.print(build_quote_table(quotes, "全球市場總覽"))

        elif choice == "3":
            quotes = fetch_quotes_batch(TAIWAN_STOCKS)
            console.print(build_quote_table(quotes, "台股追蹤"))

        elif choice == "4":
            sym = console.input("[yellow]輸入代號 (例: AAPL, 2330.TW): [/yellow]").strip().upper()
            if sym:
                show_detail(sym)

        elif choice == "5":
            raw = console.input("[yellow]輸入代號 (空格分隔, 例: AAPL MSFT TSLA): [/yellow]").strip().upper()
            syms = [s for s in raw.split() if s]
            if syms:
                compare_stocks(syms)

        elif choice == "6":
            raw = console.input(
                f"[yellow]監看代號 (空白=自選清單, 例: AAPL TSLA): [/yellow]"
            ).strip().upper()
            syms = [s for s in raw.split() if s] or watchlist
            iv_s = console.input("[yellow]更新間隔秒數 (預設 30): [/yellow]").strip()
            interval = int(iv_s) if iv_s.isdigit() else 30
            watch_mode(syms, interval)

        elif choice == "7":
            console.print(f"\n目前自選清單: {watchlist}")
            console.print(" [a] 新增  [r] 移除  [c] 重設預設  [Enter] 返回")
            sub = console.input("[yellow]選擇: [/yellow]").strip().lower()
            if sub == "a":
                sym = console.input("[yellow]新增代號: [/yellow]").strip().upper()
                if sym and sym not in watchlist:
                    watchlist.append(sym)
                    console.print(f"[green]已新增 {sym}[/green]")
            elif sub == "r":
                sym = console.input("[yellow]移除代號: [/yellow]").strip().upper()
                if sym in watchlist:
                    watchlist.remove(sym)
                    console.print(f"[yellow]已移除 {sym}[/yellow]")
            elif sub == "c":
                watchlist = list(DEFAULT_WATCHLIST)
                console.print("[green]已重設為預設清單[/green]")

        elif choice == "8":
            list_supported_symbols()

        elif choice == "0":
            console.print("[cyan]感謝使用，再見！[/cyan]")
            break
        else:
            console.print("[red]無效選項[/red]")


# ─────────────────────────────────────────────
#  CLI 入口
# ─────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="股市追蹤程式 - Stock Market Tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例:
  python3 stock_tracker.py                        # 互動選單
  python3 stock_tracker.py -s AAPL MSFT TSLA      # 查詢指定股票
  python3 stock_tracker.py -d NVDA                # 顯示詳情
  python3 stock_tracker.py -c AAPL MSFT GOOGL     # 月度比較
  python3 stock_tracker.py -m                     # 全球市場總覽
  python3 stock_tracker.py --taiwan               # 台股追蹤
  python3 stock_tracker.py -w AAPL TSLA -i 15    # 每15秒監看
  python3 stock_tracker.py --list                 # 列出所有支援代號
        """,
    )
    parser.add_argument("-s", "--stocks",  nargs="+",             help="查詢指定股票代號")
    parser.add_argument("-d", "--detail",  metavar="SYMBOL",      help="顯示單支股票詳情")
    parser.add_argument("-c", "--compare", nargs="+",             help="比較多支股票月度走勢")
    parser.add_argument("-m", "--market",  action="store_true",   help="全球市場總覽")
    parser.add_argument("-w", "--watch",   nargs="+",             help="即時監看模式")
    parser.add_argument("-i", "--interval",type=int, default=30,  help="監看更新間隔秒數 (預設: 30)")
    parser.add_argument("--taiwan",        action="store_true",   help="台股追蹤")
    parser.add_argument("--list",          action="store_true",   help="列出所有支援代號")
    args = parser.parse_args()

    if args.list:
        list_supported_symbols()
    elif args.detail:
        show_detail(args.detail.upper())
    elif args.compare:
        compare_stocks([s.upper() for s in args.compare])
    elif args.market:
        quotes = fetch_quotes_batch(MARKET_INDICES)
        console.print(build_quote_table(quotes, "全球市場總覽"))
    elif args.watch:
        watch_mode([s.upper() for s in args.watch], args.interval)
    elif args.taiwan:
        quotes = fetch_quotes_batch(TAIWAN_STOCKS)
        console.print(build_quote_table(quotes, "台股追蹤"))
    elif args.stocks:
        quotes = fetch_quotes_batch([s.upper() for s in args.stocks])
        now    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        console.print(build_quote_table(quotes, f"股票報價 - {now}"))
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
