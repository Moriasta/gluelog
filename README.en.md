# gluelog: copy-paste route recorder

[中文](README.md) | English

Records where you copy from and where you paste to, in the background. After a week, the ranking shows which route is most worth automating.

## Preview the report

With Python 3.9 or later, run `python demo.py` from the project folder. Your browser opens a ranking based on seven days of synthetic data. The demo never monitors the clipboard or accesses your `routes.csv`. It prints the path to the HTML report in your system’s temporary folder.

## Usage

Requires Windows 10 or 11 and Python 3.9 or later. If Python is missing, `start.bat` tells you how to install it. The menu and the report are in Traditional Chinese.

1. Double-click `start.bat`.
2. An icon with two blue squares appears in the system tray (it may be hidden behind "^"). Click it to open the menu:

| Menu item | What it does |
|---|---|
| 看排行榜 | Show the ranking |
| 暫停記錄 | Pause recording |
| 開機自動啟動 | Start with Windows |
| 結束 | Quit |

If you move this folder, turn 開機自動啟動 off and on again.

## What it records, and what it doesn't

- It records the time, the name of the app or site, and the type (text, image or file). Everything stays in `routes.csv` in the same folder, and nothing is sent online.
- It doesn't record what you copied, window titles or URLs. Any site not listed in `SITES` is logged as 其他網頁 ("other pages").
- It skips copies that a password manager marks as confidential.

## Reading the ranking

Each time you select 看排行榜, gluelog rebuilds `report.html` from `routes.csv`. The ranking excludes entries with identical source and destination names. A → B and B → A count as separate routes.

The chart shows the top 12 routes. Expand 全部 N 條路線 below it to see the full table. The daily average (一天平均) divides each route’s count by the number of days with any recorded activity. For example, if you recorded activity on three days and used a route six times on just one of them, its daily average is two.

## Known limits

- Only Ctrl+V and Shift+Insert are counted. Pasting from the right-click menu isn't detected.
- Pasting into an app that runs as administrator isn't detected.
- Some sites don't put their name in the tab title. Those tabs are logged as 其他網頁 until you copy something from them once.
- It hasn't been tested with anti-cheat software. To be safe, quit it from the menu before playing online games that use anti-cheat.

## For whoever maintains this next (human or AI)

- `gluelog.pyw` handles Windows events and the tray icon, and writes the log. It uses only the standard library.
- `report.py` turns `routes.csv` into `report.html`.
- To recognize another site, add a line to `SITES`. To change how an app is named, edit `APPS`.
- A cross-app clipboard project can reuse `on_copy`, `copied_site` and `place`.
- Errors are written to `error.log`.

