import os, sys, ctypes, msvcrt, time
from ctypes import wintypes
SECTOR = 512
DISK = 2
LBA = 491520
FS_BYTES = 58720257 * 1024          # 文件系统声明大小 60,129,543,168
OUT = r"D:\card-rootfs-full.img"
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
f.seek(LBA * SECTOR)
sb = f.read(2048)
if sb[1080:1082] != b"\x53\xef":
    print("ABORT: no ext4 superblock at expected offset"); sys.exit(1)
print("ext4 magic OK")
done = 0; t0 = time.time()
with open(OUT, "wb") as o:
    while done < FS_BYTES:
        b = f.read(8 << 20)
        if not b: break
        o.write(b); done += len(b)
        if done % (4 * 1024**3) < (8 << 20):
            print(f"  {done/1024**3:.0f} GiB ({time.time()-t0:.0f}s)", flush=True)
f.close()
print(f"carved {done} bytes -> {OUT} in {time.time()-t0:.0f}s")
