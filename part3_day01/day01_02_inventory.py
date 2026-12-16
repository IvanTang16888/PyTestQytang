import requests
import urllib3
from bs4 import BeautifulSoup
from ntc_templates.parse import parse_output

URL = "https://10.1.1.1/level/15/exec/-/show/inventory/CR"
AUTH = ("admin", "Cisc0123")

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)  # 自簽憑證，不顯示警告


def get_inventory_text():
    """請求命令頁，回傳 show inventory 的純文字回顯"""
    r = requests.get(URL, auth=AUTH, verify=False, timeout=30)
    r.raise_for_status()                                  # 不是 200 就報錯

    soup = BeautifulSoup(r.text, "html.parser")
    pre = soup.find_all("pre")[1]                         # 內層 PRE = 命令回顯
    text = pre.get_text()                                 # 去掉 HTML 標籤，&#34; 還原成 "
    return text.split("command completed.")[0]            # 切掉結尾那行


def main():
    items = parse_output(platform="cisco_ios", command="show inventory",
                         data=get_inventory_text())
    print(f"{'NAME':<20}{'PID':<15}{'SN'}")
    for item in items:
        print(f"{item['name']:<20}{item['pid']:<15}{item['sn'] or '—'}")


if __name__ == "__main__":
    main()
