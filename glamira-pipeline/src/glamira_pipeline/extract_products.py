import csv
from getpass import getpass
from pathlib import Path
from pymongo import MongoClient

db = MongoClient("localhost", 27017, username="cong",
                 password=getpass(), authSource="admin").countly

CURRENT = ["view_product_detail", "select_product_option",
           "select_product_option_quality", "add_to_cart_action",
           "product_detail_recommendation_visible",
           "product_detail_recommendation_noticed",
           "back_to_product_action", "view_all_recommend"]
REFERRER = "product_view_all_recommend_clicked"

db.summary.aggregate([
    {"$match": {"collection": {"$in": CURRENT + [REFERRER]}}},
    {"$project": {
        "pid": {"$cond": [{"$eq": [{"$ifNull": ["$product_id", ""]}, ""]},
                          "$viewing_product_id", "$product_id"]},
        "url": {"$cond": [{"$eq": ["$collection", REFERRER]},
                          "$referrer_url", "$current_url"]}}},
    {"$match": {"pid": {"$nin": [None, ""]}, "url": {"$regex": "^http"}}},
    {"$group": {"_id": {"pid": {"$toString": "$pid"}, "url": "$url"}}},
    {"$out": "product_url_pairs"},
], allowDiskUse=True)

db.product_url_pairs.aggregate([
    {"$set": {"has_query": {"$gte": [{"$indexOfCP": ["$_id.url", "?"]}, 0]}}},
    {"$sort": {"has_query": 1, "_id.url": 1}},
    {"$group": {"_id": "$_id.pid",
                "urls": {"$firstN": {"input": "$_id.url", "n": 5}}}},
    {"$out": "product_urls"},
], allowDiskUse=True)

print(f"cặp (product_id, url) unique: {db.product_url_pairs.count_documents({}):,}")
print(f"product_id unique: {db.product_urls.count_documents({}):,}")

with open(Path.home() / "data/product_urls.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["product_id", "urls"])
    for d in db.product_urls.find():
        w.writerow([d["_id"], "|".join(d["urls"])])