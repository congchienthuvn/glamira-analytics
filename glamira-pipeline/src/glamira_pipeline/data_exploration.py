import bson, pandas as pd

with open("data/sample.bson", "rb") as f:
    df = pd.DataFrame(bson.decode_file_iter(f))

print(df.shape, list(df.columns), sep="\n")
print(df["collection"].value_counts())
nulls = df.isna() | df.eq("")
print((nulls.groupby(df["collection"]).mean() * 100).round(1).T.to_string())
print(df["time_stamp"].min(), df["time_stamp"].max())