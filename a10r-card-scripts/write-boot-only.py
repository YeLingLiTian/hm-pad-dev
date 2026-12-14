import os, sys, ctypes, msvcrt, hashlib, time
from ctypes import wintypes
SECTOR = 512
DISK = 2
LBA = 32768
IMG = r"D:\A10R-card\images\boot-console.img"
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = wintypes.HANDLE
k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                            wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
INVALID = ctypes.c_void_p(-1).value
h = k32.CreateFileW(f"\\\\.\\PhysicalDrive{DISK}", 0xC0000000, 0, None, 3, 0, None)
if h == INVALID or h is None:
    print("open failed, err =", ctypes.get_last_error(), "(need admin)"); sys.exit(1)
fd = msvcrt.open_osfhandle(h, os.O_RDWR | os.O_BINARY)
f = os.fdopen(fd, "r+b", buffering=0)
data = open(IMG, "rb").read()
print("image:", len(data), "bytes  sha256:", hashlib.sha256(data).hexdigest()[:16])
t0 = time.time()
f.seek(LBA * SECTOR)
f.write(data)
f.flush()
print(f"written at LBA {LBA} in {time.time()-t0:.1f}s")
f.seek(LBA * SECTOR)
back = f.read(len(data))
print("readback match:", hashlib.sha256(back).hexdigest() == hashlib.sha256(data).hexdigest())
i = back.find(b"root=PARTUUID=")
print("bootargs:", back[i-60:i+40])
f.close()
print("DONE")
