"""
MapleStory Classic Scroll Deal Finder & Arbitrage Sniper.
High Frequency Trading Web Dashboard designed to match maplestory.watch with live ECharts graphs.
"""

import json
import os
import subprocess
import threading
import time
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any, List, Optional

from scroll_engine import ScrollEngine, load_config, save_config

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MapleStory Classic Market Prices · Scroll HFT Finder</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600;700&family=Nunito:wght@400;600;700;800;900&display=swap" rel="stylesheet">
<!-- Official ECharts library (matching maplestory.watch) -->
<script src="https://cdn.jsdelivr.net/npm/echarts@6.1.0/dist/echarts.min.js"></script>
<style>
  :root {
    --bg-page: #0c1230;
    --dialog-bg: #161d33;
    --card-bg: rgba(22, 29, 51, 0.85);
    --card-hover: rgba(30, 40, 70, 0.95);
    --border-color: #2b395d;
    --border-subtle: #202b47;
    --gold: #f6c042;
    --gold-hover: #ffcf54;
    --gold-glow: rgba(246, 192, 66, 0.25);
    --green: #2ecc71;
    --green-bg: rgba(46, 204, 113, 0.15);
    --blue: #4a90e2;
    --blue-bg: rgba(74, 144, 226, 0.15);
    --orange: #ca8416;
    --text-primary: #f0f4fc;
    --text-muted: #8fa3c7;
    --text-subtle: #6c7ea3;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: linear-gradient(#0c1230 0%, #1d1f4a 40%, #3a2a5e 80%, #4a3466 100%) fixed;
    color: var(--text-primary);
    font-family: 'Nunito', -apple-system, BlinkMacSystemFont, sans-serif;
    min-height: 100vh;
    padding: 24px 16px 80px;
    position: relative;
    overflow-x: hidden;
  }

  /* Authentic maplestory.watch Sky & Moon */
  .sky {
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
  }
  .stars {
    position: absolute;
    inset: 0;
    background-image:
      radial-gradient(1px 1px at 25px 35px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(1.5px 1.5px at 120px 85px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(1px 1px at 220px 180px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(1.5px 1.5px at 380px 70px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(1px 1px at 520px 210px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(1.5px 1.5px at 700px 90px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(1px 1px at 850px 160px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(2px 2px at 980px 40px, #ffffff, rgba(0,0,0,0)),
      radial-gradient(1px 1px at 1150px 130px, #ffffff, rgba(0,0,0,0));
    background-repeat: repeat;
    background-size: 1200px 400px;
    opacity: 0.75;
  }
  .moon {
    position: absolute;
    top: 36px;
    right: 48px;
    width: 72px;
    height: 72px;
    border-radius: 50%;
    background: radial-gradient(circle at 35% 35%, #fff1ba 0%, #ba9d60 65%, #69562d 100%);
    box-shadow: 0 0 50px rgba(255, 230, 140, 0.3);
    opacity: 0.7;
  }

  .container {
    max-width: 1040px;
    margin: 0 auto;
    position: relative;
    z-index: 1;
  }

  /* Header */
  header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
    margin-bottom: 24px;
    padding-bottom: 16px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 14px;
  }
  .brand-mushroom {
    width: 44px;
    height: 44px;
    background: url('https://maplestory.watch/favicon.png') no-repeat center;
    background-size: contain;
    filter: drop-shadow(0 4px 8px rgba(0,0,0,0.4));
  }
  .brand-title {
    font-family: 'Fredoka', cursive;
    font-size: 28px;
    font-weight: 700;
    letter-spacing: 0.5px;
    color: #ffffff;
  }
  .brand-title span.gold { color: var(--gold); }
  .brand-sub {
    font-size: 13px;
    font-weight: 800;
    color: var(--text-muted);
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .hft-pill {
    background: rgba(246, 192, 66, 0.2);
    border: 1px solid var(--gold);
    color: var(--gold);
    padding: 1px 8px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 800;
  }

  .header-controls {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .btn {
    background: var(--dialog-bg);
    color: var(--text-primary);
    border: 1px solid var(--border-color);
    padding: 8px 14px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.2s ease;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .btn:hover {
    background: #1e2846;
    border-color: var(--gold);
  }
  .btn-gold {
    background: var(--gold);
    color: #1a1708;
    border: none;
    box-shadow: 0 4px 14px var(--gold-glow);
  }
  .btn-gold:hover {
    background: var(--gold-hover);
    transform: translateY(-1px);
  }

  /* Summary Metrics */
  .metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px;
    margin-bottom: 22px;
  }
  .metric-card {
    background: var(--card-bg);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 14px 18px;
    backdrop-filter: blur(10px);
  }
  .metric-title {
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    color: var(--text-muted);
    letter-spacing: 0.5px;
    margin-bottom: 4px;
  }
  .metric-val {
    font-size: 22px;
    font-weight: 800;
    color: #ffffff;
  }
  .metric-val.gold { color: var(--gold); }
  .metric-val.green { color: var(--green); }

  /* Filters */
  .filter-bar {
    background: var(--card-bg);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px 20px;
    margin-bottom: 24px;
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: flex-end;
    backdrop-filter: blur(10px);
  }
  .filter-col {
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-width: 140px;
    flex: 1;
  }
  .filter-col label {
    font-size: 12px;
    font-weight: 800;
    color: var(--text-muted);
  }
  .filter-col input, .filter-col select {
    background: #0f1526;
    border: 1px solid var(--border-color);
    color: var(--text-primary);
    padding: 8px 12px;
    border-radius: 8px;
    font-size: 13px;
    outline: none;
    font-family: inherit;
    font-weight: 700;
  }
  .filter-col input:focus, .filter-col select:focus {
    border-color: var(--gold);
  }

  /* Deals List */
  .deals-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .deal-row {
    background: var(--card-bg);
    border: 1px solid var(--border-color);
    border-radius: 14px;
    padding: 16px 20px;
    display: grid;
    grid-template-columns: 2.5fr 1.4fr 1.6fr 1.4fr 1.6fr auto;
    align-items: center;
    gap: 16px;
    transition: all 0.2s ease;
    cursor: pointer;
    backdrop-filter: blur(8px);
  }
  .deal-row:hover {
    background: var(--card-hover);
    border-color: #435785;
    transform: translateY(-1px);
    box-shadow: 0 8px 24px rgba(0,0,0,0.35);
  }
  @media (max-width: 960px) {
    .deal-row {
      grid-template-columns: 1fr;
      gap: 12px;
    }
  }

  .deal-item {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .item-icon {
    width: 36px;
    height: 36px;
    background: #0f1526;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .item-icon img {
    max-width: 28px;
    max-height: 28px;
    image-rendering: pixelated;
  }
  .item-names {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .item-name-text {
    font-size: 16px;
    font-weight: 800;
    color: #ffffff;
  }
  .item-badges {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }

  .badge {
    padding: 2px 7px;
    border-radius: 5px;
    font-size: 11px;
    font-weight: 800;
  }
  .badge-fresh { background: rgba(46, 204, 113, 0.2); color: #2ecc71; border: 1px solid #27ae60; font-weight: 800; }
  .badge-recent { background: rgba(241, 196, 15, 0.2); color: #f1c40f; border: 1px solid #d4ac0d; }
  .badge-normal { background: rgba(74, 144, 226, 0.2); color: #60a5fa; border: 1px solid #2980b9; }
  .badge-retro { background: rgba(168, 85, 247, 0.22); color: #c084fc; border: 1px solid rgba(168, 85, 247, 0.45); font-weight: 800; }
  .badge-meso { background: rgba(245, 138, 31, 0.25); color: #ff9800; border: 1px solid #f58a1f; font-weight: 800; }
  .badge-maple { background: rgba(74, 144, 226, 0.25); color: #60a5fa; border: 1px solid #3b82f6; font-weight: 800; }

  .retro-note {
    font-size: 11px;
    font-weight: 700;
    color: #c084fc;
    display: inline-flex;
    align-items: center;
    gap: 4px;
    margin-top: 4px;
  }

  .room-spot {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 800;
    white-space: nowrap;
  }
  .mini-room {
    position: relative;
    display: inline-block;
    width: 46px;
    height: 26px;
    flex: none;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 3px;
  }
  .mini-room i {
    position: absolute;
    width: 6px;
    height: 6px;
    margin: -3px 0 0 -3px;
    border-radius: 50%;
    background: #f87171;
    box-shadow: 0 0 0 2px rgba(248, 113, 113, 0.35);
  }
  .seller-tag {
    background: rgba(255, 255, 255, 0.12);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.22);
    padding: 2px 7px;
    border-radius: 4px;
    font-size: 11px;
    font-weight: 800;
    white-space: nowrap;
  }

  .btn-source {
    padding: 6px 10px;
    font-size: 11px;
    font-weight: 800;
    border-radius: 7px;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
    transition: all 0.15s ease;
  }
  .btn-source-meso {
    color: #ffb74d;
    background: rgba(245, 138, 31, 0.15);
    border: 1px solid rgba(245, 138, 31, 0.4);
  }
  .btn-source-meso:hover {
    background: rgba(245, 138, 31, 0.3);
    border-color: #ff9800;
    color: #ffffff;
  }
  .btn-source-maple {
    color: #93c5fd;
    background: rgba(74, 144, 226, 0.15);
    border: 1px solid rgba(74, 144, 226, 0.4);
  }
  .btn-source-maple:hover {
    background: rgba(74, 144, 226, 0.3);
    border-color: #60a5fa;
    color: #ffffff;
  }

  .stat-block {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .stat-block .lbl {
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    color: var(--text-muted);
  }
  .stat-block .val {
    font-size: 15px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
  }
  .stat-block .sub {
    font-size: 12px;
    color: var(--text-subtle);
  }

  .profit-box {
    background: var(--green-bg);
    border: 1px solid rgba(46, 204, 113, 0.3);
    border-radius: 10px;
    padding: 8px 12px;
    text-align: center;
  }
  .profit-box .pval {
    color: var(--green);
    font-size: 16px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
  }
  .profit-box .proi {
    color: #82e0aa;
    font-size: 12px;
    font-weight: 800;
  }

  .loc-chip {
    background: #0f1526;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 800;
    color: var(--gold);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    cursor: copy;
    transition: all 0.15s ease;
  }
  .loc-chip:hover {
    background: #18223d;
    border-color: var(--gold);
  }

  .btn-chart {
    background: rgba(74, 144, 226, 0.15);
    border: 1px solid var(--blue);
    color: #93c5fd;
    padding: 7px 12px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 800;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  .btn-chart:hover {
    background: rgba(74, 144, 226, 0.3);
    color: #ffffff;
  }

  /* ============================================================ */
  /* MODAL WINDOW (IDENTICAL TO MAPLESTORY.WATCH SCREENSHOT)       */
  /* ============================================================ */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(5, 7, 13, 0.85);
    backdrop-filter: blur(8px);
    z-index: 1000;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.2s ease;
  }
  .modal-backdrop.open {
    opacity: 1;
    pointer-events: auto;
  }
  .modal-window {
    background: #161e38;
    border: 1px solid #28375c;
    border-radius: 16px;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.85);
    width: 100%;
    max-width: 890px;
    max-height: 90vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    position: relative;
    animation: modalIn 0.22s cubic-bezier(0.16, 1, 0.3, 1);
  }
  @keyframes modalIn {
    from { transform: scale(0.96) translateY(10px); opacity: 0; }
    to { transform: scale(1) translateY(0); opacity: 1; }
  }

  /* Modal Title Bar (Fixed/Sticky at top, never scrolls away) */
  .modal-header {
    background: #141b33;
    border-bottom: 1px solid #263558;
    padding: 16px 24px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-shrink: 0;
  }
  .modal-title-left {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .modal-title-left img {
    width: 32px;
    height: 32px;
    image-rendering: pixelated;
  }
  .modal-title-text {
    font-family: 'Fredoka', cursive;
    font-size: 22px;
    font-weight: 700;
    color: var(--gold);
    letter-spacing: 0.3px;
  }
  .modal-close {
    background: transparent;
    border: none;
    color: #7388b0;
    font-size: 22px;
    cursor: pointer;
    line-height: 1;
    padding: 4px 8px;
    border-radius: 6px;
    transition: all 0.15s ease;
  }
  .modal-close:hover {
    color: #ffffff;
    background: rgba(255, 255, 255, 0.08);
  }
  .modal-body-scroll {
    padding: 20px 24px 28px;
    overflow-y: auto;
    flex: 1;
  }

  /* HFT Arbitrage Alert Banner (Our Special Power) */
  .arbitrage-banner {
    background: linear-gradient(90deg, rgba(46, 204, 113, 0.18) 0%, rgba(22, 29, 51, 0.9) 100%);
    border: 1px solid rgba(46, 204, 113, 0.4);
    border-radius: 12px;
    padding: 12px 18px;
    margin-bottom: 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
  }
  .arb-left {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .arb-tag {
    background: var(--green);
    color: #0d2615;
    font-weight: 900;
    font-size: 11px;
    padding: 3px 8px;
    border-radius: 5px;
    text-transform: uppercase;
  }
  .arb-text {
    font-size: 14px;
    font-weight: 800;
    color: #ffffff;
  }
  .arb-actions {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  /* Top Stats Layout (from screenshot) */
  .market-stats-top {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    margin-bottom: 16px;
  }
  .stats-typical {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .stats-typical .tag {
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    color: var(--text-muted);
    letter-spacing: 0.5px;
  }
  .stats-typical .big-price {
    font-family: 'Fredoka', cursive;
    font-size: 32px;
    font-weight: 700;
    color: var(--gold);
    line-height: 1.1;
  }
  .stats-typical .median-sub {
    font-size: 13px;
    font-weight: 700;
    color: var(--text-muted);
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .median-sub .green-arrow {
    color: var(--green);
    font-weight: 800;
  }

  .stats-sold {
    display: flex;
    flex-direction: column;
    gap: 4px;
    text-align: right;
  }
  .stats-sold .tag {
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    color: var(--text-muted);
    letter-spacing: 0.5px;
  }
  .stats-sold .big-sold {
    font-size: 30px;
    font-weight: 800;
    color: #ffffff;
    line-height: 1.1;
  }
  .stats-sold .sold-sub {
    font-size: 13px;
    font-weight: 700;
    color: var(--text-muted);
  }

  /* Horizontal Price Ladder (matching maplestory.watch) */
  .price-ladder-box {
    margin-bottom: 22px;
  }
  .ladder-relative-container {
    position: relative;
    height: 22px;
  }
  .ladder-pin {
    position: absolute;
    top: 0;
    transform: translateX(-50%);
    color: #2ecc71;
    font-size: 11px;
    font-weight: 800;
    display: flex;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
    transition: left 0.3s ease;
  }
  .ladder-green-dot {
    color: #2ecc71;
    font-size: 10px;
  }
  .ladder-typical-label {
    position: absolute;
    top: 0;
    transform: translateX(-50%);
    color: var(--gold);
    font-size: 11px;
    font-weight: 800;
    white-space: nowrap;
    transition: left 0.3s ease;
  }
  .ladder-track {
    background: #0f1527;
    height: 8px;
    border-radius: 4px;
    border: 1px solid #232d4b;
    position: relative;
    margin: 4px 0 6px;
  }
  .ladder-fill {
    background: var(--gold);
    height: 100%;
    border-radius: 4px;
    position: absolute;
    opacity: 0.9;
    transition: all 0.3s ease;
  }
  .ladder-dot {
    position: absolute;
    top: 50%;
    transform: translate(-50%, -50%);
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: #2ecc71;
    box-shadow: 0 0 10px rgba(46, 204, 113, 0.7);
    z-index: 2;
    transition: left 0.3s ease;
  }
  .ladder-bounds {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 800;
    color: var(--text-subtle);
  }
  .ladder-alert-prompt {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 12px;
    padding: 8px 14px;
    background: rgba(18, 25, 45, 0.7);
    border: 1px dashed rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    font-size: 12px;
    color: var(--text-muted);
  }
  .ladder-alert-prompt .gold-link {
    color: var(--gold);
    font-weight: 800;
    text-decoration: underline;
    cursor: pointer;
    margin-left: 6px;
  }
  .ladder-alert-prompt .gold-link:hover {
    color: var(--gold-hover);
  }

  /* Graph + Description Container (Side-by-side from screenshot) */
  .graph-desc-grid {
    display: grid;
    grid-template-columns: 2.1fr 1fr;
    gap: 16px;
    margin-bottom: 24px;
  }
  @media (max-width: 800px) {
    .graph-desc-grid {
      grid-template-columns: 1fr;
    }
  }

  .chart-card {
    background: #0c101c;
    border: 1px solid #232c48;
    border-radius: 12px;
    padding: 14px 10px 8px;
    position: relative;
  }
  #echartsModalContainer {
    width: 100%;
    height: 250px;
  }
  .chart-legend-custom {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 0 10px 4px;
    font-size: 11px;
    font-weight: 800;
    color: var(--text-muted);
  }
  .legend-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
  }

  .item-desc-card {
    background: #11172a;
    border: 1px solid #24304e;
    border-radius: 12px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .desc-header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    font-weight: 800;
    color: #93c5fd;
  }
  .desc-box-inner {
    background: #0b0f1a;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    padding: 14px 16px;
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 16px;
    text-align: left;
  }
  .desc-icon-large {
    width: 60px;
    height: 60px;
    background: #151d38;
    border: 1px solid #27375c;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .desc-icon-large img {
    max-width: 42px;
    max-height: 42px;
    image-rendering: pixelated;
  }
  .desc-text-wrapper {
    display: flex;
    flex-direction: column;
    gap: 6px;
    font-size: 13px;
    line-height: 1.4;
  }
  .desc-text-wrapper .line1 {
    font-weight: 700;
    color: #d1dcf0;
  }
  .desc-text-wrapper .line2 {
    font-weight: 700;
    color: #93c5fd;
  }

  /* Bottom Tabs Section (from screenshot) */
  .modal-tabs {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;
    flex-wrap: wrap;
  }
  .tab-btn {
    background: #101626;
    border: 1px solid var(--border-color);
    color: var(--text-muted);
    padding: 8px 16px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 800;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    transition: all 0.15s ease;
  }
  .tab-btn.active {
    background: #1e284a;
    color: #ffffff;
    border-color: #3f5282;
  }
  .tab-badge {
    background: #243356;
    color: #cad8f2;
    font-size: 11px;
    font-weight: 800;
    padding: 2px 8px;
    border-radius: 12px;
  }
  .tab-btn.active .tab-badge {
    background: #2f4270;
    color: var(--gold);
  }
  .btn-filter-pill {
    background: #12182c;
    border: 1px solid var(--border-color);
    color: var(--text-muted);
    font-size: 11px;
    font-weight: 800;
    padding: 6px 12px;
    border-radius: 6px;
    cursor: pointer;
    transition: all 0.15s ease;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .btn-filter-pill.active {
    background: rgba(46, 204, 113, 0.15);
    border-color: var(--green);
    color: var(--green);
  }
  .btn-filter-pill:hover {
    border-color: var(--gold);
  }

  .listings-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  .listings-table th {
    text-align: left;
    padding: 8px 12px;
    color: var(--text-muted);
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    border-bottom: 1px solid var(--border-color);
  }
  .listings-table td {
    padding: 10px 12px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    font-weight: 700;
  }
  .listings-table tr:hover td {
    background: rgba(255, 255, 255, 0.02);
  }

  /* Toast Notification */
  #toast {
    position: fixed;
    bottom: 24px;
    right: 24px;
    background: var(--gold);
    color: #1a1708;
    padding: 12px 20px;
    border-radius: 8px;
    font-weight: 800;
    font-size: 14px;
    box-shadow: 0 6px 20px rgba(0,0,0,0.4);
    opacity: 0;
    transform: translateY(10px);
    transition: all 0.3s ease;
    pointer-events: none;
    z-index: 2000;
  }
  #toast.show { opacity: 1; transform: translateY(0); }

  /* Deal Alert Popup (Top Right) */
  .deal-alert-popup {
    position: fixed;
    top: 24px;
    right: 24px;
    background: #18223c;
    border: 2px solid var(--gold);
    border-radius: 12px;
    padding: 14px 18px;
    box-shadow: 0 12px 36px rgba(0, 0, 0, 0.6), 0 0 18px var(--gold-glow);
    display: flex;
    align-items: flex-start;
    gap: 12px;
    z-index: 3000;
    max-width: 400px;
    transform: translateX(120%);
    transition: transform 0.35s cubic-bezier(0.18, 0.89, 0.32, 1.28), opacity 0.3s ease;
    opacity: 0;
    pointer-events: none;
  }
  .deal-alert-popup.show {
    transform: translateX(0);
    opacity: 1;
    pointer-events: auto;
  }
  .deal-alert-popup .alert-icon {
    font-size: 22px;
    background: rgba(246, 192, 66, 0.15);
    border: 1px solid var(--gold);
    border-radius: 8px;
    width: 38px;
    height: 38px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .deal-alert-popup .alert-tag {
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    color: var(--gold);
    letter-spacing: 0.5px;
    margin-bottom: 2px;
  }
  .deal-alert-popup .alert-title {
    font-size: 15px;
    font-weight: 800;
    color: #ffffff;
    margin-bottom: 3px;
  }
  .deal-alert-popup .alert-detail {
    font-size: 12px;
    font-weight: 700;
    color: var(--text-muted);
    margin-bottom: 3px;
  }
  .deal-alert-popup .alert-loc {
    font-size: 12px;
    font-weight: 800;
    color: #93c5fd;
  }

  .spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    border: 2px solid rgba(255,255,255,0.3);
    border-radius: 50%;
    border-top-color: white;
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>

<div class="sky">
  <div class="stars"></div>
  <div class="moon"></div>
</div>

<div class="container">
  <header>
    <div class="brand">
      <div class="brand-mushroom"></div>
      <div>
        <div class="brand-title">meso<span class="gold">.watch</span> & maplestory<span class="gold">.watch</span></div>
        <div class="brand-sub">
          MapleStory Classic Arbitrage Sniper
          <span class="hft-pill">Scroll HFT Sniper</span>
        </div>
      </div>
    </div>
    <div class="header-controls">
      <div id="countdown" style="font-size: 13px; font-weight: 800; color: var(--text-muted);">Refreshing in 30s</div>
      <button id="soundBtn" class="btn" onclick="toggleSound()">🔔 Sound: ON</button>
      <button id="testSoundBtn" class="btn" onclick="triggerTestAlert()" title="Click to test sample audio chime and alert popup">▶ Test Alert</button>
      <button id="refreshBtn" class="btn btn-gold" onclick="manualRefresh()">
        <span id="refreshIcon">🔄</span> Scan Now
      </button>
    </div>
  </header>

  <div class="metrics-grid">
    <div class="metric-card">
      <div class="metric-title">Active Scroll Deals</div>
      <div class="metric-val gold" id="statDealsCount">–</div>
      <div id="statSourceBreakdown" style="font-size: 11px; font-weight: 800; color: var(--text-muted); margin-top: 3px;">–</div>
    </div>
    <div class="metric-card">
      <div class="metric-title">Top Net Profit / Flip</div>
      <div class="metric-val green" id="statTopProfit">–</div>
    </div>
    <div class="metric-card">
      <div class="metric-title">Average Net ROI</div>
      <div class="metric-val" id="statAvgMargin">–</div>
    </div>
    <div class="metric-card">
      <div class="metric-title">Marketplace Fee</div>
      <div class="metric-val" style="color: var(--text-muted);">3.0% (Deducted)</div>
    </div>
  </div>

  <div class="filter-bar">
    <div class="filter-col" style="flex: 2;">
      <label>Search Scroll</label>
      <input type="text" id="searchInput" placeholder="e.g. Overall, Earring, Gloves, Speed..." oninput="applyFilters()">
    </div>
    <div class="filter-col">
      <label>Data Provider</label>
      <select id="sourceFilterInput" onchange="onSourceFilterChange()">
        <option value="both" selected>🌐 Both (meso & maple)</option>
        <option value="meso.watch">🟠 meso.watch</option>
        <option value="maplestory.watch">🔵 maplestory.watch</option>
      </select>
    </div>
    <div class="filter-col">
      <label>Deal Timing / Type</label>
      <select id="dealTypeInput" onchange="applyFilters()">
        <option value="all" selected>✨ All Deals (Fresh + Retro)</option>
        <option value="fresh">⚡ Fresh Snipes Only (≤ 1h)</option>
        <option value="retroactive">🕰️ Retroactive Sleeper Deals (> 1h)</option>
      </select>
    </div>
    <div class="filter-col">
      <label>Max Listing Age</label>
      <select id="maxAgeInput" onchange="applyFilters()">
        <option value="15">Within 15 mins (Ultra fresh)</option>
        <option value="30">Within 30 mins</option>
        <option value="60">Within 1 hour</option>
        <option value="180">Within 3 hours</option>
        <option value="360">Within 6 hours</option>
        <option value="720">Within 12 hours</option>
        <option value="1440" selected>Within 24 hours (All permits)</option>
      </select>
    </div>
    <div class="filter-col">
      <label>Sort Deals By</label>
      <select id="sortByInput" onchange="applyFilters()">
        <option value="seen" selected>🕒 Seen (Freshest first)</option>
        <option value="profit">💰 Net Profit (Highest)</option>
        <option value="margin">📈 ROI % (Highest)</option>
        <option value="sales">⚡ Turnover (Highest)</option>
      </select>
    </div>
    <div class="filter-col">
      <label>Min Net Profit (Mesos)</label>
      <input type="number" id="minProfitInput" value="1000" step="500" onchange="applyFilters()">
    </div>
    <div class="filter-col">
      <label>Min Net ROI %</label>
      <input type="number" id="minMarginInput" value="2.5" step="0.5" onchange="applyFilters()">
    </div>
    <div class="filter-col">
      <label>Min 24h Sales (Turnover)</label>
      <input type="number" id="minSalesInput" value="15" step="5" onchange="applyFilters()">
    </div>
    <div class="filter-col">
      <label>Max Buy Price Budget</label>
      <input type="number" id="maxBuyInput" value="0" placeholder="0 = Unlimited" onchange="applyFilters()">
    </div>
  </div>

  <div id="dealsContainer" class="deals-list">
    <div style="text-align: center; padding: 60px 20px; color: var(--text-muted);">
      <div class="spinner" style="width: 28px; height: 28px; margin-bottom: 12px;"></div>
      <p style="font-weight: 800; font-size: 16px;">Scanning meso.watch & maplestory.watch for scroll deals...</p>
    </div>
  </div>
</div>

<!-- ============================================================ -->
<!-- AUTHENTIC MARKET MODAL WITH ECHARTS GRAPH                     -->
<!-- ============================================================ -->
<div id="itemModalBackdrop" class="modal-backdrop" onclick="closeModalOnBackdrop(event)">
  <div class="modal-window">
    <div class="modal-header">
      <div class="modal-title-left">
        <img id="modalIcon" src="" alt="scroll">
        <div>
          <div id="modalTitle" class="modal-title-text">Scroll Name</div>
          <div id="modalSourceBadge" style="margin-top: 3px;"></div>
        </div>
      </div>
      <div style="display: flex; align-items: center; gap: 8px;">
        <a id="modalTrackerLink" href="#" target="_blank" class="btn btn-source" style="text-decoration: none;">🔗 Open Tracker</a>
        <button class="modal-close" onclick="closeModal()" title="Close">✕</button>
      </div>
    </div>

    <div class="modal-body-scroll" id="modalBodyScroll">
      <!-- HFT Arbitrage Recommendation Banner -->
      <div id="modalArbBanner" class="arbitrage-banner">
        <div class="arb-left">
          <span class="arb-tag">HFT Flip</span>
          <div class="arb-text" id="modalArbText">Buy at 50,000 → Relist at 54,999 (-3% fee: -1,650) → Net Profit: +3,349 (+6.7% ROI)</div>
        </div>
        <div class="arb-actions">
          <button id="modalCopyBtn" class="btn btn-gold" style="padding: 5px 10px; font-size: 12px;">📋 Copy FM Location</button>
        </div>
      </div>

      <!-- Top Market Stats (Identical to maplestory.watch) -->
      <div class="market-stats-top">
        <div class="stats-typical">
          <div class="tag">TYPICAL</div>
          <div class="big-price" id="modalTypicalPrice">1.1M – 1.15M</div>
          <div class="median-sub" id="modalMedianSub">
            median <b id="modalMedianVal">1,100,000</b>
            <span class="green-arrow" id="modalChange">▲ 10.0%</span>
          </div>
        </div>
        <div class="stats-sold">
          <div class="tag">SOLD, 14 DAYS</div>
          <div class="big-sold" id="modalTotalSold">1,256</div>
          <div class="sold-sub" id="modalVolumeSub">1.1B mesos spent · An NPC pays 1</div>
        </div>
      </div>

      <!-- Horizontal Price Ladder (Identical to maplestory.watch) -->
      <div class="price-ladder-box">
        <div class="ladder-relative-container">
          <div id="ladderPin" class="ladder-pin" style="left: 30%;">
            <span class="ladder-green-dot">●</span> Cheapest <span id="ladderCheapVal">1,099,000</span>
          </div>
          <div id="ladderTypicalMark" class="ladder-typical-label" style="left: 65%;">Typical</div>
        </div>
        <div class="ladder-track">
          <div id="ladderFill" class="ladder-fill" style="left: 50%; width: 30%;"></div>
          <div id="ladderDot" class="ladder-dot" style="left: 30%;"></div>
        </div>
        <div class="ladder-bounds">
          <span id="ladderLowBound">1.1M</span>
          <span id="ladderHighBound">1.2M</span>
        </div>
        <div class="ladder-alert-prompt">
          <div>
            <span>🔔</span> Get told when it's listed under a price.
            <span class="gold-link" onclick="triggerTestAlert()">Set an alert</span>
          </div>
          <div style="font-size: 11px; opacity: 0.7;">or click a price on the ladder</div>
        </div>
      </div>

      <!-- Side-by-Side: Graph & Item Description (Identical to maplestory.watch) -->
      <div class="graph-desc-grid">
        <div class="chart-card">
          <div id="echartsModalContainer"></div>
          <div class="chart-legend-custom">
            <div><span class="legend-dot" style="background: #ca8416;"></span> Sold, median</div>
            <div><span class="legend-dot" style="background: rgba(202, 132, 22, 0.4);"></span> Sold, middle half</div>
            <div><span class="legend-dot" style="background: #4a90e2;"></span> Asked, median</div>
            <div><span class="legend-dot" style="background: rgba(74, 144, 226, 0.4);"></span> Asked, middle half</div>
          </div>
        </div>
        <div class="item-desc-card">
          <div class="desc-header">
            <span style="color: #4a90e2; font-size: 16px;">•</span>
            <span id="modalDescTitle">Scroll Details</span>
          </div>
          <div class="desc-box-inner">
            <div class="desc-icon-large">
              <img id="modalDescIcon" src="" alt="item">
            </div>
            <div class="desc-text-wrapper">
              <div id="modalDescLine1" class="line1">Improves Weapon Attack on gloves.</div>
              <div id="modalDescLine2" class="line2">Success rate: 60%, Weapon Attack +2</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Bottom Tables (Where to buy / Recent sales) -->
      <div>
        <div class="modal-tabs">
          <button id="tabBuyBtn" class="tab-btn active" onclick="switchModalTab('buy')">
            Where to buy <span class="tab-badge" id="modalBuyCount">0</span>
          </button>
          <button id="tabSalesBtn" class="tab-btn" onclick="switchModalTab('sales')">
            Recent sales <span class="tab-badge" id="modalSalesCount">0</span>
          </button>
          <div style="margin-left: auto; display: flex; align-items: center; gap: 8px;">
            <button id="btnFreshOnly" class="btn-filter-pill" onclick="toggleModalFreshOnly()">
              ⚡ Fresh only (&lt;1h)
            </button>
          </div>
        </div>
        <div id="tabBuyContent">
          <table class="listings-table">
            <thead>
              <tr>
                <th id="thBuyPrice" style="cursor: pointer; user-select: none;" onclick="sortModalListings('price')">PRICE <span id="arrowPrice"></span></th>
                <th>SELLER</th>
                <th>LOCATION</th>
                <th id="thBuySeen" style="cursor: pointer; user-select: none; color: var(--gold);" onclick="sortModalListings('seen')">SEEN <span id="arrowSeen">▼</span></th>
              </tr>
            </thead>
            <tbody id="modalBuyTbody"></tbody>
          </table>
        </div>
        <div id="tabSalesContent" style="display: none;">
          <table class="listings-table">
            <thead>
              <tr>
                <th>SALE PRICE</th>
                <th>SELLER</th>
                <th>LOCATION</th>
                <th>SOLD AT</th>
              </tr>
            </thead>
            <tbody id="modalSalesTbody"></tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</div>

<!-- Sample Deal Alert Popup -->
<div id="sampleAlertPopup" class="deal-alert-popup">
  <div class="alert-icon">🔔</div>
  <div class="alert-content">
    <div class="alert-tag">✨ Sample Deal Alert</div>
    <div class="alert-title" id="popupTitle">Gloves Attack Scroll: Intermediate</div>
    <div class="alert-detail" id="popupDetail">
      Buy: <b style="color:var(--gold);">1,066,666</b> → Sell: <b style="color:#60a5fa;">1,099,987</b> · Net: <b style="color:var(--green);">+32,321 m</b>
    </div>
    <div class="alert-loc" id="popupLoc">📍 Ch 14 Free Market &lt;15&gt; (Seller: ra1la)</div>
  </div>
  <button onclick="document.getElementById('sampleAlertPopup').classList.remove('show')" style="background:none; border:none; color:var(--text-muted); cursor:pointer; font-size:16px; margin-left:6px; line-height:1;">✕</button>
</div>

<div id="toast">Copied to clipboard!</div>

<script>
let allDeals = [];
let soundEnabled = true;
let countdownSec = 30;
let lastKnownDealIds = new Set();
let modalChartInstance = null;
let currentModalItemData = null;

// Where a shop stands in its Free Market room: pos is {x, y} as 0-1 fractions
// (x from the left, y from the top), only known for logged-in maplestory.watch data.
function roomSpot(pos) {
  if (!pos || typeof pos.x !== 'number' || typeof pos.y !== 'number') return null;
  const h = pos.x < 0.33 ? 'left' : (pos.x < 0.67 ? 'center' : 'right');
  const v = pos.y < 0.33 ? 'top' : (pos.y < 0.67 ? 'middle' : 'bottom');
  return { text: `${h}, ${v}`, x: Math.round(pos.x * 100), y: Math.round(pos.y * 100) };
}

function roomSpotHtml(pos) {
  const s = roomSpot(pos);
  if (!s) return '';
  return `<span class="room-spot" title="Shop position in the room: ${s.x}% from the left, ${s.y}% from the top"><span class="mini-room"><i style="left:${s.x}%; top:${s.y}%;"></i></span>${s.text}</span>`;
}

function formatNumber(num) {
  if (num === null || num === undefined) return '-';
  return Math.round(num).toLocaleString();
}

function formatMesoCompact(num) {
  if (!num) return '0';
  if (num >= 1000000000) return (num / 1000000000).toFixed(1) + 'B';
  if (num >= 1000000) return (num / 1000000).toFixed(2) + 'M';
  if (num >= 1000) return (num / 1000).toFixed(0) + 'K';
  return num.toString();
}

function copyToClipboard(text) {
  navigator.clipboard.writeText(text).then(() => {
    showToast(`Copied: "${text}"`);
  });
}

function showToast(msg) {
  const toast = document.getElementById('toast');
  toast.innerText = msg;
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), 2200);
}

function toggleSound() {
  soundEnabled = !soundEnabled;
  const btn = document.getElementById('soundBtn');
  btn.innerText = soundEnabled ? '🔔 Sound: ON' : '🔕 Sound: OFF';
  btn.style.borderColor = soundEnabled ? 'var(--gold)' : 'var(--border-color)';

  if (soundEnabled) {
    playDealChime();
    showSampleAlert('🔔 Sound ON · Sample Alert Triggered');
  } else {
    showToast('🔕 Sound alerts muted. Click again to turn ON & test.');
  }
}

function triggerTestAlert() {
  playDealChime();
  showSampleAlert('🔔 Test Alert · Deal Detected!');
}

function showSampleAlert(customTag) {
  const popup = document.getElementById('sampleAlertPopup');
  if (!popup) return;

  // Use a deal from the current list if available
  let name = 'Gloves Attack Scroll: Intermediate';
  let buy = '1,066,666';
  let sell = '1,099,987';
  let profit = '+32,321 m (+3.0%)';
  let loc = 'Ch 14 Free Market <15> (Seller: ra1la)';

  if (allDeals && allDeals.length > 0) {
    const d = allDeals[0];
    name = d.name;
    buy = formatNumber(d.buy_price);
    sell = formatNumber(d.fast_sell_price);
    profit = `+${formatNumber(d.fast_net_profit)} m (+${d.fast_net_margin_pct}%)`;
    const spot = roomSpot(d.pos);
    loc = `Ch ${d.channel} ${d.map_name} (${spot ? spot.text : 'Seller: ' + d.seller})`;
  }

  if (customTag) {
    popup.querySelector('.alert-tag').innerText = customTag;
  } else {
    popup.querySelector('.alert-tag').innerText = '✨ Sample Deal Alert';
  }

  document.getElementById('popupTitle').innerText = name;
  document.getElementById('popupDetail').innerHTML = `Buy: <b style="color:var(--gold);">${buy}</b> → Sell: <b style="color:#60a5fa;">${sell}</b> · Net Profit: <b style="color:var(--green);">${profit}</b>`;
  document.getElementById('popupLoc').innerText = `📍 ${loc}`;

  popup.classList.add('show');
  setTimeout(() => {
    popup.classList.remove('show');
  }, 4500);
}

function playDealChime() {
  try {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    const audioCtx = new AudioContext();
    if (audioCtx.state === 'suspended') {
      audioCtx.resume();
    }
    const now = audioCtx.currentTime;
    // Ascending 4-note sparkle chime (C5 -> E5 -> G5 -> C6)
    const notes = [
      { f: 523.25, t: 0.00, d: 0.12 }, // C5
      { f: 659.25, t: 0.08, d: 0.12 }, // E5
      { f: 783.99, t: 0.16, d: 0.14 }, // G5
      { f: 1046.50, t: 0.24, d: 0.28 } // C6
    ];
    notes.forEach(n => {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(n.f, now + n.t);
      gain.gain.setValueAtTime(0.0001, now + n.t);
      gain.gain.linearRampToValueAtTime(0.25, now + n.t + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + n.t + n.d);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now + n.t);
      osc.stop(now + n.t + n.d);
    });
  } catch (e) {
    console.error('Audio chime error:', e);
  }
}

let currentSourceFilter = 'both';

function onSourceFilterChange() {
  const sel = document.getElementById('sourceFilterInput');
  currentSourceFilter = sel ? sel.value : 'both';
  fetchDeals(currentSourceFilter);
}

async function fetchDeals(sourceOverride) {
  const icon = document.getElementById('refreshIcon');
  if (icon) icon.innerHTML = '<span class="spinner"></span>';
  try {
    const src = sourceOverride || (document.getElementById('sourceFilterInput') ? document.getElementById('sourceFilterInput').value : currentSourceFilter || 'both');
    const resp = await fetch(`/api/deals?source=${encodeURIComponent(src)}`);
    const data = await resp.json();
    allDeals = data.deals || [];

    let hasNew = false;
    for (const d of allDeals) {
      if (!lastKnownDealIds.has(d.id)) {
        hasNew = true;
        break;
      }
    }
    if (hasNew && lastKnownDealIds.size > 0) {
      playDealChime();
    }
    lastKnownDealIds = new Set(allDeals.map(d => d.id));

    applyFilters();
  } catch (err) {
    console.error('Failed to fetch deals:', err);
  } finally {
    if (icon) icon.innerText = '🔄';
    countdownSec = 30;
  }
}

function applyFilters() {
  const query = document.getElementById('searchInput').value.trim().toLowerCase();
  const maxAge = parseFloat(document.getElementById('maxAgeInput').value) || 1440;
  const dealType = document.getElementById('dealTypeInput') ? document.getElementById('dealTypeInput').value : 'all';
  const minProfit = parseFloat(document.getElementById('minProfitInput').value) || 0;
  const minMargin = parseFloat(document.getElementById('minMarginInput').value) || 0;
  const minSales = parseFloat(document.getElementById('minSalesInput').value) || 0;
  const maxBuy = parseFloat(document.getElementById('maxBuyInput').value) || 0;
  const sortBy = document.getElementById('sortByInput') ? document.getElementById('sortByInput').value : 'seen';
  const sourceFilter = document.getElementById('sourceFilterInput') ? document.getElementById('sourceFilterInput').value : 'both';

  const filtered = allDeals.filter(d => {
    if (sourceFilter && sourceFilter !== 'both' && sourceFilter !== 'all' && d.source !== sourceFilter) return false;
    if (dealType === 'fresh' && d.is_retroactive) return false;
    if (dealType === 'retroactive' && !d.is_retroactive) return false;
    if (query && !d.name.toLowerCase().includes(query)) return false;
    if (d.age_minutes && d.age_minutes > maxAge) return false;
    if (d.fast_net_profit < minProfit) return false;
    if (d.fast_net_margin_pct < minMargin) return false;
    if (d.sales24h < minSales) return false;
    if (maxBuy > 0 && d.buy_price > maxBuy) return false;
    return true;
  });

  // Automatically sort deals by selected criteria (default: seen / freshest first)
  filtered.sort((a, b) => {
    if (sortBy === 'seen') {
      const aRetro = a.is_retroactive ? 0 : 1;
      const bRetro = b.is_retroactive ? 0 : 1;
      if (aRetro !== bRetro) return bRetro - aRetro;
      return (b.seen || 0) - (a.seen || 0);
    } else if (sortBy === 'profit') {
      return b.fast_net_profit - a.fast_net_profit;
    } else if (sortBy === 'margin') {
      return b.fast_net_margin_pct - a.fast_net_margin_pct;
    } else if (sortBy === 'sales') {
      return b.sales24h - a.sales24h;
    }
    return (b.seen || 0) - (a.seen || 0);
  });

  renderDeals(filtered);
  updateStats(filtered);
}

function updateStats(deals) {
  document.getElementById('statDealsCount').innerText = deals.length;
  const freshCount = deals.filter(d => !d.is_retroactive).length;
  const retroCount = deals.filter(d => d.is_retroactive).length;
  const mesoCount = deals.filter(d => (d.source === 'meso.watch' || d.source === 'meso')).length;
  const mapleCount = deals.filter(d => (d.source === 'maplestory.watch' || d.source === 'maple')).length;
  const breakdownEl = document.getElementById('statSourceBreakdown');
  if (breakdownEl) {
    breakdownEl.innerHTML = `
      <span style="color:#4ade80;">⚡ ${freshCount} fresh</span> · <span style="color:#c084fc;">🕰️ ${retroCount} retro</span>
      <span style="opacity:0.4; margin: 0 4px;">|</span>
      <span style="color:#ff9800;">🟠 ${mesoCount} meso</span> · <span style="color:#60a5fa;">🔵 ${mapleCount} maple</span>
    `;
  }

  if (deals.length > 0) {
    const topProfit = Math.max(...deals.map(d => d.fast_net_profit));
    const avgMargin = (deals.reduce((acc, d) => acc + d.fast_net_margin_pct, 0) / deals.length).toFixed(1);
    document.getElementById('statTopProfit').innerText = `+${formatNumber(topProfit)} m`;
    document.getElementById('statAvgMargin').innerText = `+${avgMargin}%`;
  } else {
    document.getElementById('statTopProfit').innerText = '-';
    document.getElementById('statAvgMargin').innerText = '-';
  }
}

function renderDeals(deals) {
  const container = document.getElementById('dealsContainer');
  if (deals.length === 0) {
    container.innerHTML = `
      <div style="text-align: center; padding: 60px 20px; background: var(--card-bg); border: 1px dashed var(--border-color); border-radius: 12px; color: var(--text-muted);">
        <h3 style="font-size: 18px; color: var(--text-primary); margin-bottom: 8px;">No scroll deals match your current filters</h3>
        <p>Try selecting a higher Max Age window, lowering Min Profit, or clearing the search box.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = deals.map((d, index) => {
    const copyPayload = `/map ${d.map_name} (Ch ${d.channel}, Seller: ${d.seller})`;
    const iconUrl = d.icon_url || (d.icon_id ? `https://maplestory.io/api/MCW/1/item/${d.icon_id}/icon` : 'https://meso.watch/favicon.png');
    const isMeso = (d.source === 'meso.watch' || d.source === 'meso');
    const srcClass = isMeso ? 'badge-meso' : 'badge-maple';
    const srcLabel = isMeso ? 'meso.watch' : 'maplestory.watch';
    const srcIcon = isMeso ? '🟠' : '🔵';
    const srcBtnClass = isMeso ? 'btn-source-meso' : 'btn-source-maple';
    const srcBtnText = isMeso ? '🟠 meso.watch ↗' : '🔵 maple.watch ↗';
    const trackerUrl = d.source_url || (isMeso ? `https://meso.watch/?q=${encodeURIComponent(d.name)}` : `https://maplestory.watch/market?item=${encodeURIComponent(d.name)}`);

    const timingBadge = d.is_retroactive
      ? `<span class="badge badge-retro" title="Listed ${d.first_seen_age_str || d.seen_str} · Now an undervalued floor deal!">🕰️ RETRO (${d.first_seen_age_str || d.seen_str})</span>`
      : `<span class="badge badge-fresh" title="Fresh snipe!">⚡ FRESH (${d.seen_str || '<1m ago'})</span>`;

    return `
      <div class="deal-row" onclick="openItemModal('${encodeURIComponent(d.name)}', '${srcLabel}')">
        <div class="deal-item">
          <div class="item-icon">
            <img src="${iconUrl}" onerror="this.src='https://meso.watch/favicon.png'" alt="icon">
          </div>
          <div class="item-names">
            <div class="item-name-text">
              <span style="color: var(--gold); font-size: 13px; margin-right: 4px;">#${index + 1}</span>
              ${d.name}
            </div>
            <div class="item-badges">
              <span class="badge ${srcClass}">${srcIcon} ${srcLabel}</span>
              ${timingBadge}
              <span style="font-size: 11px; font-weight: 800; color: #93c5fd;">⚡ ${d.sales24h}/d</span>
              ${d.available_qty > 1 ? `<span style="font-size: 11px; font-weight: 800; color: var(--gold);">📦 Qty: ${d.available_qty}</span>` : ''}
            </div>
            ${d.is_retroactive ? `<div class="retro-note">📈 Market shift · Listed ${d.first_seen_age_str || d.seen_str} · Now floor opportunity!</div>` : ''}
          </div>
        </div>

        <div class="stat-block">
          <div class="lbl">1. Buy Floor</div>
          <div class="val" style="color: var(--gold);">${formatNumber(d.buy_price)}</div>
          <div class="sub">Typ: ${formatNumber(d.typical_price)}</div>
        </div>

        <div class="stat-block">
          <div class="lbl">2. Fast Sell</div>
          <div class="val" style="color: #60a5fa;">${formatNumber(d.fast_sell_price)}</div>
          <div class="sub">3% Fee: -${formatNumber(d.fast_fee)}</div>
        </div>

        <div class="profit-box">
          <div class="lbl" style="color: var(--green);">Net Profit</div>
          <div class="pval">+${formatNumber(d.fast_net_profit)}</div>
          <div class="proi">${d.fast_net_margin_pct > 0 ? '+' : ''}${d.fast_net_margin_pct}% ROI</div>
        </div>

        <div class="loc-chip" onclick="event.stopPropagation(); copyToClipboard('${copyPayload}')" title="Click to copy in-game command: ${copyPayload}">
          <div style="display: flex; flex-direction: column; align-items: flex-start; gap: 5px;">
            <span style="white-space: nowrap;">📍 Ch ${d.channel} · ${d.map_name}</span>
            ${roomSpotHtml(d.pos) || `<span class="seller-tag">👤 ${d.seller || 'Unknown'}</span>`}
          </div>
          <span style="opacity: 0.7; font-size: 11px;">📋</span>
        </div>

        <div style="display: flex; gap: 6px; align-items: center;">
          <button class="btn-chart" onclick="event.stopPropagation(); openItemModal('${encodeURIComponent(d.name)}', '${srcLabel}')">
            📊 Graph
          </button>
          <a href="${trackerUrl}" target="_blank" class="btn-source ${srcBtnClass}" onclick="event.stopPropagation();" title="Open ${srcLabel} tracker in new tab">
            ${srcBtnText}
          </a>
        </div>
      </div>
    `;
  }).join('');
}

// Helper to generate authentic in-game scroll descriptions and stats
function getScrollDescription(name) {
  if (!name) return { line1: 'Specialized scroll for upgrading gear.', line2: 'Improves gear stats in MapleStory Classic.' };
  
  let gear = 'gear';
  let stat = 'stats';
  let rate = '60%';
  let effect = '';

  const lower = name.toLowerCase();

  // Determine gear
  if (lower.includes('gloves') || lower.includes('glove')) gear = 'gloves';
  else if (lower.includes('cape')) gear = 'cape';
  else if (lower.includes('overall')) gear = 'overall armor';
  else if (lower.includes('helmet') || lower.includes('hat')) gear = 'helmet';
  else if (lower.includes('shoes') || lower.includes('shoe')) gear = 'shoes';
  else if (lower.includes('shield')) gear = 'shields';
  else if (lower.includes('top')) gear = 'top';
  else if (lower.includes('bottom') || lower.includes('pants')) gear = 'bottom';
  else if (lower.includes('earring')) gear = 'earrings';
  else if (lower.includes('one-handed sword')) gear = 'one-handed swords';
  else if (lower.includes('two-handed sword')) gear = 'two-handed swords';
  else if (lower.includes('one-handed axe')) gear = 'one-handed axes';
  else if (lower.includes('two-handed axe')) gear = 'two-handed axes';
  else if (lower.includes('one-handed blunt')) gear = 'one-handed blunt weapons';
  else if (lower.includes('two-handed blunt')) gear = 'two-handed blunt weapons';
  else if (lower.includes('dagger')) gear = 'daggers';
  else if (lower.includes('claw')) gear = 'claws';
  else if (lower.includes('bow')) gear = 'bows';
  else if (lower.includes('crossbow')) gear = 'crossbows';
  else if (lower.includes('staff')) gear = 'staves';
  else if (lower.includes('wand')) gear = 'wands';
  else if (lower.includes('spear')) gear = 'spears';
  else if (lower.includes('polearm')) gear = 'polearms';

  // Determine stat
  if (lower.includes('attack') || lower.includes('att')) {
    if (lower.includes('magic')) stat = 'Magic Attack';
    else stat = 'Weapon Attack';
  } else if (lower.includes('str')) stat = 'STR';
  else if (lower.includes('dex')) stat = 'DEX';
  else if (lower.includes('int')) stat = 'INT';
  else if (lower.includes('luk')) stat = 'LUK';
  else if (lower.includes('hp')) stat = 'Max HP';
  else if (lower.includes('mp')) stat = 'Max MP';
  else if (lower.includes('speed')) stat = 'Movement Speed';
  else if (lower.includes('jump')) stat = 'Jump';
  else if (lower.includes('defense') || lower.includes('def')) stat = 'Physical Defense';
  else if (lower.includes('accuracy') || lower.includes('acc')) stat = 'Accuracy';
  else if (lower.includes('avoid') || lower.includes('avoidability')) stat = 'Avoidability';

  // Determine tier & stats
  if (lower.includes('chaos')) {
    rate = '60%';
    effect = 'Stats -5 to +5 randomly';
    return {
      line1: `Alters stats on ${gear} randomly.`,
      line2: `Success rate: ${rate}, ${effect}`
    };
  }

  if (lower.includes('lesser') || lower.includes('100%')) {
    rate = '100%';
    if (stat === 'Weapon Attack' || stat === 'Magic Attack') effect = `${stat} +1`;
    else if (stat === 'STR' || stat === 'DEX' || stat === 'INT' || stat === 'LUK') effect = `${stat} +1`;
    else if (stat === 'Max HP' || stat === 'Max MP') effect = `${stat} +10`;
    else if (stat === 'Movement Speed' || stat === 'Jump') effect = `${stat} +1`;
    else effect = `${stat} +1`;
  } else if (lower.includes('greater') || lower.includes('10%')) {
    rate = '10%';
    if (stat === 'Weapon Attack') effect = (gear.includes('sword') || gear.includes('spear') || gear.includes('polearm')) ? 'Weapon Attack +5, STR +3' : 'Weapon Attack +3';
    else if (stat === 'Magic Attack') effect = 'Magic Attack +5, INT +3';
    else if (stat === 'STR' || stat === 'DEX' || stat === 'INT' || stat === 'LUK') effect = `${stat} +3`;
    else if (stat === 'Max HP' || stat === 'Max MP') effect = `${stat} +70`;
    else if (stat === 'Movement Speed' || stat === 'Jump') effect = `${stat} +3`;
    else effect = `${stat} +3`;
  } else {
    // Intermediate (60%) default
    rate = '60%';
    if (stat === 'Weapon Attack') effect = 'Weapon Attack +2';
    else if (stat === 'Magic Attack') effect = 'Magic Attack +2, INT +1';
    else if (stat === 'STR' || stat === 'DEX' || stat === 'INT' || stat === 'LUK') effect = `${stat} +2`;
    else if (stat === 'Max HP' || stat === 'Max MP') effect = `${stat} +30`;
    else if (stat === 'Movement Speed' || stat === 'Jump') effect = `${stat} +2`;
    else effect = `${stat} +2`;
  }

  return {
    line1: `Improves ${stat} on ${gear}.`,
    line2: `Success rate: ${rate}, ${effect}`
  };
}

let currentModalSortKey = 'seen';
let currentModalSortDesc = true;
let currentModalFreshOnly = false;

function toggleModalFreshOnly() {
  currentModalFreshOnly = !currentModalFreshOnly;
  const btn = document.getElementById('btnFreshOnly');
  if (btn) {
    btn.classList.toggle('active', currentModalFreshOnly);
    btn.innerText = currentModalFreshOnly ? '✓ Fresh only (<1h)' : '⚡ Fresh only (<1h)';
  }
  renderModalListingsTable();
}

// ============================================================
// MODAL & ECHARTS GRAPH RENDERING (MATCHING SCREENSHOT)
// ============================================================
async function openItemModal(encodedName, source = '') {
  const modal = document.getElementById('itemModalBackdrop');
  modal.classList.add('open');

  const scrollBody = document.getElementById('modalBodyScroll');
  if (scrollBody) scrollBody.scrollTop = 0;

  const itemName = decodeURIComponent(encodedName);
  document.getElementById('modalTitle').innerText = itemName;
  document.getElementById('modalDescTitle').innerText = itemName;

  const desc = getScrollDescription(itemName);
  const l1 = document.getElementById('modalDescLine1');
  const l2 = document.getElementById('modalDescLine2');
  if (l1) l1.innerText = desc.line1;
  if (l2) l2.innerText = desc.line2;

  currentModalSortKey = 'seen';
  currentModalSortDesc = true;
  currentModalFreshOnly = false;
  const btn = document.getElementById('btnFreshOnly');
  if (btn) {
    btn.classList.remove('active');
    btn.innerText = '⚡ Fresh only (<1h)';
  }

  try {
    const url = `/api/item?name=${encodeURIComponent(itemName)}` + (source ? `&source=${encodeURIComponent(source)}` : '');
    const resp = await fetch(url);
    const data = await resp.json();
    currentModalItemData = data;
    renderModalData(data);
  } catch (err) {
    console.error('Failed to load item detail:', err);
  }
}

function closeModal() {
  document.getElementById('itemModalBackdrop').classList.remove('open');
}

function closeModalOnBackdrop(e) {
  if (e.target.id === 'itemModalBackdrop') {
    closeModal();
  }
}

function switchModalTab(tab) {
  const buyBtn = document.getElementById('tabBuyBtn');
  const salesBtn = document.getElementById('tabSalesBtn');
  const buyContent = document.getElementById('tabBuyContent');
  const salesContent = document.getElementById('tabSalesContent');

  if (tab === 'buy') {
    buyBtn.classList.add('active');
    salesBtn.classList.remove('active');
    buyContent.style.display = 'block';
    salesContent.style.display = 'none';
  } else {
    salesBtn.classList.add('active');
    buyBtn.classList.remove('active');
    buyContent.style.display = 'none';
    salesContent.style.display = 'block';
  }
}

function sortModalListings(key) {
  if (currentModalSortKey === key) {
    currentModalSortDesc = !currentModalSortDesc;
  } else {
    currentModalSortKey = key;
    currentModalSortDesc = (key === 'seen'); // default seen is desc (newest first), price is asc
  }
  renderModalListingsTable();
}

function renderModalListingsTable() {
  if (!currentModalItemData || !currentModalItemData.detail) return;
  const detail = currentModalItemData.detail;
  const summary = currentModalItemData.summary || {};
  const typical = summary.typical || 0;

  let listings = (detail.listings || []).filter(l => !l.soldOut && !l.closed);

  if (currentModalFreshOnly) {
    const nowSec = Date.now() / 1000;
    listings = listings.filter(l => l.seen && (nowSec - l.seen) <= 3600);
  }

  document.getElementById('modalBuyCount').innerText = listings.length;

  const arrowSeen = document.getElementById('arrowSeen');
  const arrowPrice = document.getElementById('arrowPrice');
  const thSeen = document.getElementById('thBuySeen');
  const thPrice = document.getElementById('thBuyPrice');

  if (currentModalSortKey === 'seen') {
    if (arrowSeen) arrowSeen.innerText = currentModalSortDesc ? ' ▼' : ' ▲';
    if (arrowPrice) arrowPrice.innerText = '';
    if (thSeen) thSeen.style.color = 'var(--gold)';
    if (thPrice) thPrice.style.color = 'var(--text-muted)';
    listings.sort((a, b) => {
      const aVal = a.seen || 0;
      const bVal = b.seen || 0;
      return currentModalSortDesc ? (bVal - aVal) : (aVal - bVal);
    });
  } else {
    if (arrowPrice) arrowPrice.innerText = currentModalSortDesc ? ' ▼' : ' ▲';
    if (arrowSeen) arrowSeen.innerText = '';
    if (thPrice) thPrice.style.color = 'var(--gold)';
    if (thSeen) thSeen.style.color = 'var(--text-muted)';
    listings.sort((a, b) => {
      const aVal = a.unit || a.price || 0;
      const bVal = b.unit || b.price || 0;
      return currentModalSortDesc ? (bVal - aVal) : (aVal - bVal);
    });
  }

  const buyTbody = document.getElementById('modalBuyTbody');
  if (listings.length === 0) {
    buyTbody.innerHTML = `<tr><td colspan="4" style="text-align:center; padding: 30px; color: var(--text-muted);">No active listings match this criteria</td></tr>`;
    return;
  }

  buyTbody.innerHTML = listings.slice(0, 50).map(l => {
    const diffPct = typical > 0 ? (((l.unit - typical) / typical) * 100).toFixed(0) : 0;
    const diffStr = diffPct > 0 ? `+${diffPct}%` : (diffPct < 0 ? `${diffPct}%` : '±0%');
    const diffColor = diffPct < 0 ? 'var(--green)' : (diffPct > 0 ? '#f87171' : 'var(--text-subtle)');

    const ageM = l.seen ? Math.round((Date.now() / 1000 - l.seen) / 60) : null;
    const ageStr = ageM !== null ? (ageM < 60 ? `${ageM}m ago` : `${Math.round(ageM/60)}h ago`) : '-';
    const ageStyle = (ageM !== null && ageM <= 15) ? 'color: var(--green); font-weight: 800;' : ((ageM !== null && ageM <= 45) ? 'color: var(--gold); font-weight: 800;' : 'color: var(--text-muted); font-size: 12px;');

    return `
      <tr>
        <td>
          <div style="font-weight: 800; color: #ffffff; font-size: 14px;">${formatNumber(l.unit)}</div>
          <div style="font-size: 11px; font-weight: 700; color: ${diffColor};">${diffStr}</div>
        </td>
        <td>
          <div style="color: #60a5fa; font-weight: 800;">${l.seller || 'Unknown'}</div>
          <div style="font-size: 11px; color: var(--text-muted);">${l.title || ''}</div>
        </td>
        <td>
          <span style="background: #11182c; border: 1px solid var(--border-color); padding: 3px 8px; border-radius: 6px; color: var(--gold); font-size: 12px; font-weight: 800;">
            Ch. ${l.channel}
          </span>
          <span style="color: var(--text-muted); margin-left: 6px; font-size: 12px;">${l.map || 'Free Market'}</span>
          ${l.pos ? `<div style="color: var(--text-muted); margin-top: 6px;">${roomSpotHtml(l.pos)}</div>` : ''}
        </td>
        <td style="${ageStyle}">${ageStr}</td>
      </tr>
    `;
  }).join('');
}

function renderModalData(data) {
  const detail = data.detail || {};
  const summary = data.summary || {};
  const deal = data.deal || null;

  // Icon
  const iconId = deal?.icon_id || summary.icon_id;
  const iconUrl = (deal && deal.icon_url) ? deal.icon_url : (detail.icon ? `https://meso.watch/${detail.icon}` : (iconId ? `https://maplestory.io/api/MCW/1/item/${iconId}/icon` : 'https://meso.watch/favicon.png'));
  document.getElementById('modalIcon').src = iconUrl;
  document.getElementById('modalDescIcon').src = iconUrl;

  // Tracker Link & Source Badge
  const src = data.source || (deal && deal.source) || 'meso.watch';
  const isMeso = (src === 'meso.watch' || src === 'meso');
  const isRetro = deal && deal.is_retroactive;
  const timingBadgeHtml = deal ? (isRetro 
    ? `<span class="badge badge-retro" style="margin-left: 8px;">🕰️ Retroactive Deal (${deal.first_seen_age_str || deal.seen_str})</span>`
    : `<span class="badge badge-fresh" style="margin-left: 8px;">⚡ Fresh Snipe (${deal.seen_str || '<1m ago'})</span>`) : '';

  const srcBadgeEl = document.getElementById('modalSourceBadge');
  if (srcBadgeEl) {
    srcBadgeEl.innerHTML = `<span class="badge ${isMeso ? 'badge-meso' : 'badge-maple'}">${isMeso ? '🟠 meso.watch' : '🔵 maplestory.watch'}</span>${timingBadgeHtml}`;
  }

  const trackerLink = document.getElementById('modalTrackerLink');
  if (trackerLink) {
    const srcUrl = (deal && deal.source_url) || (isMeso ? `https://meso.watch/?q=${encodeURIComponent(data.name)}` : `https://maplestory.watch/market?item=${encodeURIComponent(data.name)}`);
    trackerLink.href = srcUrl;
    trackerLink.className = `btn btn-source ${isMeso ? 'btn-source-meso' : 'btn-source-maple'}`;
    trackerLink.innerHTML = `${isMeso ? '🟠 Open on meso.watch ↗' : '🔵 Open on maple.watch ↗'}`;
  }

  // Arbitrage Banner
  const arbBanner = document.getElementById('modalArbBanner');
  if (deal) {
    arbBanner.style.display = 'flex';
    const retroCallout = isRetro ? `
      <div style="font-size: 11px; color: #c084fc; font-weight: 800; margin-bottom: 6px;">
        🕰️ Retroactive Sleeper Deal: Listed ${deal.first_seen_age_str || deal.seen_str} ago · Market typical price is now ${formatNumber(deal.typical_price)} mesos, creating an immediate +${formatNumber(deal.fast_net_profit)} meso profit!
      </div>
    ` : '';
    document.getElementById('modalArbText').innerHTML = `
      ${retroCallout}
      <div>
        Buy at <b style="color:var(--gold);">${formatNumber(deal.buy_price)}</b> → 
        Relist at <b style="color:#60a5fa;">${formatNumber(deal.fast_sell_price)}</b> (-3% fee: -${formatNumber(deal.fast_fee)}) → 
        Net Profit: <b style="color:var(--green);">+${formatNumber(deal.fast_net_profit)}</b> (+${deal.fast_net_margin_pct}% ROI)
      </div>
    `;
    const copyPayload = `/map ${deal.map_name} (Ch ${deal.channel}, Seller: ${deal.seller})`;
    const copyBtn = document.getElementById('modalCopyBtn');
    if (copyBtn) {
      const dealSpot = roomSpot(deal.pos);
      copyBtn.innerHTML = `📋 Copy: Ch ${deal.channel} ${deal.map_name} (${dealSpot ? dealSpot.text : deal.seller})`;
      copyBtn.onclick = () => copyToClipboard(copyPayload);
    }
  } else {
    arbBanner.style.display = 'none';
  }

  // Top Typical Range
  const typical = summary.typical || 0;
  const range = summary.range || [typical * 0.95, typical * 1.05];
  document.getElementById('modalTypicalPrice').innerText = `${formatMesoCompact(range[0])} – ${formatMesoCompact(range[1])}`;
  document.getElementById('modalMedianVal').innerText = formatNumber(typical);

  // 14 Days Sold Stats
  const totalUnits = summary.units || summary.sold || 0;
  const totalVolume = summary.volume || 0;
  document.getElementById('modalTotalSold').innerText = formatNumber(totalUnits);
  document.getElementById('modalVolumeSub').innerText = `${formatMesoCompact(totalVolume)} mesos spent · An NPC pays 1`;

  // Horizontal Price Ladder: Mathematically position Cheapest dot, typical fill, and bounds
  const rawListings = (detail.listings || []).filter(l => !l.soldOut && !l.closed);
  const lowest = summary.lowest || (rawListings.length > 0 ? Math.min(...rawListings.map(l => l.unit)) : typical);

  const minVal = Math.min(lowest, range[0]) * 0.88;
  const maxVal = Math.max(lowest, range[1]) * 1.15;
  const span = Math.max(1, maxVal - minVal);

  const cheapPct = Math.max(4, Math.min(96, ((lowest - minVal) / span) * 100));
  const typStartPct = Math.max(0, Math.min(100, ((range[0] - minVal) / span) * 100));
  const typEndPct = Math.max(0, Math.min(100, ((range[1] - minVal) / span) * 100));
  const typMidPct = (typStartPct + typEndPct) / 2;

  const pin = document.getElementById('ladderPin');
  const dot = document.getElementById('ladderDot');
  const fill = document.getElementById('ladderFill');
  const typMark = document.getElementById('ladderTypicalMark');

  if (pin) pin.style.left = `${cheapPct}%`;
  if (dot) dot.style.left = `${cheapPct}%`;
  if (fill) {
    fill.style.left = `${typStartPct}%`;
    fill.style.width = `${Math.max(4, typEndPct - typStartPct)}%`;
  }
  if (typMark) typMark.style.left = `${typMidPct}%`;

  document.getElementById('ladderCheapVal').innerText = formatNumber(lowest);
  document.getElementById('ladderLowBound').innerText = formatMesoCompact(minVal);
  document.getElementById('ladderHighBound').innerText = formatMesoCompact(maxVal);

  // Active Listings (Where to Buy): automatically sort by seen descending (freshest first)
  currentModalSortKey = 'seen';
  currentModalSortDesc = true;
  renderModalListingsTable();

  // Recent Sales Table (sorted by seen timestamp descending)
  const sales = (detail.sales || []).slice().sort((a, b) => (b.seen || 0) - (a.seen || 0));
  document.getElementById('modalSalesCount').innerText = sales.length;
  const salesTbody = document.getElementById('modalSalesTbody');
  salesTbody.innerHTML = sales.slice(0, 50).map(s => {
    const ageM = s.seen ? Math.round((Date.now() / 1000 - s.seen) / 60) : null;
    const ageStr = ageM !== null ? (ageM < 60 ? `${ageM}m ago` : `${Math.round(ageM/60)}h ago`) : '-';
    return `
      <tr>
        <td style="color: var(--gold); font-weight: 800;">${formatNumber(s.unit || s.price)}</td>
        <td style="color: #ffffff;">${s.seller || 'Unknown'}</td>
        <td style="color: var(--text-muted);">Ch. ${s.channel} · ${s.map || 'FM'}</td>
        <td style="color: var(--text-subtle); font-size: 12px;">${ageStr}</td>
      </tr>
    `;
  }).join('');

  // RENDER ECHARTS GRAPH (EXACT REPLICA OF MAPLESTORY.WATCH)
  renderECharts(detail.days || []);
}

function renderECharts(days) {
  const chartDom = document.getElementById('echartsModalContainer');
  if (!modalChartInstance) {
    modalChartInstance = echarts.init(chartDom);
    window.addEventListener('resize', () => modalChartInstance.resize());
  } else {
    modalChartInstance.clear();
  }

  if (!days || days.length === 0) {
    chartDom.innerHTML = '<div style="text-align:center; padding-top: 100px; color: var(--text-muted);">No historical price data available</div>';
    return;
  }

  // Format dates: epoch day * 86400 * 1000
  const dates = [];
  const askedMedians = [];
  const askedQ1 = [];
  const askedBandRange = [];
  const soldMedians = [];
  const soldQ1 = [];
  const soldBandRange = [];

  for (const d of days) {
    const dt = new Date(d.day * 86400 * 1000);
    const dateStr = dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
    dates.push(dateStr);

    // Asks
    if (d.asks) {
      const mid = d.asks.median || d.asks.avg || 0;
      const q1 = d.asks.q1 || mid;
      const q3 = d.asks.q3 || mid;
      askedMedians.push(Math.round(mid));
      askedQ1.push(Math.round(q1));
      askedBandRange.push(Math.max(0, Math.round(q3 - q1)));
    } else {
      askedMedians.push(null);
      askedQ1.push(null);
      askedBandRange.push(null);
    }

    // Sold
    if (d.sold) {
      const mid = d.sold.median || d.sold.avg || 0;
      const q1 = d.sold.q1 || mid;
      const q3 = d.sold.q3 || mid;
      soldMedians.push(Math.round(mid));
      soldQ1.push(Math.round(q1));
      soldBandRange.push(Math.max(0, Math.round(q3 - q1)));
    } else {
      soldMedians.push(null);
      soldQ1.push(null);
      soldBandRange.push(null);
    }
  }

  const option = {
    animationDuration: 400,
    grid: {
      left: 55,
      right: 20,
      top: 20,
      bottom: 25
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#232c48' } },
      axisTick: { show: false },
      axisLabel: {
        color: '#8fa3c7',
        fontSize: 11,
        fontFamily: 'Nunito, sans-serif',
        interval: Math.max(1, Math.floor(dates.length / 7))
      }
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: '#1a2238', width: 1 } },
      axisLabel: {
        color: '#8fa3c7',
        fontSize: 11,
        fontFamily: 'Nunito, sans-serif',
        formatter: (val) => formatMesoCompact(val)
      }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'line',
        lineStyle: { color: '#8fa3c7', opacity: 0.5, width: 1 }
      },
      backgroundColor: 'rgba(22, 29, 51, 0.95)',
      borderColor: '#435785',
      borderWidth: 1,
      padding: [10, 14],
      textStyle: { color: '#ffffff', fontSize: 12, fontWeight: 700, fontFamily: 'Nunito, sans-serif' },
      extraCssText: 'border-radius: 8px; box-shadow: 0 12px 30px rgba(0,0,0,0.6);',
      formatter: function(params) {
        let title = params[0]?.axisValue || '';
        let res = `<div style="font-size:13px; font-weight:800; margin-bottom:6px; color:#f6c042;">${title}</div>`;
        for (const p of params) {
          if (p.seriesName === 'Asked, median' && p.value !== null) {
            res += `<div style="display:flex; justify-content:space-between; gap:16px;">
                      <span style="color:#4a90e2;">● Asked, median:</span> <b>${formatNumber(p.value)}</b>
                    </div>`;
          }
          if (p.seriesName === 'Sold, median' && p.value !== null) {
            res += `<div style="display:flex; justify-content:space-between; gap:16px;">
                      <span style="color:#ca8416;">● Sold, median:</span> <b>${formatNumber(p.value)}</b>
                    </div>`;
          }
        }
        return res;
      }
    },
    series: [
      // Asked Middle Half Band (stack)
      {
        name: 'Asked Base',
        type: 'line',
        data: askedQ1,
        stack: 'asked_band',
        symbol: 'none',
        lineStyle: { opacity: 0 }
      },
      {
        name: 'Asked Middle Half',
        type: 'line',
        data: askedBandRange,
        stack: 'asked_band',
        symbol: 'none',
        lineStyle: { opacity: 0 },
        areaStyle: { color: 'rgba(74, 144, 226, 0.22)' }
      },
      // Sold Middle Half Band (stack)
      {
        name: 'Sold Base',
        type: 'line',
        data: soldQ1,
        stack: 'sold_band',
        symbol: 'none',
        lineStyle: { opacity: 0 }
      },
      {
        name: 'Sold Middle Half',
        type: 'line',
        data: soldBandRange,
        stack: 'sold_band',
        symbol: 'none',
        lineStyle: { opacity: 0 },
        areaStyle: { color: 'rgba(202, 132, 22, 0.22)' }
      },
      // Asked Median Line (Blue)
      {
        name: 'Asked, median',
        type: 'line',
        data: askedMedians,
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.5, color: '#4a90e2' },
        itemStyle: { color: '#4a90e2', borderColor: '#0c101c', borderWidth: 2 }
      },
      // Sold Median Line (Gold/Orange)
      {
        name: 'Sold, median',
        type: 'line',
        data: soldMedians,
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.5, color: '#ca8416' },
        itemStyle: { color: '#ca8416', borderColor: '#0c101c', borderWidth: 2 }
      }
    ]
  };

  modalChartInstance.setOption(option);
  setTimeout(() => modalChartInstance.resize(), 50);
}

function manualRefresh() {
  countdownSec = 30;
  fetchDeals();
}

setInterval(() => {
  countdownSec--;
  if (countdownSec <= 0) {
    countdownSec = 30;
    fetchDeals();
  }
  document.getElementById('countdown').innerText = `Refreshing in ${countdownSec}s`;
}, 1000);

fetchDeals();
</script>
</body>
</html>
"""


class DashboardHandler(BaseHTTPRequestHandler):
    engine: ScrollEngine = None
    source_caches: Dict[str, Dict[str, Any]] = {}
    scan_lock = threading.Lock()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
            return

        elif path == "/api/deals":
            query = urllib.parse.parse_qs(parsed.query)
            source_req = query.get("source", ["both"])[0]
            deal_type_req = query.get("deal_type", ["all"])[0]
            now = time.time()
            cache_key = f"{source_req}_{deal_type_req}"
            with self.scan_lock:
                cached = self.source_caches.get(cache_key)
                if not cached or (now - cached["time"] > 15):
                    try:
                        deals = self.engine.scan_scroll_deals(source=source_req, deal_type=deal_type_req)
                        self.source_caches[cache_key] = {"time": now, "deals": deals}
                    except Exception as e:
                        print(f"[Error] Scan failed for {source_req}: {e}")
                        deals = cached["deals"] if cached else []
                else:
                    deals = cached["deals"]

            payload = json.dumps({
                "timestamp": self.source_caches.get(cache_key, {}).get("time", now),
                "source": source_req,
                "deal_type": deal_type_req,
                "count": len(deals),
                "deals": deals
            }).encode("utf-8")

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(payload)
            return

        elif path == "/api/item":
            query = urllib.parse.parse_qs(parsed.query)
            name_list = query.get("name", [])
            source_list = query.get("source", [])
            item_source = source_list[0] if source_list else None
            if name_list:
                item_name = name_list[0]
                detail = self.engine.fetch_item_detail(item_name, source=item_source, logged_in=True)
                if detail:
                    summary = detail.get("summary")
                    if not summary:
                        try:
                            all_items = self.engine.fetch_market_items(source=item_source, logged_in=True).get("items", [])
                            summary = next((it for it in all_items if it.get("name") == item_name), {})
                        except Exception:
                            summary = {}

                    deal = self.engine.evaluate_deal(summary, detail, source=item_source) if summary else None

                    resp_data = {
                        "name": item_name,
                        "source": detail.get("source") or item_source or "meso.watch",
                        "detail": detail,
                        "summary": summary,
                        "deal": deal
                    }
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(json.dumps(resp_data).encode("utf-8"))
                    return

            self.send_response(404)
            self.end_headers()
            return

        elif path == "/api/config":
            payload = json.dumps(self.engine.config).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(payload)
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        # Silence HTTP access logs to keep terminal clean
        pass


def run_web_dashboard(port: int = 5050, engine: Optional[ScrollEngine] = None):
    """Starts the local web dashboard server."""
    if engine is None:
        engine = ScrollEngine()
    DashboardHandler.engine = engine

    server = HTTPServer(("127.0.0.1", port), DashboardHandler)
    print(f"\n🚀 MapleStory Scroll Deal Finder Dashboard is LIVE!")
    print(f"👉 Open in your browser: http://localhost:{port}\n")
    print("Press Ctrl+C to stop the web server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping web dashboard server...")
        server.server_close()
