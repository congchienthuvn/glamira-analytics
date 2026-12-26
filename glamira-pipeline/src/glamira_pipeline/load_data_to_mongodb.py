import subprocess
from getpass import getpass
from pathlib import Path
from pymongo import MongoClient

EXPECTED = 41_432_473
SOURCE = Path.home() / "data" / "summary.bson.gz"

print("Nhập mật khẩu cho mongorestore:")
subprocess.run(["mongorestore", "--gzip", "--drop",
                "--username=cong", "--authenticationDatabase=admin",
                "--db=countly", "--collection=summary", str(SOURCE)], check=True)

client = MongoClient("localhost", 27017, username="cong",
                     password=getpass("Nhập lại mật khẩu: "), authSource="admin")
col = client.countly.summary

count = col.count_documents({})
print(f"count={count:,} expected={EXPECTED:,}")
assert count == EXPECTED, "Số record không khớp"

col.create_index("collection")
col.create_index("product_id")
print(sorted(col.distinct("collection")))
print(list(col.index_information()))