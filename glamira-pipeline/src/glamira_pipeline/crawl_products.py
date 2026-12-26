import asyncio, csv, json, os, random, re, sys, zlib
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from pymongo import AsyncMongoClient

WORKERS = 2
BATCH = 500
RETRY_ROUNDS = 2
SITES = ["https://www.glamira.com", "https://www.glamira.co.uk"]
PRODUCT_PATH = "/catalog/product/view/id/{}"
OPTIONS_URL = SITES[0] + "/productcustomizer/reactdata/index/id/{}/?currency=USD"
stop = asyncio.Event()
blocked = 0


def json_after(text, pattern):
    m = re.search(pattern, text)
    return json.JSONDecoder().raw_decode(text, m.end())[0] if m else None


def parse(html):
    event = json_after(html, r'window\.dataLayer\.push\((?=\{"event":"productPage")')
    if not event:
        return {}
    p = event["product"]
    rating = json_after(html, r'"aggregateRating"\s*:\s*') or {}
    scope = "product" if rating else None
    stars = rating.get("ratingValue")
    reviews = rating.get("reviewCount")
    if not rating:
        avg = re.search(r'class="rating-average">[^<]*<span>([\d.]+)', html)
        count = re.search(r'class="rating-count">[^<]*<span>(\d+)', html)
        if avg and count:
            scope, stars, reviews = "all_glamira", float(avg[1]), int(count[1])
    texts = [json.loads(t) for t in
             re.findall(r'"description"\s*:\s*("(?:[^"\\]|\\.)*")', html)]
    return {"page_product_id": p["id"].split("_")[0],
            "product_name": p.get("name"), "category": p.get("category"),
            "category_path": p.get("path"),
            "description": max(texts, key=len, default=None),
            "rating": stars, "reviews": reviews, "rating_scope": scope}


def joined(values, sep="/"):
    return sep.join(dict.fromkeys(str(v).strip() for v in values if v not in (None, "")))


def summarize(data):
    price = data["product_price"]
    options = data.get("options") or []
    values = [v for o in options for v in o.get("values") or []]
    stones = [v for v in values if v.get("stone_group")]
    group = lambda g: joined(v["title"] for v in stones if v["stone_group"] == g)
    qualities = []
    for v in stones:
        q = v.get("stone_quality") or []
        qualities += [x.get("label") for x in (q.values() if isinstance(q, dict) else q)]
    return {
        "product_name": data.get("name"),
        "price": f'{float(price["full_price"]):.2f} {price["currencyCode"]}',
        "gold_weight": data.get("gold_weight"),
        "details": {a["label"]: a["value"] for a in data["attributes"].values()
                    if a.get("label") and isinstance(a.get("value"), str)
                    and a.get("code") != "product_dimension"},
        "color": joined(c for v in values for c in (v.get("colour") or "").split("_")),
        "metal": joined(v.get("metal") for v in values),
        "diamond": group("diamond"),
        "precious_stone": group("precious_stone"),
        "semi_precious_stone": group("semi_precious"),
        "synthetic_zirconia": group("zirconia"),
        "moissanite": group("moissanite"),
        "quality": joined(qualities),
        "ring_size": joined((s["size"] for v in values
                             for s in v.get("ringsize_values") or [] if s["value"]), ", "),
    }


REASONS = {403: "bị từ chối truy cập", 404: "không tìm thấy trang",
           429: "gửi quá nhiều request", 500: "máy chủ lỗi",
           502: "máy chủ lỗi", 503: "máy chủ tạm ngưng hoặc đang chặn"}


def describe(e):
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        return f"HTTP {code}: {REASONS.get(code, 'lỗi HTTP')}"
    if isinstance(e, httpx.TimeoutException):
        return "quá thời gian chờ"
    if isinstance(e, httpx.TransportError):
        return f"lỗi mạng ({type(e).__name__})"
    if isinstance(e, json.JSONDecodeError):
        return "dữ liệu trả về không phải JSON"
    return f"{type(e).__name__}: {e}"


async def get(http, url):
    global blocked
    await asyncio.sleep(random.uniform(1.5, 4.2))
    if stop.is_set():
        return None
    r = await http.get(url, headers={"User-Agent": "glamira-course-project/0.1"})
    if r.status_code in (403, 429):
        blocked += 1
        if blocked >= 5:
            stop.set()
        await asyncio.sleep(60)
    elif r.is_success:
        blocked = 0
    r.raise_for_status()
    return r


def product_urls(pid):
    return [f"{site}{PRODUCT_PATH.format(pid)}" for site in SITES]


async def crawl(db, http, doc):
    pid = doc["_id"]
    row = {"product_id": pid, "status": "failed", "errors": []}
    page = {}
    for url in product_urls(pid):
        try:
            r = await get(http, url)
            if r is None:
                return
            data = parse(r.text)
            if data.pop("page_product_id", None) == pid:
                page = {**data, "source_url": url}
                break
            row["errors"].append(f"trang | không đúng sản phẩm hoặc không đọc được | {url}")
        except Exception as e:
            row["errors"].append(f"trang | {describe(e)} | {url}")

    try:
        r = await get(http, OPTIONS_URL.format(pid))
        if r is None:
            return
        row.update(page)
        row.update(summarize(r.json()))
        await db.product_options.replace_one(
            {"product_id": pid},
            {"product_id": pid, "raw_zlib": zlib.compress(r.content)}, upsert=True)
        if page:
            row["status"] = "ok"
            del row["errors"]
    except Exception as e:
        row.update(page)
        row["errors"].append(f"options | {describe(e)} | {OPTIONS_URL.format(pid)}")

    if row["status"] != "ok":
        print(f"\n{pid} THẤT BẠI", *row["errors"], sep="\n  - ", flush=True)
        if await db.products.find_one({"product_id": pid, "status": "ok"}):
            return
    await db.products.replace_one({"product_id": pid}, row, upsert=True)
    print(pid, row["status"], row.get("product_name"), "|", row.get("price"), flush=True)


async def worker(queue, db, http):
    while not queue.empty() and not stop.is_set():
        doc = queue.get_nowait()
        try:
            await crawl(db, http, doc)
        except Exception as e:
            print(f"LỖI {doc['_id']}: {type(e).__name__}: {e}", flush=True)


async def export_csv(db):
    rows = [p async for p in db.products.find({}, {"_id": 0})]
    fields = list(dict.fromkeys(k for p in rows for k in p))
    with open(Path.home() / "data/products.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        for p in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False)
                             if isinstance(v, (dict, list)) else v for k, v in p.items()})


async def export_failed(db):
    with open(Path.home() / "data/failed_products.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["product_id", "errors"])
        async for p in db.products.find({"status": "failed"}):
            writer.writerow([p["product_id"], " | ".join(p.get("errors", []))])


async def main(limit):
    client = AsyncMongoClient("localhost", int(os.getenv("MONGO_PORT", "27017")),
                              username="cong", password=getpass(), authSource="admin")
    db = client.countly
    for name in ("products", "product_options"):
        await db[name].create_index("product_id", unique=True)
    done = set(await db.products.distinct("product_id", {"status": "ok", "description": {"$exists": True}}))
    todo = [d async for d in db.product_urls.find().sort("_id") if d["_id"] not in done]
    todo = todo[:limit]
    print(f"đã xong {len(done):,}, lần này crawl {len(todo):,}", flush=True)
    (Path.home() / "data").mkdir(exist_ok=True)
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as http:
        async def run(docs, label):
            for start in range(0, len(docs), BATCH):
                queue = asyncio.Queue()
                for d in docs[start:start + BATCH]:
                    queue.put_nowait(d)
                await asyncio.gather(*(worker(queue, db, http) for _ in range(WORKERS)))
                await export_csv(db)
                if stop.is_set():
                    return
                print(f"== {label}: {min(start + BATCH, len(docs)):,}/{len(docs):,} ==",
                      flush=True)
                await asyncio.sleep(3)

        await run(todo, "crawl")
        for n in range(1, RETRY_ROUNDS + 1):
            ok = set(await db.products.distinct("product_id", {"status": "ok"}))
            retry = [d for d in todo if d["_id"] not in ok]
            if not retry or stop.is_set():
                break
            print(f"Crawl lại lần {n}: {len(retry):,} sản phẩm", flush=True)
            await asyncio.sleep(60)
            await run(retry, f"retry {n}")

    await export_failed(db)
    await client.close()
    if stop.is_set():
        sys.exit("Bị chặn 5 lần, đã dừng.")


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else None))