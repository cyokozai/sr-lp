"""Named Binary Tag (Java Edition, big endian) writer and reader, standard library only.

Tag types map to Python values:
  Byte/Short/Int/Long/Float/Double -> the int/float subclasses below
  String -> str, Compound -> dict, List -> list, IntArray -> IntArray
A bare Python int or float is rejected so every number states its tag type.
"""

import gzip
import io
import struct

END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTE_ARRAY, STRING, LIST, COMPOUND, INT_ARRAY, LONG_ARRAY = range(13)


class Byte(int):
    pass


class Short(int):
    pass


class Int(int):
    pass


class Long(int):
    pass


class Float(float):
    pass


class Double(float):
    pass


class IntArray(list):
    pass


String = str

_SCALARS = {
    Byte: (BYTE, ">b"),
    Short: (SHORT, ">h"),
    Int: (INT, ">i"),
    Long: (LONG, ">q"),
    Float: (FLOAT, ">f"),
    Double: (DOUBLE, ">d"),
}
_BY_ID = {tag_id: (cls, fmt) for cls, (tag_id, fmt) in _SCALARS.items()}


def _tag_id(value):
    for cls, (tag_id, _) in _SCALARS.items():
        if type(value) is cls:
            return tag_id
    if isinstance(value, str):
        return STRING
    if isinstance(value, dict):
        return COMPOUND
    if isinstance(value, IntArray):
        return INT_ARRAY
    if isinstance(value, list):
        return LIST
    raise TypeError(f"no NBT tag type for {type(value).__name__}: {value!r}")


def _write_string(out, s):
    data = s.encode("utf-8")
    out.write(struct.pack(">H", len(data)))
    out.write(data)


def _write_payload(out, tag_id, value):
    if tag_id in _BY_ID:
        out.write(struct.pack(_BY_ID[tag_id][1], value))
    elif tag_id == STRING:
        _write_string(out, value)
    elif tag_id == COMPOUND:
        for key, item in value.items():
            item_id = _tag_id(item)
            out.write(bytes([item_id]))
            _write_string(out, key)
            _write_payload(out, item_id, item)
        out.write(bytes([END]))
    elif tag_id == LIST:
        elem_id = _tag_id(value[0]) if value else END
        for item in value:
            if _tag_id(item) != elem_id:
                raise TypeError("NBT list elements must share one tag type")
        out.write(bytes([elem_id]))
        out.write(struct.pack(">i", len(value)))
        for item in value:
            _write_payload(out, elem_id, item)
    elif tag_id == INT_ARRAY:
        out.write(struct.pack(">i", len(value)))
        for item in value:
            out.write(struct.pack(">i", item))
    else:
        raise TypeError(f"unsupported tag id {tag_id}")


def dumps(root, name=""):
    """Encode a root compound to uncompressed NBT bytes."""
    if not isinstance(root, dict):
        raise TypeError("NBT root must be a compound (dict)")
    out = io.BytesIO()
    out.write(bytes([COMPOUND]))
    _write_string(out, name)
    _write_payload(out, COMPOUND, root)
    return out.getvalue()


def _read_string(buf):
    (length,) = struct.unpack(">H", buf.read(2))
    return buf.read(length).decode("utf-8")


def _read_payload(buf, tag_id):
    if tag_id in _BY_ID:
        cls, fmt = _BY_ID[tag_id]
        (v,) = struct.unpack(fmt, buf.read(struct.calcsize(fmt)))
        return cls(v)
    if tag_id == STRING:
        return _read_string(buf)
    if tag_id == COMPOUND:
        result = {}
        while True:
            item_id = buf.read(1)[0]
            if item_id == END:
                return result
            key = _read_string(buf)
            result[key] = _read_payload(buf, item_id)
    if tag_id == LIST:
        elem_id = buf.read(1)[0]
        (length,) = struct.unpack(">i", buf.read(4))
        return [_read_payload(buf, elem_id) for _ in range(length)]
    if tag_id == INT_ARRAY:
        (length,) = struct.unpack(">i", buf.read(4))
        return IntArray(struct.unpack(f">{length}i", buf.read(4 * length)))
    raise ValueError(f"unsupported tag id {tag_id}")


def loads(data):
    """Decode uncompressed NBT bytes whose root is a compound."""
    buf = io.BytesIO(data)
    if buf.read(1)[0] != COMPOUND:
        raise ValueError("NBT root is not a compound")
    _read_string(buf)
    return _read_payload(buf, COMPOUND)


def write_gzip(path, root):
    # mtime=0 keeps the output byte-identical across runs
    with open(path, "wb") as f:
        f.write(gzip.compress(dumps(root), mtime=0))


def read_gzip(path):
    with open(path, "rb") as f:
        return loads(gzip.decompress(f.read()))
