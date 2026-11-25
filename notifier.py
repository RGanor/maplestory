"""
Notification module for MapleStory Scroll Deal Finder.
Supports macOS native desktop notifications, system audio chimes, and Discord webhooks.
Integrates with meso.watch and maplestory.watch trackers.
"""

import json
import os
import subprocess
import threading
import urllib.parse
import urllib.request
from typing import Dict, Any, Optional

SOUND_FILE = "/System/Library/Sounds/Ping.aiff"


def play_sound_async():
    """Plays system sound asynchronously to avoid blocking the main thread."""
    def _play():
        if os.path.exists(SOUND_FILE):
            try:
                subprocess.run(["afplay", SOUND_FILE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
        else:
            # Fallback to terminal bell
            print("\a", end="", flush=True)

    threading.Thread(target=_play, daemon=True).start()


def show_macos_notification(title: str, subtitle: str, message: str):
    """Sends a macOS desktop notification using osascript."""
    def _notify():
        try:
            # Escape double quotes for AppleScript
            t = title.replace('"', '\\"')
            s = subtitle.replace('"', '\\"')
            m = message.replace('"', '\\"')
            script = f'display notification "{m}" with title "{t}" subtitle "{s}"'
            subprocess.run(["osascript", "-e", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    threading.Thread(target=_notify, daemon=True).start()


def alert_anti_bot(url: str = "", config: Optional[Dict[str, Any]] = None):
    """
    Promotes a suspected Cloudflare anti-bot challenge to the user via a macOS desktop
    notification and system sound. Called when a scrape request hits an interactive
    challenge/block so the user can solve it in the browser and allow the scrape to continue.
    """
    cfg = config or {}

    try:
        if cfg.get("enable_macos_notifications", True):
            show_macos_notification(
                title="☁️ Cloudflare Human Verification",
                subtitle="Verification required to continue scrape",
                message=f"Please complete the Cloudflare challenge in the browser to resume: {url}",
            )
    except Exception:
        pass

    try:
        if cfg.get("enable_sound", True):
            play_sound_async()
    except Exception:
        pass


def send_discord_webhook(webhook_url: str, deal: Dict[str, Any]):
    """Sends a formatted deal embed to a Discord webhook."""
    if not webhook_url or not webhook_url.startswith("https://discord.com/api/webhooks/"):
        return

    def _post():
        try:
            source = deal.get("source", "meso.watch")
            is_retro = deal.get("is_retroactive", False)
            source_url = deal.get("source_url") or (
                f"https://meso.watch/?q={urllib.parse.quote(deal['name'])}"
                if "meso" in source
                else f"https://maplestory.watch/market?item={urllib.parse.quote(deal['name'])}"
            )

            # Purple for retroactive, Orange for meso.watch, Blue for maplestory.watch
            if is_retro:
                color = 0x9B59B6
            elif "meso" in source:
                color = 0xF58A1F
            else:
                color = 0x4A90E2

            timing_label = f"🕰️ RETROACTIVE SLEEPER (Listed {deal.get('first_seen_age_str', deal.get('seen_str'))})" if is_retro else f"⚡ FRESH SNIPE ({deal.get('seen_str', '<1m ago')})"

            embed = {
                "title": f"📜 [{source}] {deal['name']}",
                "url": source_url,
                "color": color,
                "fields": [
                    {
                        "name": "🏷️ Deal Timing",
                        "value": f"**{timing_label}**",
                        "inline": False
                    },
                    {
                        "name": "💰 Buy Price",
                        "value": f"**{deal['buy_price']:,}** mesos" + (f" *(x{deal['available_qty']} available)*" if deal.get('available_qty', 1) > 1 else ""),
                        "inline": True
                    },
                    {
                        "name": "🏷️ Rec. Fast Sell",
                        "value": f"**{deal['fast_sell_price']:,}** mesos",
                        "inline": True
                    },
                    {
                        "name": "✨ Net Profit (3% fee)",
                        "value": f"**+{deal['fast_net_profit']:,}** ({deal['fast_net_margin_pct']:+.1f}% ROI)",
                        "inline": True
                    },
                    {
                        "name": "📍 Location",
                        "value": f"**Ch {deal['channel']}** · {deal['map_name']}" + (f" · {deal['spot']}" if deal.get('spot') else ""),
                        "inline": True
                    },
                    {
                        "name": "👤 Seller",
                        "value": f"{deal['seller']}" + (f" *(\"{deal['shop_title']}\")*" if deal.get('shop_title') else ""),
                        "inline": True
                    },
                    {
                        "name": "⚡ Turnover",
                        "value": f"{deal['sales24h']} sales/day ({deal.get('flip_speed', 'ACTIVE')})",
                        "inline": True
                    }
                ],
                "footer": {
                    "text": f"MapleStory Scroll HFT Sniper · Sourced from {source}"
                }
            }
            payload = json.dumps({"embeds": [embed]}).encode("utf-8")
            req = urllib.request.Request(
                webhook_url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "MapleStory-Deal-Finder/1.0"
                }
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            # Non-critical, ignore
            pass

    threading.Thread(target=_post, daemon=True).start()


def notify_deal(deal: Dict[str, Any], config: Dict[str, Any]):
    """Dispatches all enabled notifications for a newly discovered deal."""
    name = deal["name"]
    source = deal.get("source", "meso.watch")
    is_retro = deal.get("is_retroactive", False)
    type_badge = "🕰️ Retro" if is_retro else "⚡ Fresh"
    profit_str = f"+{deal['fast_net_profit']:,}m ({deal['fast_net_margin_pct']:+.1f}%)"
    loc_str = f"Ch {deal['channel']} | {deal['map_name']}" + (f" | {deal['spot']}" if deal.get("spot") else "")
    sell_str = f"Rec Sell: {deal['fast_sell_price']:,}"
    age_str = deal.get("first_seen_age_str") or deal.get("seen_str", "")

    if config.get("enable_sound", True):
        play_sound_async()

    if config.get("enable_macos_notifications", True):
        show_macos_notification(
            title=f"📜 [{type_badge} · {source}] {name}",
            subtitle=f"{profit_str} [{sell_str}] · {age_str}",
            message=f"{loc_str} (Seller: {deal['seller']})"
        )

    webhook_url = config.get("discord_webhook_url")
    if webhook_url:
        send_discord_webhook(webhook_url, deal)
