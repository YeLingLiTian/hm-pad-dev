import os, sys, struct, uuid, zlib, time, ctypes, msvcrt
from ctypes import wintypes

SECTOR = 512
PLOG = r"D:\A10R-card\progress.log"

def log(m):
    line = f"{time.strftime('%H:%M:%S')} {m}"
    print(line, flush=True)
    with open(PLOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()

BASE = r"D:\A10R-card\images"
ROOTFS = r"D:\鸿蒙\rootfs-ubuntu-24.04.2.ext4"
IDB = r"D:\A10R-card\MiniLoaderAll.bin"

PARTS = [
    ("uboot",    16384,  8192,    "c3b1a000-0000-4a11-8000-000000000001"),
    ("misc",     24576,  8192,    "c3b1a000-0000-4a11-8000-000000000002"),
    ("boot",     32768,  131072,  "7a3f0000-0000-446a-8000-702f00006273"),
    ("recovery", 163840, 262144,  "c3b1a000-0000-4a11-8000-000000000004"),
    ("backup",   425984, 65536,   "c3b1a000-0000-4a11-8000-000000000005"),
]
ROOTFS_LBA = 491520
ROOTFS_UUID = "7c3a0000-0000-4b53-8000-1d28000054a9"
DISK_GUID = "c3b1a000-0000-4a11-8000-00000000ffff"
LINUX_FS = "0fc63daf-8483-4772-8e79-3d69d8477de4"

def build_gpt(total):
    rootfs_last = total - 34
    entries = []
    def add(name, first, last, uniq):
        e = bytearray(128)
        e[0:16] = uuid.UUID(LINUX_FS).bytes_le
        e[16:32] = uuid.UUID(uniq).bytes_le
        struct.pack_into("<QQQ", e, 32, first, last, 0)
        nm = name.encode("utf-16-le")
        e[56:56+len(nm)] = nm
        entries.append(bytes(e))
    for name, first, size, uniq in PARTS:
        add(name, first, first + size - 1, uniq)
    add("rootfs", ROOTFS_LBA, rootfs_last, ROOTFS_UUID)
    while len(entries) < 128:
        entries.append(b"\x00" * 128)
    entblob = b"".join(entries)
    entcrc = zlib.crc32(entblob) & 0xffffffff

    def header(cur, alt, entlba):
        hb = bytearray(92)
        hb[0:8] = b"EFI PART"
        struct.pack_into("<I", hb, 8, 0x00010000)
        struct.pack_into("<I", hb, 12, 92)
        struct.pack_into("<I", hb, 16, 0)
        struct.pack_into("<Q", hb, 24, cur)
        struct.pack_into("<Q", hb, 32, alt)
        struct.pack_into("<Q", hb, 40, 34)
        struct.pack_into("<Q", hb, 48, total - 34)
        hb[56:72] = uuid.UUID(DISK_GUID).bytes_le
        struct.pack_into("<Q", hb, 72, entlba)
        struct.pack_into("<I", hb, 80, 128)
        struct.pack_into("<I", hb, 84, 128)
        struct.pack_into("<I", hb, 88, entcrc)
        struct.pack_into("<I", hb, 16, zlib.crc32(bytes(hb)) & 0xffffffff)
        return bytes(hb) + b"\x00" * (SECTOR - 92)

    mbr = bytearray(512)
    mbr[446 + 4] = 0xEE
    struct.pack_into("<I", mbr, 446 + 8, 1)
    struct.pack_into("<I", mbr, 446 + 12, min(total - 1, 0xFFFFFFFF))
    mbr[510] = 0x55; mbr[511] = 0xAA
    return bytes(mbr), header(1, total - 1, 2), entblob, header(total - 1, 1, total - 33)

def parse_gpt(mbr, phead, entblob):
    assert mbr[510:512] == b"\x55\xaa", "MBR signature"
    assert phead[0:8] == b"EFI PART", "GPT signature"
    hb = bytearray(phead[:92])
    crc_stored = struct.unpack_from("<I", hb, 16)[0]
    struct.pack_into("<I", hb, 16, 0)
    assert (zlib.crc32(bytes(hb)) & 0xffffffff) == crc_stored, "header CRC"
    entlba = struct.unpack_from("<Q", phead, 72)[0]
    n = struct.unpack_from("<I", phead, 80)[0]
    sz = struct.unpack_from("<I", phead, 84)[0]
    entcrc = struct.unpack_from("<I", phead, 88)[0]
    assert (zlib.crc32(entblob) & 0xffffffff) == entcrc, "entries CRC"
    out = []
    for i in range(n):
        e = entblob[i*sz:(i+1)*sz]
        if e[:16] == b"\x00" * 16: continue
        first, last, attr = struct.unpack_from("<QQQ", e, 32)
        name = e[56:128].decode("utf-16-le", "replace").split("\x00")[0]
        ug = uuid.UUID(bytes_le=bytes(e[16:32]))
        out.append((name, first, last, str(ug)))
    return entlba, out

def dry_run(total):
    mbr, ph, ent, bh = build_gpt(total)
    open(r"D:\A10R-card\gpt-primary.bin", "wb").write(mbr + ph + ent)
    entlba, parts = parse_gpt(mbr, ph, ent)
    print(f"dry run with total={total} sectors ({total*SECTOR/1024**3:.2f} GiB)")
    print(f"entry LBA={entlba}  partitions={len(parts)}")
    prev_end = 0
    for name, first, last, ug in parts:
        print(f"  {name:<9} LBA {first:>8} .. {last:>10}  {str(ug)[:18]}")
        assert first > prev_end, f"overlap before {name}"
        prev_end = last
    print("dry run OK (CRC, signatures, no overlap)")

def main():
    if "--dry" in sys.argv:
        dry_run(int(sys.argv[sys.argv.index("--dry") + 1]))
        return

    DISK = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    INVALID = ctypes.c_void_p(-1).value
    path = f"\\\\.\\PhysicalDrive{DISK}"
    h = k32.CreateFileW(path, 0xC0000000, 0, None, 3, 0, None)
    if h == INVALID or h is None:
        print("open failed, err =", ctypes.get_last_error()); sys.exit(1)
    out = ctypes.c_ulonglong(0); ret = wintypes.DWORD(0)
    if not k32.DeviceIoControl(h, 0x7405C, None, 0, ctypes.byref(out), 8, ctypes.byref(ret), None):
        print("ioctl failed, err =", ctypes.get_last_error()); sys.exit(1)
    length = out.value
    total = length // SECTOR
    log(f"disk {DISK}: {length} bytes = {total} sectors = {length/1024**3:.2f} GiB")

    rootimg = os.path.getsize(ROOTFS)
    if rootimg > (total - 34 - ROOTFS_LBA + 1) * SECTOR:
        print("rootfs image larger than partition"); sys.exit(1)

    mbr, ph, ent, bh = build_gpt(total)
    parse_gpt(mbr, ph, ent)

    fd = msvcrt.open_osfhandle(h, os.O_RDWR | os.O_BINARY)
    f = os.fdopen(fd, "r+b", buffering=0)
    t0 = time.time()

    f.seek(0); f.write(mbr)
    f.seek(SECTOR); f.write(ph)
    f.seek(2*SECTOR); f.write(ent)
    f.seek((total-33)*SECTOR); f.write(ent)
    f.seek((total-1)*SECTOR); f.write(bh)
    log("GPT written")

    idb = open(IDB, "rb").read()
    pad = b"\x00" * ((4096 - len(idb) % 4096) % 4096)
    f.seek(64*SECTOR); f.write(idb + pad)
    log(f"IDB at sector 64 ({len(idb)} bytes)")

    for name, lba in (("uboot.img",16384), ("misc.img",24576), ("boot-patched.img",32768), ("recovery.img",163840)):
        data = open(os.path.join(BASE, name), "rb").read()
        f.seek(lba*SECTOR); f.write(data)
        log(f"{name} -> LBA {lba} ({len(data)} bytes)")

    log("writing rootfs ...")
    done = 0
    with open(ROOTFS, "rb") as src:
        f.seek(ROOTFS_LBA*SECTOR)
        while True:
            b = src.read(8 << 20)
            if not b: break
            f.write(b); done += len(b)
            if done % (1024**3) < (8 << 20):
                log(f"  {done/1024**3:.1f} GiB ({time.time()-t0:.0f}s)")
    f.flush()
    log(f"rootfs {done} bytes, total {time.time()-t0:.0f}s")

    f.seek(SECTOR); log("GPT sig:", f.read(8))
    f.seek(64*SECTOR); log("IDB first4:", f.read(4))
    f.seek(32768*SECTOR); log("boot first4:", f.read(4).hex())
    f.seek(ROOTFS_LBA*SECTOR+1080); log("rootfs ext4 magic:", f.read(2).hex())
    f.close()
    log("DONE")

if __name__ == "__main__":
    main()
