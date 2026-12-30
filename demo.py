"""Preview gluelog with synthetic data only. Run with python demo.py."""
import csv
import tempfile
import webbrowser
from pathlib import Path

import report


def preview():
    folder = Path(tempfile.mkdtemp(prefix="gluelog-demo-"))
    page = folder / "demo.html"
    sample = folder / "sample.csv"
    routes = [
        ("Edge", "Excel", "文字", 8),
        ("Excel", "Teams", "圖片", 5),
        ("Teams", "Edge", "文字", 3),
        ("Excel", "Edge", "文字", 2),
        ("Explorer", "Teams", "檔案", 1),
    ]
    with sample.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(report.COLUMNS)
        for day in range(1, 8):
            for hour, (src, dst, kind, count) in enumerate(routes, 9):
                for minute in range(count):
                    stamp = f"2026-06-{day:02} {hour:02}:{minute:02}:00"
                    writer.writerow([stamp, src, dst, kind])
    report.build(sample, page)
    sample.unlink()
    return page


if __name__ == "__main__":
    result = preview()
    print(result)
    webbrowser.open(result.as_uri())
