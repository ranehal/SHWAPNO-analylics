# Shwapno Analytics — Grocery Price Intelligence System

Shwapno supermarket scraper, multi-day price history aggregator, and static web dashboard.

---

<!-- launch -->
## 🎬 Launch film

<p align="center">
  <a href="https://ranehal.github.io/SHWAPNO-analylics/launch.mp4"><img src=".github/media/launch.gif" width="100%" alt="Shwapno Price Monitor launch film, silent preview. Select it to open the full film with sound."></a>
</p>

<p align="center">
  <b><a href="https://ranehal.github.io/SHWAPNO-analylics/">Open the live dashboard</a></b> ·
  <a href="https://ranehal.github.io/SHWAPNO-analylics/launch.mp4">Watch the full film with sound</a> (1080p, 21 s) ·
  <a href=".github/media/SPEC.md">Read the film spec</a>
</p>

One take. A till prints a receipt from the first frame until it is torn off.

## 🌐 The dashboard

<table>
  <tr>
    <td width="76%"><a href="https://ranehal.github.io/SHWAPNO-analylics/"><img src=".github/media/launch-desktop.jpg" alt="Shwapno Price Monitor on a desktop screen"></a></td>
    <td width="24%"><a href="https://ranehal.github.io/SHWAPNO-analylics/"><img src=".github/media/launch-phone.jpg" alt="Shwapno Price Monitor on a phone"></a></td>
  </tr>
</table>

Till red and receipt paper, with perforated product cards. It adapts to desktop, tablet and phone.

In the data behind the film (31 July 2026 to 26 December 2026): **5,548** products, **1,474** with a price that moved, **332** at a real low. A price counts as a low only if it has been at least 3% and ৳1 higher before.

---

## 🛠️ Features & Architecture

- **Automated Price Tracking**: Scrapes live catalog prices and logs historical deltas.
- **Fast Interactive UI**: Clean, responsive frontend with search, filters, and movers panels.
- **Automated GitHub Pipeline**: Continuous scraping and daily snapshot deployments via GitHub Actions & Kaggle orchestrator.

## ⚡ Local Run Instructions

```bash
# Run the scraper entry point
python scraper.py

# Serve dashboard locally
python -m http.server 8000
```
