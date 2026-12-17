import requests

URL = "https://fastapihomework.qytang.com:18443/api/system/usage"
CA = "tls/ca.cer"


def main():
    r = requests.get(URL, verify=CA, timeout=10)
    r.raise_for_status()
    data = r.json()
    print(f"HTTP {r.status_code}  CPU {data['cpu_percent']}%  内存 {data['memory_percent']}%")


if __name__ == "__main__":
    main()
