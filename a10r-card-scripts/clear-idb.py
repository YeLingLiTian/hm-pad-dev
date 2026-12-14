import sys, ctypes, msvcrt
from ctypes import wintypes
DISK = 2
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
f.seek(0); mbr = f.read(512)
if mbr[510:512] != b"\x55\xaa":
    print("ABORT: protective MBR missing, wrong disk?"); sys.exit(1)
f.seek(64 * 512); f.write(b"\x00" * 4096); f.flush()
f.seek(64 * 512); print("sector64 now:", f.read(16).hex())
f.close()
print("IDB cleared - tablet will boot HarmonyOS with this card inserted")
