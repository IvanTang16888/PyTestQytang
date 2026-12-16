import re

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook

URL = "https://vip.qytang.com/evolution/"
XLSX = "进化论2026.xlsx"
YEAR = "2026"
TITLE_RE = re.compile(r"(\d{4})\s*第\s*(\d+)\s*期：(.+)")


def fetch_rows():
    """回傳 [(期号, 主题, 录像条数), ...]，只取 2026 年"""
    r = requests.get(URL, timeout=20)
    r.raise_for_status()                      # 不是 200 就直接報錯

    soup = BeautifulSoup(r.text, "html.parser")
    rows = []
    for card in soup.select("article[data-catalog-course]"):
        m = TITLE_RE.search(card.h3.get_text(strip=True))
        if not m or m.group(1) != YEAR:       # 只留 2026 年
            continue
        no = int(m.group(2))
        topic = m.group(3).strip()
        videos = int(card.select_one(".public-course-table-facts b").get_text(strip=True))
        rows.append((no, topic, videos))      # 三個值都來自同一張 card
    return rows



def write_xlsx(rows):
    wb = Workbook()
    ws = wb.active
    ws.title = YEAR                          # 工作表名稱 = 2026
    ws.append(["期号", "主题", "录像条数"])     # 第 1 行表頭
    for row in rows:
        ws.append(row)                       # 每期一行
    wb.save(XLSX)


def main():
    rows = fetch_rows()
    rows.sort(key=lambda row: row[0])        # 依期號（整數）由小到大
    write_xlsx(rows)
    total = sum(row[2] for row in rows)
    print(f"{len(rows)} 期，{total} 条录像")


if __name__ == "__main__":
    main()
