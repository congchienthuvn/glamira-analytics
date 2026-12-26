import os
import subprocess
from getpass import getpass
from pathlib import Path
from pymongo import MongoClient

EXPECTED = int(os.getenv("EXPECTED_COUNT", "41432473"))
ALLOW_PARTIAL = os.getenv("ALLOW_PARTIAL", "0") == "1"
SOURCE = Path.home() / "data" / "summary.bson.gz"

print("Nhập mật khẩu cho mongorestore:")
proc = subprocess.run(
    [
        "mongorestore",
        "--gzip",
        "--drop",
        "--username=cong",
        "--authenticationDatabase=admin",
        "--db=countly", "--collection=summary",
        str(SOURCE),
    ],
    check=False,
)
if proc.returncode != 0:
    print(f"Cảnh báo: mongorestore exit code={proc.returncode} (kiểm tra lại nếu file .gz bị EOF)")

client = MongoClient(
    "localhost",
    27017,
    username="cong",
    password=getpass("Nhập lại mật khẩu: "),
    authSource="admin",
)
col = client.countly.summary

count = col.count_documents({})
print(f"count={count:,} expected={EXPECTED:,}")
if not ALLOW_PARTIAL:
    assert count == EXPECTED, "Số record không khớp"

col.create_index("collection")
col.create_index("product_id")
print(sorted(col.distinct("collection")))
print(list(col.index_information()))