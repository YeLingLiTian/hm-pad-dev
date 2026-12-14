import os, sys, struct, zlib, ctypes, msvcrt
from ctypes import wintypes
SECTOR = 512
DISK = 2
ROOTFS_LBA = 491520
FSTAB_OFF_IN_ROOTFS = 7524653131

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = wintypes.HANDLE
k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                            wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
INVALID = ctypes.c_void_p(-1).value
h = k32.CreateFileW(f"\\\\.\\PhysicalDrive{DISK}", 0x80000000, 1 | 2, None, 3, 0, None)
if h == INVALID or h is None:
    print("open failed, err =", ctypes.get_last_error(), "(need admin)"); sys.exit(1)
fd = msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY)
f = os.fdopen(fd, "rb", buffering=0)

def rd(off, n):
    start = (off // SECTOR) * SECTOR
    end = off + n
    total = ((end - start + SECTOR - 1) // SECTOR) * SECTOR
    f.seek(start)
    buf = f.read(total)
    if len(buf) < end - start:
        raise OSError(f"short read at {off}: got {len(buf)} need {total}")
    return buf[off - start: off - start + n]

mbr = rd(0, 512)
print("MBR sig 55AA      :", mbr[510:512].hex(), "OK" if mbr[510:512] == b"\x55\xaa" else "BAD")
hb = bytearray(rd(512, 92))
print("GPT signature     :", bytes(hb[0:8]).decode("latin1"))
crc_stored = struct.unpack_from("<I", hb, 16)[0]
struct.pack_into("<I", hb, 16, 0)
print("GPT header CRC    :", "OK" if (zlib.crc32(bytes(hb)) & 0xffffffff) == crc_stored else "BAD")
entlba = struct.unpack_from("<Q", hb, 72)[0]
n = struct.unpack_from("<I", hb, 80)[0]
sz = struct.unpack_from("<I", hb, 84)[0]
entcrc = struct.unpack_from("<I", hb, 88)[0]
ent = rd(entlba * SECTOR, n * sz)
print("GPT entries CRC   :", "OK" if (zlib.crc32(ent) & 0xffffffff) == entcrc else "BAD")
print("partitions:")
for i in range(n):
    e = ent[i*sz:(i+1)*sz]
    if e[:16] == b"\x00" * 16: continue
    first, last, _ = struct.unpack_from("<QQQ", e, 32)
    name = e[56:128].decode("utf-16-le", "replace").split("\x00")[0]
    print(f"   {name:<9} LBA {first:>8} .. {last:>9}")

print("IDB @sector64     :", rd(64*SECTOR, 4))
print("uboot @16384      :", rd(16384*SECTOR, 4).hex(), "(expect d00dfeed)")
print("boot @32768       :", rd(32768*SECTOR, 4).hex(), "(expect d00dfeed)")
print("recovery @163840  :", rd(163840*SECTOR, 4).hex(), "(expect d00dfeed)")
print("rootfs ext4 magic :", rd(ROOTFS_LBA*SECTOR + 1080, 2).hex(), "(expect 53ef)")
print("fstab UUID on card:", rd(ROOTFS_LBA*SECTOR + FSTAB_OFF_IN_ROOTFS, 36).decode("latin1"))
boot = rd(32768*SECTOR, 37346816)
i = boot.find(b"root=PARTUUID=")
print("boot bootargs     :", boot[i:i+40])
print("old uuid in boot  :", boot.count(b"614e0000-0000"))
print("new uuid in boot  :", boot.count(b"7c3a0000-0000"))
f.close()
