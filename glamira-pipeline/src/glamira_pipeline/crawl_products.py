import json, random, re, sys, time
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit
import requests
from bs4 import BeautifulSoup
from pymongo import MongoClient

db = MongoClient("localhost", 27017, username="cong",
                 password=getpass(), authSource="admin").countly
db.products.create_index("product_id", unique=True)
http = requests.Session()
http.headers["User-Agent"] = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")

def candidates(urls):
    clean = [u.split("?")[0] for u in urls]
    english = ["https://www.glamira.co.uk" + urlsplit(u).path for u in clean]
    return list(dict.fromkeys(english + clean))[:4]

def parse(html):
    m = re.search(r"var\s+react_data\s*=\s*", html)
    if m:
        d, _ = json.JSONDecoder().raw_decode(html, m.end())
        return {"page_product_id": str(d.get("product_id")),
                "product_name": d.get("name"), "category": d.get("category_name"),
                "sku": d.get("sku"), "price": d.get("price")}
    h1 = BeautifulSoup(html, "html.parser").select_one("h1")
    return {"product_name": h1.get_text(strip=True)} if h1 else {}

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
done = set(db.products.distinct("product_id", {"status": "ok"}))
todo = [d for d in db.product_urls.find().sort("_id") if d["_id"] not in done]
blocked = 0

for i, doc in enumerate(todo[:limit or None], 1):
    pid = doc["_id"]
    row = {"product_id": pid, "status": "failed", "errors": []}
    for url in candidates(doc["urls"]):
        time.sleep(random.uniform(1.5, 4.2))
        try:
            r = http.get(url, timeout=20)
            if r.status_code in (403, 429):
                blocked += 1
                row["errors"].append(f"{r.status_code} {url}")
                time.sleep(60)
                break
            r.raise_for_status()
            blocked = 0
            sample = Path.home() / "data/sample_product.html"
            if not sample.exists():
                sample.write_text(r.text)
            data = parse(r.text)
            if data.get("page_product_id", pid) != pid:
                row["errors"].append(f"sai product_id {url}")
            elif data.get("product_name"):
                row.update(data, source_url=url,
                           status="ok" if data.get("category") else "no_category")
                break
            else:
                row["errors"].append(f"không parse được {url}")
        except Exception as e:
            row["errors"].append(f"{type(e).__name__} {url}")
    row["crawled_at"] = datetime.now(timezone.utc)
    db.products.replace_one({"product_id": pid}, row, upsert=True)
    print(i, pid, row["status"], row.get("product_name"), "|", row.get("category"))
    if blocked >= 5:
        sys.exit("Bị chặn 5 lần liên tiếp, dừng lại.")