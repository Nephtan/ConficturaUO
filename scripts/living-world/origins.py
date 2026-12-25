"""Read only disposable item/mobile indices. No native account data, no retained object keys."""
import struct


def type_name(lab, stream):
    size = 0
    for shift in range(0, 35, 7):
        b, = stream.read(1)
        size |= (b & 127) << shift
        if not b & 128:
            lab.require(0 < size < 4096, "Invalid type length")
            value = stream.read(size)
            lab.require(size == len(value), "Incomplete type")
            return value.decode("utf-8")
    raise ValueError("Type format")


def snapshot(lab, folder):
    # Preserve metadata, not a second archive or copies of native object payloads.
    for name in ("Items", "Mobiles"):
        src = lab.safe(lab.stage / "Saves" / name / name)
        dst = lab.safe(folder / name)
        size = lab.safe(src.with_suffix(".bin")).stat().st_size
        lab.atomic(dst.with_suffix(".size"), str(size).encode())
        for ext in (".idx", ".tdb"):
            lab.atomic(dst.with_suffix(ext), lab.safe(src.with_suffix(ext)).read_bytes())


def check(lab, folder, image):
    result = {}
    seen = bytearray(image.items + image.mobiles)
    for name, count in (("Items", image.items), ("Mobiles", image.mobiles)):
        root = lab.safe(folder / name)
        size = int(lab.safe(root.with_suffix(".size")).read_text())
        with lab.safe(root.with_suffix(".tdb")).open("rb") as types:
            n, = struct.unpack("<i", types.read(4))
            lab.require(0 < n < 1000000, "Type count")
            names = [type_name(lab, types) for _ in range(n)]
        data = lab.safe(root.with_suffix(".idx")).read_bytes()
        total, = struct.unpack_from("<i", data)
        lab.require(total == count and len(data) >= 4+20*total, "Index count")
        used, lengths = set(), 0
        for kind, serial, offset, length in struct.iter_unpack("<iiqi", memoryview(data)[4:4+20*total]):
            i = image.where.get(serial, -1)
            lab.require(0 <= kind < n and 0 <= offset <= size and 0 <= length <= size-offset and i >= 2 and
                        not seen[(i-2)//10] and (i >= image.start) == (name == "Items") and
                        image.kind(i) == names[kind], "Object index mismatch")
            seen[(i-2)//10] = 1
            used.add(kind)
            lengths += length
        result[name] = dict(records=count, types=n, used=len(used), bytes=size, indexedBytes=lengths,
                            indexSlack=len(data)-4-20*total)
    lab.require(all(seen), "Unindexed entities")
    return result
