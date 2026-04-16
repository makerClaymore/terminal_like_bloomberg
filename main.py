import yfinance as yf
import plotext as plt
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from rich.text import Text
from rich import box
import sys

console = Console()


def format_large_number(n):
    if n is None:
        return "N/A"
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    return f"{n:,.0f}"


def get_period_choice():
    periods = {
        "1": ("5d",  "5 jours"),
        "2": ("1mo", "1 mois"),
        "3": ("3mo", "3 mois"),
        "4": ("6mo", "6 mois"),
        "5": ("1y",  "1 an"),
        "6": ("2y",  "2 ans"),
    }
    console.print("\n[bold cyan]Période :[/bold cyan]")
    for key, (_, label) in periods.items():
        console.print(f"  [{key}] {label}")
    choice = input("Choix (défaut 2 = 1 mois) : ").strip() or "2"
    return periods.get(choice, ("1mo", "1 mois"))


def fetch_ticker_data(symbol: str, period: str):
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period=period)
    if hist.empty:
        return None, None
    try:
        info = ticker.info
    except Exception:
        info = {}
    return hist, info


def print_main_table(symbol: str, hist, info: dict):
    last_price   = hist["Close"].iloc[-1]
    prev_price   = hist["Close"].iloc[-2]
    change       = last_price - prev_price
    pct_change   = (change / prev_price) * 100
    period_high  = hist["High"].max()
    period_low   = hist["Low"].min()
    avg_volume   = hist["Volume"].mean()
    last_volume  = hist["Volume"].iloc[-1]

    color = "green" if change >= 0 else "red"
    arrow = "▲" if change >= 0 else "▼"

    table = Table(
        title=f"[bold]{symbol.upper()}[/bold]  —  {info.get('longName', '')}",
        box=box.ROUNDED,
        border_style="bright_blue",
        show_lines=True,
    )
    table.add_column("Indicateur",   style="bold white",  min_width=22)
    table.add_column("Valeur",       justify="right",     min_width=18)

    table.add_row("Prix actuel",
                  f"[{color} bold]{last_price:.2f} {info.get('currency','USD')}[/{color} bold]")
    table.add_row("Variation",
                  f"[{color}]{arrow} {change:+.2f}  ({pct_change:+.2f}%)[/{color}]")
    table.add_row("Haut (période)",  f"{period_high:.2f}")
    table.add_row("Bas  (période)",  f"{period_low:.2f}")
    table.add_row("Volume (dernier)", format_large_number(last_volume))
    table.add_row("Volume (moy.)",   format_large_number(avg_volume))

    fund = Table(
        title="Fondamentaux",
        box=box.ROUNDED,
        border_style="bright_magenta",
        show_lines=True,
    )
    fund.add_column("Métrique",  style="bold white",  min_width=22)
    fund.add_column("Valeur",    justify="right",      min_width=18)

    market_cap  = info.get("marketCap")
    pe_ratio    = info.get("trailingPE")
    eps         = info.get("trailingEps")
    week52_high = info.get("fiftyTwoWeekHigh")
    week52_low  = info.get("fiftyTwoWeekLow")
    dividend    = info.get("dividendYield")
    beta        = info.get("beta")

    fund.add_row("Market Cap",       format_large_number(market_cap))
    fund.add_row("P/E ratio",        f"{pe_ratio:.2f}" if pe_ratio else "N/A")
    fund.add_row("EPS",              f"{eps:.2f}"      if eps      else "N/A")
    fund.add_row("52-sem. Haut",     f"{week52_high:.2f}" if week52_high else "N/A")
    fund.add_row("52-sem. Bas",      f"{week52_low:.2f}"  if week52_low  else "N/A")
    fund.add_row("Dividende yield",  f"{dividend*100:.2f}%" if dividend else "N/A")
    fund.add_row("Bêta",             f"{beta:.2f}"     if beta     else "N/A")

    console.print(Columns([table, fund], padding=(0, 2)))


def print_chart(symbol: str, hist, period_label: str):
    closes  = hist["Close"].tolist()
    indices = list(range(len(closes)))
    dates   = [str(d)[:10] for d in hist.index]
    step    = max(1, len(dates) // 6)
    x_ticks  = indices[::step]
    x_labels = [dates[i] for i in x_ticks]
    color = "green" if closes[-1] >= closes[0] else "red"

    plt.clear_figure()
    plt.plot_size(100, 20)
    plt.plot(indices, closes, color=color, marker="braille")
    plt.title(f"{symbol.upper()} – {period_label}")
    plt.xlabel("Date")
    plt.ylabel("Clôture")
    plt.xticks(x_ticks, x_labels)
    plt.theme("dark")
    plt.show()


def print_moving_averages(hist):
    closes = hist["Close"]
    ma7  = closes.rolling(7).mean().iloc[-1]  if len(closes) >= 7  else None
    ma20 = closes.rolling(20).mean().iloc[-1] if len(closes) >= 20 else None
    ma50 = closes.rolling(50).mean().iloc[-1] if len(closes) >= 50 else None
    last = closes.iloc[-1]

    rows = []
    for label, ma in [("MA 7", ma7), ("MA 20", ma20), ("MA 50", ma50)]:
        if ma is None:
            rows.append(f"{label}: [dim]N/A[/dim]")
        else:
            sign  = "↑" if last > ma else "↓"
            color = "green" if last > ma else "red"
            rows.append(f"{label}: [{color}]{ma:.2f} {sign}[/{color}]")

    console.print(Panel("   ".join(rows), title="Moyennes mobiles", border_style="yellow"))


def main():
    console.rule("[bold bright_blue]📈  Stock Terminal Tracker[/bold bright_blue]")

    raw = input("Ticker(s) (ex: AAPL ou AAPL,TSLA,MSFT) : ").strip().upper()
    symbols = [s.strip() for s in raw.split(",") if s.strip()]

    if not symbols:
        console.print("[red]Aucun symbole fourni.[/red]")
        sys.exit(1)

    period, period_label = get_period_choice()

    for symbol in symbols:
        console.rule(f"[bold cyan]{symbol}[/bold cyan]")
        hist, info = fetch_ticker_data(symbol, period)

        if hist is None:
            console.print(f"[bold red]❌  Symbole invalide ou données introuvables : {symbol}[/bold red]")
            continue

        print_main_table(symbol, hist, info)
        print_moving_averages(hist)
        print_chart(symbol, hist, period_label)

    console.rule("[dim]Fin[/dim]")


if __name__ == "__main__":
    main()
