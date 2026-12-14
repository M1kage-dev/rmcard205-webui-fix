"""Rebuild or verify one RMCARD205/305 1.6.0 HTTP header repair, offline."""
import argparse
from hashlib import md5, sha256
from pathlib import Path
import struct
from zipfile import BadZipFile, ZipFile

ZIP = Path.home() / "Downloads/CyberPower_RMCARD205-305_v1.6.0.zip"
DATA = "cpsrm2scdata_160.bin"
FW = "cpsrm2scfw_160.bin"
OUTPUT = Path(__file__).resolve().with_name(DATA)
ORIGINALS = {
    DATA: (1_714_071, "d0615983ce75d08d04eb63c56e7d6bcb6f0d32f6ca5d5f021d59277e612b679e"),
    FW: (1_782_045, "2fbd64fc48d5ff09fe25efd9f8d6ae8ba6466c8d6d73f37d99d084798afeb29d"),
}
PATCHED_SHA256 = "b37f5c0377e713154b46a1e9178d04133d1ebb3cdbe7b8207fd4d3a9ef288d9f"
HASH, PAYLOAD = 0x596, 0x5A6
XOR = bytes(i ^ 1 for i in range(256))
FLASH = 0x08004000
INDEX = 0x18611E
HEAD = 0x081A9B5C
TARGETS = {"/js/sjcl.js": 7, "/js/shs256.js": 8, "/js/crypto.js": 9}
OLD = (b"HTTP/1.1 200 OK\nContent-Type: text/javascript\n"
       b"Cache-Control: Public,max-age=3600\n\n")
NEW = (b"HTTP/1.1 200 OK\r\nContent-Type: text/javascript\r\n"
       b"Cache-Control: public,no-cache\r\n\r\n")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digits(value, width):
    return bytes(int(c) for c in str(value).zfill(width)[-width:])


def header_hash(raw):
    return md5(raw[:HASH] + b"CYBER_FW_HASH").digest()


def validate(raw, kind):
    check(raw[0x10] == kind and raw[0x11:0x14] == b"160", "type/version")
    check(raw[HASH:PAYLOAD] == header_hash(raw), "header MD5")
    body = raw[PAYLOAD:].translate(XOR)
    check(raw[:8] == digits(sum(body), 8), "payload sum")
    check(raw[9:15] == digits(len(body), 6), "payload length")


def original(archive, name):
    path = "cpsrm2scfw_160/" + name
    size, digest = ORIGINALS[name]
    check(archive.namelist().count(path) == 1, "expected exactly one " + path)
    check(archive.getinfo(path).file_size == size, "wrong size: " + name)
    raw = archive.read(path)
    check(sha256(raw).hexdigest() == digest, "unknown input: " + name)
    validate(raw, 2 if name == DATA else 1)
    return raw


def resources(fw):
    """Follow the real linked list, not the physical order of string literals."""
    ptr, seen, found = HEAD, set(), {}
    while ptr:
        check(ptr not in seen, "route cycle")
        seen.add(ptr)
        row = ptr - FLASH + PAYLOAD
        ptr, name, idx, b, c, d, flags, last = struct.unpack_from("<II6H", fw, row)
        start = name - FLASH + PAYLOAD
        url = fw[start:fw.index(b"\0", start)].decode("ascii")
        if url not in TARGETS:
            continue
        check(url not in found and idx == TARGETS[url], "route: " + url)
        check((b, c, d, flags, last) == (0, 0, 0, 0x37, idx), "route fields")
        address, size = struct.unpack_from("<IH", fw, INDEX + idx * 8)
        pos = address - 0x10000 + PAYLOAD
        found[url] = (pos, size)
        print(f"{url}: route={row:#x} id={idx} data={pos:#x} size={size:#x}")
    check(found.keys() == TARGETS.keys(), "incomplete JS route set")
    print(f"{len(seen)} route nodes")
    return found


def repair(raw, fw):
    check(len(OLD) == len(NEW), "header size")
    out = bytearray(raw)
    for url, (pos, size) in resources(fw.translate(XOR)).items():
        entry = raw[pos:pos + size].translate(XOR)
        check(entry.startswith(OLD) and entry.find(b"\0") == size - 1, url)
        out[pos:pos + len(OLD)] = NEW.translate(XOR)
    out[:8] = digits(sum(out[PAYLOAD:].translate(XOR)), 8)
    out[HASH:PAYLOAD] = header_hash(out)
    validate(out, 2)
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", nargs="?", default=ZIP, type=Path,
                        help="official ZIP (default: ~/Downloads/" + ZIP.name + ")")
    parser.add_argument("--build", action="store_true",
                        help="create the data image next to this script if absent; always verify")
    args = parser.parse_args()
    with ZipFile(str(args.zip)) as archive:
        data = original(archive, DATA)
        fw = original(archive, FW)
    expected = repair(data, fw)
    check(sha256(expected).hexdigest() == PATCHED_SHA256, "unexpected rebuild SHA-256")
    if args.build and not OUTPUT.exists():
        with OUTPUT.open("xb") as stream:
            stream.write(expected)
    check(OUTPUT.is_file(), f"missing {OUTPUT.name} next to build.py; use --build first")
    with OUTPUT.open("rb") as stream:
        actual = stream.read(len(expected) + 1)
    check(actual == expected, "output differs from the exact rebuild")
    print(f"OK {len(actual)} bytes; changed={sum(x != y for x, y in zip(data, actual))}")
    print(f"sum={sum(actual):#x} header={actual[:8].hex()} md5={actual[HASH:PAYLOAD].hex()}")
    print(f"sha256={sha256(actual).hexdigest()}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, BadZipFile, ValueError, RuntimeError) as error:
        raise SystemExit(f"error: {error}") from error
