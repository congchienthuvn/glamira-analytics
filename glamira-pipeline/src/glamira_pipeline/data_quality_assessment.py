import sys, itertools, ipaddress
import bson, pandas as pd

with open("data/sample.bson", "rb") as f:
    df = pd.DataFrame(bson.decode_file_iter(f))

print("== 1. Thời gian")
t = pd.to_datetime(df["time_stamp"], unit="s", utc=True)
print(t.min(), t.max(), "tương lai:", (t > pd.Timestamp.now(tz="UTC")).sum())

print("== 2. IP")
def is_public(x):
    try:
        return ipaddress.ip_address(x).is_global
    except ValueError:
        return False
ips = df["ip"].drop_duplicates()
print("unique:", len(ips), "không hợp lệ/private:", (~ips.map(is_public)).sum())

print("== 3. Giỏ hàng checkout_success")
co = df[df["collection"] == "checkout_success"]
print("đơn:", len(co), "order_id trùng:", co["order_id"].duplicated().sum())
items = co["cart_products"].explode().dropna()
cart = pd.json_normalize(items.tolist(), max_level=0)
print("các key:", list(cart.columns))
print(cart.head(3).to_dict("records"))
for col in ["price", "currency"]:
    if col in cart:
        s = cart[col].astype(str)
        if col == "price":
            s = s.str.replace(r"\d", "9", regex=True)  # gom theo định dạng
        print(s.value_counts().head(30))

print("== 4. Trùng lặp (200K record liên tiếp đầu file)")
with open(sys.argv[1], "rb") as f:
    block = pd.DataFrame(itertools.islice(bson.decode_file_iter(f), 200_000))
keys = ["device_id", "time_stamp", "collection", "current_url", "product_id"]
print("_id trùng:", block["_id"].astype(str).duplicated().sum())
print("event trùng:", block.duplicated(subset=keys).sum())