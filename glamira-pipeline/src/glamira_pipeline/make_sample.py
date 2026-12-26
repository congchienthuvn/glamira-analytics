import struct, sys

total = kept = 0
with open(sys.argv[1], "rb") as src, open("data/sample.bson", "wb") as out:
    while head := src.read(4):
        size = struct.unpack("<i", head)[0]
        if total % 400 == 0:
            out.write(head + src.read(size - 4))
            kept += 1
        else:
            src.seek(size - 4, 1)
        total += 1
print(f"total={total:,} sample={kept:,}")