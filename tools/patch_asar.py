#!/usr/bin/env python3
"""Surgically patch lib/gui/models/app-config.js inside the ORIGINAL
app.asar: replace the dead catalog base URL, rebuild header offsets,
keep every other byte (incl. unpacked flags) untouched."""
import json
import struct
import sys

SRC = sys.argv[1]
DST = sys.argv[2]
TARGET = ("lib", "gui", "models", "app-config.js")
OLD1 = b"http://files.pine64.org/sw/pine64_installer/json/mirrors.json"
OLD2 = b"http://files.pine64.org/sw/pine64_installer/json"
NEW = b"https://allonmymind.github.io/PINE64-Installer/json"

raw = open(SRC, "rb").read()
sz1, pickle_size = struct.unpack_from("<II", raw, 0)
assert sz1 == 4
json_len = struct.unpack_from("<I", raw, 12)[0]
header = json.loads(raw[16:16 + json_len])
data_start = 8 + pickle_size

# locate target file node
node = header
for part in TARGET:
    node = node["files"][part]
off, size = int(node["offset"]), node["size"]
content = raw[data_start + off: data_start + off + size]
assert content.count(OLD1) == 1 and content.count(OLD2) == 2, \
    (content.count(OLD1), content.count(OLD2))
new_content = content.replace(OLD1, NEW + b"/mirrors.json").replace(OLD2, NEW)
delta = len(new_content) - size
print("target size", size, "->", len(new_content), "delta", delta)
node["size"] = len(new_content)


def shift(h):
    for child in h.get("files", {}).values():
        if "files" in child:
            shift(child)
        elif "offset" in child and int(child["offset"]) > off:
            child["offset"] = str(int(child["offset"]) + delta)


shift(header)

# rebuild header: pickle1 = [4][len(pickle2 buf)];
# pickle2 buf = [payloadSize][jsonLen][json][pad], payload = jsonLen field + json, 4-aligned
hj = json.dumps(header, separators=(",", ":")).encode()
payload2 = 4 + len(hj)
pad = (4 - (payload2 % 4)) % 4
payload2 += pad
pickle2_len = 4 + payload2
out = struct.pack("<II", 4, pickle2_len)
out += struct.pack("<I", payload2)
out += struct.pack("<I", len(hj)) + hj + b"\x00" * pad
# data: everything before target, new content, everything after
out += raw[data_start:data_start + off]
out += new_content
out += raw[data_start + off + size:]
open(DST, "wb").write(out)
print("wrote", DST, len(out), "bytes (orig", len(raw), ")")
