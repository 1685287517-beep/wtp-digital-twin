#!/usr/bin/env python3
"""读取 Binance 公开行情（24 小时 Ticker）。

仅使用标准库，无需安装依赖。读取的是公开市场数据，
不涉及任何账户、下单或转账操作。

用法示例:
    # 打印默认交易对
    python3 binance_ticker.py

    # 指定交易对
    python3 binance_ticker.py BTCUSDT ETHUSDT SOLUSDT

    # 每 5 秒刷新一次
    python3 binance_ticker.py BTCUSDT --interval 5

    # 同时把每次抓取写入 CSV
    python3 binance_ticker.py BTCUSDT ETHUSDT --interval 5 --csv ticker.csv
"""

import argparse
import csv
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API_URL = "https://api.binance.com/api/v3/ticker/24hr"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"]


def make_ssl_context():
    """构建 SSL 上下文。

    某些 Python（尤其 macOS 上 python.org 版）默认信任库是空的，
    会导致 CERTIFICATE_VERIFY_FAILED。若装了 certifi 就优先用它的证书包，
    否则回退到系统默认。
    """
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


_SSL_CONTEXT = make_ssl_context()

# CSV 列
CSV_FIELDS = [
    "fetched_at",
    "symbol",
    "last_price",
    "price_change",
    "price_change_percent",
    "high_price",
    "low_price",
    "volume",
    "quote_volume",
]


def fetch_tickers(symbols):
    """抓取给定交易对的 24 小时行情。返回 dict 列表。

    用 symbols 参数一次请求多个交易对（Binance 支持批量查询）。
    """
    # Binance 批量查询格式: symbols=["BTCUSDT","ETHUSDT"]
    query = json.dumps(symbols, separators=(",", ":"))
    url = f"{API_URL}?symbols={urllib.parse.quote(query)}"

    req = urllib.request.Request(url, headers={"User-Agent": "binance-ticker/1.0"})
    with urllib.request.urlopen(req, timeout=10, context=_SSL_CONTEXT) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    # 单个 symbol 时 Binance 返回 dict，这里统一成 list
    if isinstance(data, dict):
        data = [data]
    return data


def to_row(item):
    """把 Binance 返回的原始字段整理成我们关心的行。"""
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "symbol": item["symbol"],
        "last_price": float(item["lastPrice"]),
        "price_change": float(item["priceChange"]),
        "price_change_percent": float(item["priceChangePercent"]),
        "high_price": float(item["highPrice"]),
        "low_price": float(item["lowPrice"]),
        "volume": float(item["volume"]),
        "quote_volume": float(item["quoteVolume"]),
    }


def print_table(rows):
    """把行情以对齐表格打印到终端。"""
    header = f"{'交易对':<12}{'最新价':>16}{'24h涨跌%':>12}{'24h最高':>16}{'24h最低':>16}{'成交量':>18}"
    print(header)
    print("-" * len(header))
    for r in rows:
        pct = r["price_change_percent"]
        # 涨绿跌红（终端 ANSI 颜色）
        color = "\033[32m" if pct >= 0 else "\033[31m"
        reset = "\033[0m"
        print(
            f"{r['symbol']:<12}"
            f"{r['last_price']:>16,.4f}"
            f"{color}{pct:>+11.2f}%{reset}"
            f"{r['high_price']:>16,.4f}"
            f"{r['low_price']:>16,.4f}"
            f"{r['volume']:>18,.2f}"
        )


def append_csv(path, rows):
    """把行追加写入 CSV，文件不存在时先写表头。"""
    write_header = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description="读取 Binance 24 小时行情 Ticker")
    parser.add_argument(
        "symbols",
        nargs="*",
        default=DEFAULT_SYMBOLS,
        help="交易对，如 BTCUSDT ETHUSDT（默认: %(default)s）",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0,
        help="循环刷新间隔（秒）。0 表示只抓取一次（默认）",
    )
    parser.add_argument(
        "--csv",
        metavar="PATH",
        help="把每次抓取结果追加写入该 CSV 文件",
    )
    args = parser.parse_args(argv)

    symbols = [s.upper() for s in args.symbols]

    try:
        while True:
            try:
                raw = fetch_tickers(symbols)
                rows = [to_row(item) for item in raw]
            except urllib.error.HTTPError as e:
                print(f"HTTP 错误 {e.code}: {e.read().decode('utf-8', 'ignore')}", file=sys.stderr)
                rows = []
            except urllib.error.URLError as e:
                print(f"网络错误: {e.reason}", file=sys.stderr)
                rows = []

            if rows:
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if args.interval > 0:
                    # 循环模式下清屏刷新，观感更好
                    os.system("cls" if os.name == "nt" else "clear")
                print(f"Binance 24h 行情  @ {ts}\n")
                print_table(rows)
                if args.csv:
                    append_csv(args.csv, rows)
                    print(f"\n已写入 {args.csv}（{len(rows)} 行）")

            if args.interval <= 0:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n已停止。")

    return 0


if __name__ == "__main__":
    sys.exit(main())
