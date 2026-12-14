"""Push the clean rootfs image to the tablet in chunks and dd them straight onto mmcblk1p6.

Chunk size 1 GiB so each chunk maps to seek=<n*1024> MiB with bs=1M.
"""
import subprocess, os, sys, time

HDC = r"C:\hdc\hdc.exe"
SRC = r"D:\鸿蒙\rootfs-ubuntu-24.04.2.ext4"
CHUNK = 1024 * 1024 * 1024
WORK = r"D:\A10R-card\kernel-6.1\chunks"
TOTAL = 12396347392
DEV = "/dev/block/mmcblk1p6"


def run(args, timeout=None):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def device_size(path):
    rc, out, err = run([HDC, "shell", f"/bin/ls -l {path}"])
    if rc != 0 or not out:
        return None
    parts = out.split()
    try:
        return int(parts[4])
    except Exception:
        return None


def main():
    os.makedirs(WORK, exist_ok=True)
    with open(SRC, "rb") as f:
        n = 0
        off = 0
        while off < TOTAL:
            size = min(CHUNK, TOTAL - off)
            part = os.path.join(WORK, f"part{n:02d}.bin")
            if not os.path.exists(part) or os.path.getsize(part) != size:
                f.seek(off)
                with open(part, "wb") as g:
                    remaining = size
                    while remaining:
                        buf = f.read(min(16 * 1024 * 1024, remaining))
                        if not buf:
                            raise SystemExit("unexpected EOF")
                        g.write(buf)
                        remaining -= len(buf)
            n += 1
            off += size
    parts = sorted(p for p in os.listdir(WORK) if p.startswith("part"))
    print(f"{len(parts)} chunks prepared", flush=True)

    for idx, name in enumerate(parts):
        local = os.path.join(WORK, name)
        remote = f"/data/local/tmp/{name}"
        want = os.path.getsize(local)
        t0 = time.time()
        rc, out, err = run([HDC, "file", "send", local, remote], timeout=1800)
        got = device_size(remote)
        ok = (got == want)
        print(f"[{idx+1}/{len(parts)}] {name} {want/2**20:.0f} MiB -> device={got} ok={ok} "
              f"{time.time()-t0:.0f}s", flush=True)
        if not ok:
            print(f"  retry once: rc={rc} out={out[-200:]} err={err[-200:]}", flush=True)
            run([HDC, "file", "send", local, remote], timeout=1800)
            got = device_size(remote)
            print(f"  after retry device={got} ok={got == want}", flush=True)
            if got != want:
                raise SystemExit(f"chunk {name} failed")
        # dd this chunk to the card at the right offset
        seek = idx * 1024  # MiB
        cmd = (f"dd if={remote} of={DEV} bs=1M seek={seek} conv=notrunc,fsync 2>/dev/null; echo DD=$?")
        rc, out, err = run([HDC, "shell", cmd], timeout=1800)
        print(f"  dd seek={seek}MiB -> {out.splitlines()[-1] if out else err}", flush=True)
        run([HDC, "shell", f"/bin/rm -f {remote}"])
    print("ALL CHUNKS WRITTEN", flush=True)
    rc, out, err = run([HDC, "shell", "sync; echo SYNCED"])
    print(out, flush=True)


main()
