# MapleStory Scroll HFT Deal Finder & Arbitrage Sniper

A specialized High-Frequency Trading (HFT) and quick-flip arbitrage bot for **MapleStory Classic** supporting real-time market data from **[meso.watch](https://meso.watch)** and **[maplestory.watch](https://maplestory.watch/market)**.

---

## 🎯 Overview & Strategy

Unlike slow equipment flipping (where items can sit in shops for days), **scrolls are high-velocity consumables** with hundreds of transactions every single day. 

This program is specifically tuned for **High Frequency Trading (HFT)** and **Market Value Shifts**:
1. **Dual Market Coverage (meso.watch + maplestory.watch)**: Scan either tracker independently or run combined scans to aggregate every active Free Market room across channels.
2. **Focuses strictly on scrolls** with confirmed high turnover (`sales24h >= 15-500+`).
3. **⚡ Fresh Snipes & 🕰️ Retroactive Sleeper Deals**:
   - **⚡ Fresh Snipes (<= 1h)**: Instant undercuts and mispriced scrolls freshly listed by players.
   - **🕰️ Retroactive Deals (> 1h, up to 24h)**: In MapleStory Classic, player merchant permits stay open for 24 hours. A scroll listed 5 hours ago above the past market floor often sits unsold. As the broader market surges or cheap stock is bought out, that older listing **suddenly becomes a high-margin arbitrage opportunity**!
4. **Low Arbitrage is Welcome**: Exploits spreads as low as 2.5–15% because high volume compounds profit rapidly.
5. **Accounts for the 3% Marketplace Fee**: Every net profit and ROI calculation explicitly factors in the game's 3% sales tax:
   $$\text{Fee} = \text{round}(\text{Sell Price} \times 0.03)$$
   $$\text{Net Revenue} = \text{Sell Price} - \text{Fee}$$
   $$\text{Net Profit} = \text{Net Revenue} - \text{Buy Price}$$
6. **Recommends Instant Selling Price**: Analyzes the active order book depth and recommends a sell price that **undercuts the 2nd lowest active competitor by 1 meso** (capped at typical market price) so your relisted scroll is the #1 lowest price on the server and sells almost immediately!
7. **Exact Shop Coordinates & Visible Seller**: Shows Channel, Free Market Room, Seller Name right on the chip, and direct tracker links.

---

## 🚀 Quick Start

### 1. Instant Market Scan
Scan active scroll listings and print a color-coded table of top deals:
```bash
# Scan all deals (Fresh Snipes + Retroactive Sleeper Deals) on meso.watch
./deal_finder.py scan --source meso.watch --deal-type all

# Only scan ultra-fresh snipes (listed <= 1 hour ago)
./deal_finder.py scan --deal-type fresh

# Only scan retroactive sleeper deals (older listings now below rising floor)
./deal_finder.py scan --deal-type retroactive

# Scan both meso.watch and maplestory.watch combined
./deal_finder.py scan --source both
```

#### Scan Options:
```bash
# Filter by deal timing: all (default), fresh, or retroactive
./deal_finder.py scan --deal-type retroactive

# Override max age for retroactive listings in hours (default: 24h)
./deal_finder.py scan --retro-hours 12

# Only show ultra-fresh listings (seen within the last 15 or 30 minutes)
./deal_finder.py scan --max-age 30

# Filter by keyword (e.g., Gloves, Overall, Earring, Attack)
./deal_finder.py scan --search "Overall"

# Set a minimum net profit (e.g., at least 2,000 mesos after 3% fee)
./deal_finder.py scan --min-profit 2000

# Set a minimum net ROI percentage (e.g., at least 5% net gain)
./deal_finder.py scan --min-margin 5.0

# Set a budget limit (e.g., only scrolls under 500,000 mesos)
./deal_finder.py scan --max-buy 500000

# Show more deals
./deal_finder.py scan --limit 50
```

---

### 2. Live Background Monitor (Sniper Mode)
Keep this running in a terminal tab while playing MapleStory. It continuously polls `meso.watch` or `maplestory.watch` (every 30 seconds) and alerts you the moment a freshly underpriced scroll is listed or an older listing becomes undervalued:

```bash
# Monitor all deals on meso.watch
./deal_finder.py monitor --source meso.watch --deal-type all

# Monitor both trackers simultaneously for fresh snipes only
./deal_finder.py monitor --source both --deal-type fresh
```

**Features in Monitor Mode:**
- 🔔 **Audio Chime**: Plays a system ping sound (`Ping.aiff`) when a new deal appears.
- 🖥️ **macOS Desktop Notifications**: Pops up a native notification labeled `[⚡ Fresh]` or `[🕰️ Retro]` with Item, Source, Profit, Channel, and Seller.
- 🛡️ **Duplicate & Stale Suppression**: Only alerts you once per active store listing.
- 💬 **Discord Webhook** (Optional): Post rich embeds directly to your Discord server with color coding (Purple for Retroactive, Orange for meso.watch, Blue for maplestory.watch).

---

### 3. Local Web Dashboard
Launch an interactive web dashboard in your browser:

```bash
./deal_finder.py web
```
Open **[http://localhost:5050](http://localhost:5050)** in your browser.

**Web Dashboard Features:**
- 🌐 **Provider Selector**: Switch between `Both (meso & maple)`, `meso.watch`, and `maplestory.watch`.
- ✨ **Deal Timing Selector**: Switch between `✨ All Deals (Fresh + Retro)`, `⚡ Fresh Snipes Only (≤ 1h)`, and `🕰️ Retroactive Sleeper Deals (> 1h)`.
- 🕒 **Max Age Selector**: Filter up to 24 hours (`1440 mins`) to capture all open merchant permits, or narrow to 15m/30m/1h.
- 👤 **Visible Seller & Location Chip**: Location chip displays `📍 Ch X · Map · 👤 Seller` without clicking; 1-click copies the exact in-game command.
- 🔄 **Real-Time Auto-Refresh**: Live 30-second countdown with instant manual refresh.
- 📊 **Visual Deal Cards & Badges**: Color-coded badges for `⚡ FRESH` and `🕰️ RETRO`, Buy Floor, Recommended Fast Sell, 3% Fee, Net Profit, and ROI.
- 📈 **Interactive ECharts Graph**: Click any item card to see daily historical price trends (median, range, volume) and active shop listings from both trackers.
- 🔗 **Direct Tracker Links**: 1-click button to jump directly to `meso.watch` or `maplestory.watch` for any item.
- 📋 **1-Click Location Copy**: Click any location badge to copy `/map Free Market <X> (Ch Y, Seller: Z)` directly to your clipboard.
- 🔊 **Audio Chime Toggle**: Chimes when new deals land on the market.

---

### 4. maplestory.watch needs your Discord login
Signed out, maplestory.watch hides each item's real lowest price, its listing count and every shop (map, channel, position in the room). Deals built from the signed-out data are guesses, so the finder reads maplestory.watch only through a Chrome window you are logged into.

```bash
# One-time: open a plain Chrome window and log in with Discord. Leave the window open.
python3 browser_login.py

# Scan / monitor / dashboard then use that window for maplestory.watch
./deal_finder.py scan --source maplestory.watch

# Where are the cheapest shops for one item?
./deal_finder.py where "AP Reset Scroll"
```

- If the window is closed or signed out, maplestory.watch deals are skipped (meso.watch still works) and a `[Login]` line says so.
- Requests on your account are throttled:

| Setting | Default | Meaning |
|---|---|---|
| `logged_in_min_interval_sec` | 2 | Gap between logged-in requests |
| `logged_in_catalog_cache_sec` | 60 | Reuse the catalog this long |
| `logged_in_max_lookups_per_scan` | 20 | Item lookups per scan pass (0 = no cap); the rest follow on later passes |
| `logged_in_scan_refresh_sec` | 600 | Re-read an item whose lowest price and listing count are unchanged only this often |
| `logged_in_cache_sec` | 120 | Reuse an item you opened yourself this long |
| `use_logged_in_browser` | true | `false` turns maplestory.watch reading off |

- The first scan reads the 20 most promising items (about 40 seconds); later passes only re-read items that changed.
- Any non-200 answer pauses logged-in requests for 5 minutes.
- ⚠️ maplestory.watch's terms forbid reading the site with scripts and say the Discord accounts used for it are banned. Raising the limits above raises that risk.
- `.browser_profile/` holds your live session cookies. Do not share or commit it; delete it to sign out.

---

### 5. Configuration (`config.json`)
You can view or update settings anytime:

```bash
# View current settings
./deal_finder.py config

# Set default data provider to meso.watch or both
./deal_finder.py config --set data_source=meso.watch
./deal_finder.py config --set data_source=both

# Enable or disable retroactive sleeper deals
./deal_finder.py config --set include_retroactive=true
./deal_finder.py config --set max_retroactive_age_hours=24

# Update default minimum net profit to 2,000 mesos
./deal_finder.py config --set min_net_profit=2000

# Update default minimum 24h sales to 20
./deal_finder.py config --set min_sales24h=20

# Add a Discord Webhook URL for remote alerts
./deal_finder.py config --set discord_webhook_url="https://discord.com/api/webhooks/..."
```

---

## 📊 Example Deal Output

```text
Found 24 profitable scroll deals (⚡ 2 Fresh, 🕰️ 22 Retroactive) (Showing top 10):

#   | Scroll Name                          | Source     | Type     | Buy Price   | Rec. Sell   | -3% Fee  | Net Profit  | ROI %    | Turnover  | Age      | Location       | Seller     
------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
1   | Pet Equip Speed Scroll: Greater      | meso.watch | ⚡ Fresh | 999         | 2,999       | -90      | +1,910      | +191.2%  | 403/d     | 40m ago  | Ch 39 FM 7     | Pennsylvani
2   | Crossbow Attack Scroll: Intermediat  | meso.watch | ⚡ Fresh | 59,000      | 74,999      | -2,250   | +13,749     | +23.3%   | 253/d     | 45m ago  | Ch 28 FM 7     | Mcletra    
3   | Pet Equip Speed Scroll: Intermediat  | meso.watch | 🕰️ Retro | 55,000      | 79,999      | -2,400   | +22,599     | +41.1%   | 534/d     | 3.2h ago | Ch ? FM 6      | Shimaenaga 
4   | Shield Accuracy Scroll: Lesser       | meso.watch | 🕰️ Retro | 9,999       | 13,887      | -417     | +3,471      | +34.7%   | 84/d      | 3.2h ago | Ch ? FM 6      | Shimaenaga 
5   | Crossbow Attack Scroll: Greater      | meso.watch | 🕰️ Retro | 18,888      | 24,998      | -750     | +5,360      | +28.4%   | 88/d      | 4.5h ago | Ch 31 Kerning  | L1feCrazy  
6   | Hat Accuracy Scroll: Lesser          | meso.watch | 🕰️ Retro | 6,666       | 8,999       | -270     | +2,063      | +30.9%   | 601/d     | 4.5h ago | Ch 23 FM 5     | ShortBlade 
7   | Gloves Accuracy Scroll: Greater      | meso.watch | 🕰️ Retro | 1,499       | 2,999       | -90      | +1,410      | +94.1%   | 338/d     | 4.7h ago | Ch 3 Sunset Sk | MyNamesMoch
8   | Cape Magic Def. Scroll: Intermediat  | meso.watch | 🕰️ Retro | 1,000       | 3,998       | -120     | +2,878      | +287.8%  | 130/d     | 4.9h ago | Ch 19 FM 13    | JohnDawg   
9   | Earring INT Scroll: Intermediate     | meso.watch | 🕰️ Retro | 75,000      | 79,999      | -2,400   | +2,599      | +3.5%    | 523/d     | 4.9h ago | Ch ? FM 17     | JeffryAngie
10  | Shoes Speed Scroll: Greater          | meso.watch | 🕰️ Retro | 2,000       | 3,998       | -120     | +1,878      | +93.9%   | 969/d     | 5.2h ago | Ch 11 FM 13    | ThisSpell  
------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
```

---

## 💡 High Frequency Trading (HFT) Tips

1. **Prioritize 100+ Sales/Day**:
   Scrolls like `Earring INT/LUK/DEX`, `Overall Armor DEX/LUK/STR`, `SP Reset Scroll`, `Pet Equip Speed`, and `Gloves Attack` trade continuously. Even a small 3–5k meso net profit adds up fast when you flip 20 to 50 scrolls an hour.
2. **Buy Multi-Quantity Listings**:
   When a seller lists 2 or 5 scrolls under market price (indicated by `(x2)` or `(x5)` in the table), buying the entire bundle multiplies your net profit without requiring multiple shop visits.
3. **Check Retroactive Sleeper Deals Regularly**:
   Store permits remain active for 24 hours. Items listed hours ago above past market value often sit unsold until the market price surges or floor competition clears out, turning them into high-margin arbitrage opportunities.
4. **Relist Immediately at the Recommended Price**:
   The recommended sell price is engineered to undercut the competition by 1 meso. List it in your own Free Market merchant or stall at that exact price to trigger automated buyer purchases.
