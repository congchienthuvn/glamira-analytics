import csv
from getpass import getpass
from pathlib import Path
import IP2Location
from pymongo import MongoClient

db = MongoClient("localhost", 27017, username="cong",
                 password=getpass(), authSource="admin").countly
geo = IP2Location.IP2Location(str(Path.home() / "data/IP-COUNTRY-REGION-CITY.BIN"))

db.ip_locations.drop()
total = found = 0
batch = []
cursor = db.summary.aggregate(
    [{"$group": {"_id": "$ip", "events": {"$sum": 1}}}], allowDiskUse=True)

with open(Path.home() / "data/ip_locations.csv", "w", newline="") as f:
    fields = ["ip", "country_code", "country_name", "region", "city"]
    writer = csv.DictWriter(f, fields)
    writer.writeheader()
    for doc in cursor:
        total += doc["events"]
        try:
            r = geo.get_all(doc["_id"])
            ok = len(r.country_short) == 2
        except Exception:
            ok = False
        if ok:
            found += doc["events"]
        row = dict(zip(fields, [doc["_id"]] + (
            [r.country_short, r.country_long, r.region, r.city] if ok else [None] * 4)))
        writer.writerow(row)
        batch.append(row)
        if len(batch) == 10_000:
            db.ip_locations.insert_many(batch)
            batch = []
if batch:
    db.ip_locations.insert_many(batch)

db.ip_locations.create_index("ip", unique=True)
print(f"IP unique: {db.ip_locations.count_documents({}):,}")
print(f"coverage theo event: {found / total:.2%}")