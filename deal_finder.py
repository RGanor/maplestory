#!/usr/bin/env python3
"""
MapleStory Classic Scroll Deal Finder & Arbitrage Sniper.
Specialized for High Frequency Trading (HFT) on https://meso.watch and https://maplestory.watch.
Accounts for 3% marketplace selling fee and recommends optimal quick-flip sell prices.
"""

import argparse
import os
import sys
import time
from typing import Dict, Any, List

from scroll_engine import ScrollEngine, describe_pos, load_config, save_config
from notifier import notify_deal, play_sound_async
from web_server import run_web_dashboard

# Terminal ANSI Color Codes
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GOLD = "\033[38;5;220m"
ORANGE = "\033[38;5;208m"
GREEN = "\033[38;5;48m"
RED = "\033[38;5;196m"
CYAN = "\033[38;5;51m"
MAGENTA = "\033[38;5;177m"
BLUE = "\033[38;5;75m"
YELLOW = "\033[38;5;227m"
WHITE = "\033[38;5;231m"
GRAY = "\033[38;5;244m"


def print_banner(source: str = "meso.watch"):
    banner = f"""{GOLD}{BOLD}
╔═════════════════════════════════════════════════════════════════════════════════╗
║               📜 MAPLESTORY SCROLL DEAL FINDER & HFT SNIPER 📜                  ║
║                High Frequency Trading & Fast Arbitrage Scanner                  ║
║              Data: meso.watch & maplestory.watch · 3% Fee Deducted              ║
╚═════════════════════════════════════════════════════════════════════════════════╝{RESET}"""
    print(banner)


def format_table(deals: List[Dict[str, Any]], limit: int = 25):
    """Formats and prints scroll deals into a rich, color-coded terminal table."""
    if not deals:
        print(f"\n{YELLOW}No profitable scroll deals found matching the current criteria.{RESET}\n")
        return

    fresh_count = sum(1 for d in deals if not d.get("is_retroactive"))
    retro_count = sum(1 for d in deals if d.get("is_retroactive"))

    print(f"\n{BOLD}{WHITE}Found {len(deals)} profitable scroll deals ({GREEN}⚡ {fresh_count} Fresh{RESET}{WHITE}, {MAGENTA}🕰️ {retro_count} Retroactive{RESET}{WHITE}) (Showing top {min(len(deals), limit)}):{RESET}\n")

    # Table Header with Source and Type Columns
    header = (
        f"{BOLD}{'#':<3} | {'Scroll Name':<36} | {'Source':<10} | {'Type':<8} | {'Buy Price':<11} | "
        f"{'Rec. Sell':<11} | {'-3% Fee':<8} | {'Net Profit':<11} | "
        f"{'ROI %':<8} | {'Turnover':<9} | {'Age':<8} | {'Location':<14} | {'Spot in room':<22}{RESET}"
    )
    separator = f"{GRAY}{'-' * len(header)}{RESET}"

    print(header)
    print(separator)

    for i, d in enumerate(deals[:limit], 1):
        # Format columns
        name = d["name"][:35]
        qty_str = f" (x{d['available_qty']})" if d.get("available_qty", 1) > 1 else ""
        buy_str = f"{d['buy_price']:,}{qty_str}"
        sell_str = f"{d['fast_sell_price']:,}"
        fee_str = f"-{d['fast_fee']:,}"
        profit_str = f"+{d['fast_net_profit']:,}"
        roi_str = f"{d['fast_net_margin_pct']:+.1f}%"
        sales_str = f"{d['sales24h']}/d"
        
        # Location formatting
        map_raw = d.get('map_name') or 'Free Market'
        map_short = map_raw.replace('Free Market <', 'FM ').replace('>', '')
        loc_str = f"Ch {d['channel']} {map_short}"[:14]
        # Where the shop stands in the room; the seller name only when that is unknown
        spot_str = (d.get("spot") or f"seller {d.get('seller', 'Unknown')}")[:22]

        # Source badge formatting
        src = d.get("source", "meso.watch")
        if "meso" in src:
            src_str = f"{ORANGE}meso.watch{RESET}"
        else:
            src_str = f"{BLUE}maple.watch{RESET}"

        # Deal Type formatting
        is_retro = d.get("is_retroactive", False)
        type_str = f"{MAGENTA}🕰️ Retro{RESET}" if is_retro else f"{GREEN}⚡ Fresh{RESET}"

        # Freshness color & string
        age_str = d.get("first_seen_age_str") or d.get("seen_str", "<1m ago")
        if is_retro:
            seen_color = MAGENTA
        else:
            age_m = d.get("age_minutes", 0)
            seen_color = GREEN if age_m <= 15 else (YELLOW if age_m <= 35 else CYAN)

        # Velocity color
        vel_color = MAGENTA if d["sales24h"] >= 300 else (CYAN if d["sales24h"] >= 100 else WHITE)

        row = (
            f"{GRAY}{i:<3}{RESET} | "
            f"{BOLD}{WHITE}{name:<36}{RESET} | "
            f"{src_str:<19} | "
            f"{type_str:<17} | "
            f"{YELLOW}{buy_str:<11}{RESET} | "
            f"{BLUE}{BOLD}{sell_str:<11}{RESET} | "
            f"{DIM}{fee_str:<8}{RESET} | "
            f"{GREEN}{BOLD}{profit_str:<11}{RESET} | "
            f"{GREEN}{roi_str:<8}{RESET} | "
            f"{vel_color}{sales_str:<9}{RESET} | "
            f"{seen_color}{age_str:<8}{RESET} | "
            f"{GOLD}{loc_str:<14}{RESET} | "
            f"{WHITE}{spot_str:<22}{RESET}"
        )
        print(row)

    print(separator)
    print(f"\n{BOLD}💡 Tip:{RESET} Recommended Sell Price undercuts the 2nd lowest active listing by 1 meso to sell instantly.")
    print(f"       All net profit figures already deduct the {GOLD}3% Free Market fee{RESET}.")
    print(f"       {GREEN}⚡ Fresh{RESET} = Listed <= 1h ago. {MAGENTA}🕰️ Retro{RESET} = Listed > 1h ago, now below market floor due to price shifts.")
    print(f"       View live market tracker at: {ORANGE}https://meso.watch{RESET} & {BLUE}https://maplestory.watch{RESET}\n")


def cmd_scan(args, config):
    """Executes a single market scan."""
    source = args.source or config.get("data_source", "meso.watch")
    deal_type = getattr(args, "deal_type", "all") or "all"
    print_banner(source=source)
    engine = ScrollEngine(config, data_source=source)

    source_desc = "meso.watch & maplestory.watch (Combined)" if source in ["both", "all", "combined"] else source
    timing_desc = f" [{deal_type.upper()}]" if deal_type != "all" else " [All Timing: Fresh + Retro]"
    print(f"{DIM}Connecting to {source_desc}{timing_desc} and scanning active scroll order books...{RESET}")
    start = time.time()
    try:
        deals = engine.scan_scroll_deals(search_query=args.search or "", source=source, deal_type=deal_type)
    except Exception as e:
        print(f"{RED}Scan failed: {e}{RESET}")
        ant_url = getattr(engine, "_antobot_last_challenge_url", None)
        ant_status = getattr(engine, "_antobot_last_challenge_status", 0)
        if ant_url:
            print(f"{YELLOW}⛔ Cloudflare anti-bot challenge suspected on {ant_url} (HTTP {ant_status}).{RESET}")
            print(f"{YELLOW}🧑‍💻 Please solve it in your browser and retry the scrape — the scrape can continue after the challenge clears.{RESET}")
        return
    elapsed = time.time() - start

    print(f"{DIM}Scan completed in {elapsed:.2f} seconds.{RESET}")
    format_table(deals, limit=args.limit)


def cmd_monitor(args, config):
    """Runs a continuous high-frequency monitoring loop."""
    source = args.source or config.get("data_source", "meso.watch")
    deal_type = getattr(args, "deal_type", "all") or "all"
    print_banner(source=source)
    engine = ScrollEngine(config, data_source=source)
    interval = args.interval or config.get("refresh_interval_sec", 30)

    source_desc = "meso.watch & maplestory.watch" if source in ["both", "all", "combined"] else source
    print(f"{BOLD}{GREEN}Starting High Frequency Scroll Monitor...{RESET}")
    print(f"Data Source: {BOLD}{source_desc}{RESET} · Timing: {deal_type.upper()} · Polling every {interval}s · Min Profit: {config['min_net_profit']:,}m · Fee: 3%")
    print(f"Notifications: Sound={'ON' if config['enable_sound'] else 'OFF'} | Desktop={'ON' if config['enable_macos_notifications'] else 'OFF'}")
    if config.get("enable_sound", True):
        play_sound_async()
    print(f"{DIM}Press Ctrl+C to exit.{RESET}\n")

    alerted_deal_ids = set()
    first_run = True

    try:
        while True:
            t_str = time.strftime("%H:%M:%S")
            try:
                deals = engine.scan_scroll_deals(search_query=args.search or "", source=source, deal_type=deal_type)
            except Exception as e:
                print(f"{GRAY}[{t_str}]{RESET} {RED}Error fetching market: {e}{RESET}")
                ant_url = getattr(engine, "_antobot_last_challenge_url", None)
                ant_status = getattr(engine, "_antobot_last_challenge_status", 0)
                if ant_url:
                    print(f"{GRAY}[{t_str}]{RESET} {YELLOW}⛔ Cloudflare anti-bot challenge suspected on {ant_url} (HTTP {ant_status}).{RESET}")
                    print(f"{GRAY}[{t_str}]{RESET} {YELLOW}🧑‍💻 Please solve it in your browser — the monitor is auto-retrying and will continue the scrape once cleared.{RESET}")
                time.sleep(interval)
                continue

            current_ids = {d["id"] for d in deals}

            # Detect newly listed deals
            new_deals = [d for d in deals if d["id"] not in alerted_deal_ids]

            if first_run:
                print(f"{GRAY}[{t_str}]{RESET} Initial scan found {BOLD}{len(deals)}{RESET} profitable scroll deals on {source_desc}.")
                if deals:
                    format_table(deals, limit=10)
                alerted_deal_ids = current_ids
                first_run = False
            else:
                if new_deals:
                    print(f"\n{GOLD}{BOLD}🚨 [{t_str}] NEW SCROLL DEAL DETECTED! ({len(new_deals)} new){RESET}")
                    for d in new_deals:
                        is_retro = d.get("is_retroactive", False)
                        type_badge = f"{MAGENTA}[🕰️ Retroactive Value Shift]{RESET}" if is_retro else f"{GREEN}[⚡ Fresh Snipe]{RESET}"
                        src_badge = f"{ORANGE}[meso.watch]{RESET}" if "meso" in d.get("source", "") else f"{BLUE}[maple.watch]{RESET}"
                        print(f"  📜 {BOLD}{d['name']}{RESET} {src_badge} {type_badge}")
                        if is_retro:
                            print(f"     Status:       {MAGENTA}🕰️ Retroactive Sleeper Deal ({d.get('retro_reason', '')}){RESET}")
                        else:
                            print(f"     Status:       {GREEN}⚡ Fresh Listing ({d.get('seen_str')}){RESET}")
                        print(f"     Buy at:       {YELLOW}{d['buy_price']:,} mesos{RESET} (Qty: {d['available_qty']})")
                        print(f"     Rec. Sell at: {BLUE}{BOLD}{d['fast_sell_price']:,} mesos{RESET} (3% Fee: -{d['fast_fee']:,})")
                        print(f"     Net Profit:   {GREEN}{BOLD}+{d['fast_net_profit']:,} mesos ({d['fast_net_margin_pct']:+.1f}% ROI){RESET}")
                        print(f"     Turnover:     {d['sales24h']} sales/24h [{d['flip_speed']}]")
                        where_str = d.get("spot") or f"Seller: {d['seller']}"
                        print(f"     Location:     {GOLD}Ch {d['channel']} | {d['map_name']} | {where_str}{RESET}")
                        if d.get('shop_title'):
                            print(f"     Shop Title:   \"{d.get('shop_title', '')}\"")
                        print(f"     Tracker Link: {d.get('source_url', '')}\n")
                        # Dispatch audio and desktop notifications
                        notify_deal(d, config)

                    # Update alerted set
                    alerted_deal_ids.update(current_ids)
                else:
                    print(f"{GRAY}[{t_str}] Polled ({source}): {len(deals)} active deals. No new listings. Next scan in {interval}s...{RESET}", end="\r", flush=True)

            # Cleanup expired listings from alerted set
            alerted_deal_ids = alerted_deal_ids.intersection(current_ids)

            time.sleep(interval)

    except KeyboardInterrupt:
        print(f"\n\n{YELLOW}Stopping scroll monitor. Happy trading!{RESET}")


def cmd_where(args, config):
    """Shows where an item's cheapest shops are, via the logged-in maplestory.watch session."""
    engine = ScrollEngine(config, data_source="maplestory.watch")
    detail = engine.fetch_maplestory_item(args.item, logged_in=True)
    listings = [
        l for l in (detail or {}).get("listings", [])
        if not l.get("soldOut") and not l.get("closed") and l.get("unit")
    ]
    if not listings:
        print(f"{YELLOW}No active listings with a location for \"{args.item}\".{RESET}")
        print(f"{DIM}Locations need the logged-in Chrome window (python3 browser_login.py) and the exact item name.{RESET}")
        return

    # One row per shop at a given price
    shops = {}
    for l in listings:
        key = (l.get("seller"), l.get("map"), l.get("channel"), l["unit"])
        if key in shops:
            shops[key]["quantity"] += l.get("quantity", 1) or 1
        else:
            shops[key] = dict(l, quantity=l.get("quantity", 1) or 1)
    rows = sorted(shops.values(), key=lambda l: l["unit"])[: args.limit]

    now = time.time()
    print(f"\n{GOLD}{BOLD}{args.item}{RESET} {DIM}· {len(shops)} shops on maplestory.watch, cheapest first{RESET}\n")
    print(f"{BOLD}{'Price':>12}  {'Qty':>4}  {'Ch':>3}  {'Map':<18} {'Spot in room':<22} {'Seen':>8}  Seller / shop title{RESET}")
    for l in rows:
        pos_str = describe_pos(l.get("pos")) or "-"
        age_min = int((now - l["seen"]) / 60) if l.get("seen") else None
        age_str = "-" if age_min is None else (f"{age_min}m ago" if age_min < 60 else f"{age_min / 60:.1f}h ago")
        title = f" {DIM}\"{l['title']}\"{RESET}" if l.get("title") else ""
        print(
            f"{GREEN}{l['unit']:>12,}{RESET}  {l['quantity']:>4}  {GOLD}{str(l.get('channel', '?')):>3}{RESET}  "
            f"{str(l.get('map') or 'Free Market'):<18} {pos_str:<22} {age_str:>8}  {BLUE}{l.get('seller', 'Unknown')}{RESET}{title}"
        )
    print()


def cmd_web(args, config):
    """Launches the local web dashboard."""
    source = args.source or config.get("data_source", "meso.watch")
    print_banner(source=source)
    engine = ScrollEngine(config, data_source=source)
    port = args.port or 5050
    run_web_dashboard(port=port, engine=engine)


def cmd_config(args, config):
    """Displays or updates configuration."""
    print_banner()
    if args.set:
        key, val = args.set.split("=", 1)
        key = key.strip()
        val = val.strip()
        if key in ["min_net_profit", "min_sales24h", "max_buy_price", "refresh_interval_sec", "max_listing_age_minutes", "max_retroactive_age_hours", "fresh_threshold_minutes"]:
            config[key] = int(val)
        elif key in ["fee_rate", "min_net_margin_pct"]:
            config[key] = float(val)
        elif key in ["enable_sound", "enable_macos_notifications", "include_retroactive"]:
            config[key] = val.lower() in ["true", "1", "yes"]
        elif key == "data_source":
            if val.lower() in ["meso.watch", "meso"]:
                config[key] = "meso.watch"
            elif val.lower() in ["maplestory.watch", "maple"]:
                config[key] = "maplestory.watch"
            elif val.lower() in ["both", "all", "combined"]:
                config[key] = "both"
            else:
                config[key] = val
        else:
            config[key] = val

        save_config(config)
        print(f"{GREEN}✓ Updated '{key}' = {config[key]}{RESET}\n")

    print(f"{BOLD}Current Configuration (config.json):{RESET}")
    for k, v in config.items():
        print(f"  {CYAN}{k:<28}{RESET} = {WHITE}{v}{RESET}")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="MapleStory Classic Scroll Deal Finder & HFT Sniper (meso.watch & maplestory.watch)"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Scan subcommand
    scan_p = subparsers.add_parser("scan", help="Run a one-time scan of the Free Market for scroll deals")
    scan_p.add_argument("--source", type=str, choices=["meso.watch", "meso", "maplestory.watch", "maple", "both", "all"], help="Data source: meso.watch, maplestory.watch, or both")
    scan_p.add_argument("--deal-type", type=str, choices=["all", "fresh", "retroactive", "retro"], default="all", help="Deal timing: all (default), fresh (<=1h), or retroactive (>1h sleeper deals)")
    scan_p.add_argument("--retro-hours", type=int, help="Override max retroactive listing age in hours (default: 24)")
    scan_p.add_argument("--search", type=str, default="", help="Filter by scroll name keyword")
    scan_p.add_argument("--limit", type=int, default=25, help="Number of deals to show (default: 25)")
    scan_p.add_argument("--max-age", type=int, help="Max listing age in minutes (default: 60)")
    scan_p.add_argument("--min-profit", type=int, help="Override min net profit in mesos")
    scan_p.add_argument("--min-margin", type=float, help="Override min net ROI percentage")
    scan_p.add_argument("--min-sales", type=int, help="Override min 24h sales turnover")
    scan_p.add_argument("--max-buy", type=int, help="Override max buy price budget")

    # Monitor subcommand
    mon_p = subparsers.add_parser("monitor", help="Run live high-frequency monitor with desktop/sound alerts")
    mon_p.add_argument("--source", type=str, choices=["meso.watch", "meso", "maplestory.watch", "maple", "both", "all"], help="Data source: meso.watch, maplestory.watch, or both")
    mon_p.add_argument("--deal-type", type=str, choices=["all", "fresh", "retroactive", "retro"], default="all", help="Deal timing: all (default), fresh (<=1h), or retroactive (>1h sleeper deals)")
    mon_p.add_argument("--retro-hours", type=int, help="Override max retroactive listing age in hours (default: 24)")
    mon_p.add_argument("--interval", type=int, default=30, help="Polling interval in seconds (default: 30)")
    mon_p.add_argument("--max-age", type=int, help="Max listing age in minutes (default: 60)")
    mon_p.add_argument("--search", type=str, default="", help="Filter by scroll name keyword")
    mon_p.add_argument("--no-sound", action="store_true", help="Disable audio chime")
    mon_p.add_argument("--no-desktop", action="store_true", help="Disable macOS desktop notifications")

    # Web subcommand
    web_p = subparsers.add_parser("web", help="Launch interactive local web dashboard")
    web_p.add_argument("--source", type=str, choices=["meso.watch", "meso", "maplestory.watch", "maple", "both", "all"], help="Default data source")
    web_p.add_argument("--port", type=int, default=5050, help="Web server port (default: 5050)")

    # Where subcommand
    where_p = subparsers.add_parser("where", help="Show where an item's cheapest shops are (needs the logged-in Chrome window)")
    where_p.add_argument("item", type=str, help="Exact item name, e.g. \"AP Reset Scroll\"")
    where_p.add_argument("--limit", type=int, default=15, help="Number of shops to show (default: 15)")

    # Config subcommand
    cfg_p = subparsers.add_parser("config", help="View or modify trading configuration")
    cfg_p.add_argument("--set", type=str, help="Set config value e.g. --set data_source=meso.watch")

    args = parser.parse_args()

    # Load config and apply CLI overrides
    config = load_config()
    if hasattr(args, "max_age") and args.max_age is not None:
        config["max_listing_age_minutes"] = args.max_age
    if hasattr(args, "retro_hours") and args.retro_hours is not None:
        config["max_retroactive_age_hours"] = args.retro_hours
    if hasattr(args, "deal_type") and args.deal_type:
        if args.deal_type == "fresh":
            config["include_retroactive"] = False
    if hasattr(args, "min_profit") and args.min_profit is not None:
        config["min_net_profit"] = args.min_profit
    if hasattr(args, "min_margin") and args.min_margin is not None:
        config["min_net_margin_pct"] = args.min_margin
    if hasattr(args, "min_sales") and args.min_sales is not None:
        config["min_sales24h"] = args.min_sales
    if hasattr(args, "max_buy") and args.max_buy is not None:
        config["max_buy_price"] = args.max_buy
    if hasattr(args, "no_sound") and args.no_sound:
        config["enable_sound"] = False
    if hasattr(args, "no_desktop") and args.no_desktop:
        config["enable_macos_notifications"] = False
    if hasattr(args, "source") and args.source:
        config["data_source"] = args.source

    if args.command == "scan" or args.command is None:
        # Default to scan if no subcommand given
        if args.command is None:
            args.search = ""
            args.limit = 25
            args.source = config.get("data_source", "meso.watch")
            args.deal_type = "all"
        cmd_scan(args, config)
    elif args.command == "monitor":
        cmd_monitor(args, config)
    elif args.command == "web":
        cmd_web(args, config)
    elif args.command == "where":
        cmd_where(args, config)
    elif args.command == "config":
        cmd_config(args, config)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
