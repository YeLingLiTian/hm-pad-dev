"""Build a boot FIT for the A10R card: 6.1 kernel + vendor DTBs, console on tty0.

Steps: load old FIT, patch kernel, patch console=ttyFIQ0 -> console=tty0 in both
DTB copies (FIT images/fdt and the DTB embedded in images/resource), refresh hashes.
"""
import struct, hashlib, importlib.util, os, shutil

spec = importlib.util.spec_from_file_location('fit', r'D:\A10R-card\kernel-6.1\fit-tool.py')
fit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fit)

SRC_FIT = r'D:\A10R-card\images\boot-patched.img'
NEW_KERNEL = r'D:\A10R-card\kernel-6.1\data\boot\vmlinuz-6.1.0-1025-rockchip'
OUT = r'D:\A10R-card\kernel-6.1\boot-6.1.img'
BACKUP = r'D:\A10R-card\backup-20261210'
ALIGN = 4096

OLD = b'console=ttyFIQ0'
NEW = b'console=tty0   '   # equal length, keeps DTB sizes untouched


def align(n, a=ALIGN):
    return (n + a - 1) // a * a


def patch_console(blob, label):
    n = blob.count(OLD)
    print(f'  {label}: console=ttyFIQ0 occurrences = {n}')
    if n == 0:
        raise SystemExit(f'{label}: pattern not found, aborting')
    return blob.replace(OLD, NEW)


def main():
    os.makedirs(BACKUP, exist_ok=True)
    for f in ('boot-patched.img',):
        dst = os.path.join(BACKUP, f)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(r'D:\A10R-card\images', f), dst)
            print(f'backed up {f} -> {dst}')

    raw = open(SRC_FIT, 'rb').read()
    tree = fit.parse(SRC_FIT)
    images = tree['root'].child('images')
    fdt_n, kern_n, res_n = images.child('fdt'), images.child('kernel'), images.child('resource')
    k = open(NEW_KERNEL, 'rb').read()

    def blob(node):
        p, s = node.prop('data-position'), node.prop('data-size')
        return raw[fit.u32(p):fit.u32(p) + fit.u32(s)]

    fdt_img = patch_console(blob(fdt_n), 'images/fdt')
    res_img = patch_console(blob(res_n), 'images/resource')

    fdt_off, kern_off = 2048, None
    kern_off = align(fdt_off + len(fdt_img))
    res_off = align(kern_off + len(k))
    total = res_off + len(res_img)
    print(f'layout fdt@{fdt_off} kernel@{kern_off} resource@{res_off} total={total} ({total/2**20:.1f} MiB)')
    assert total <= 131072 * 512, 'exceeds 64 MiB boot partition'

    # kernel node
    kern_n.set_prop('data-position', struct.pack('>I', kern_off))
    kern_n.set_prop('data-size', struct.pack('>I', len(k)))
    kern_n.child('hash').set_prop('value', hashlib.sha256(k).digest())
    # fdt + resource nodes: only positions change (sizes unchanged)
    fdt_n.set_prop('data-position', struct.pack('>I', fdt_off))
    fdt_n.child('hash').set_prop('value', hashlib.sha256(fdt_img).digest())
    res_n.set_prop('data-position', struct.pack('>I', res_off))
    res_n.child('hash').set_prop('value', hashlib.sha256(res_img).digest())

    dtb = fit.serialise(tree)
    print(f'FIT dtb {len(dtb)} bytes <= {fdt_off}: {len(dtb) <= fdt_off}')
    assert len(dtb) <= fdt_off

    out = bytearray(total)
    out[0:len(dtb)] = dtb
    out[fdt_off:fdt_off + len(fdt_img)] = fdt_img
    out[kern_off:kern_off + len(k)] = k
    out[res_off:res_off + len(res_img)] = res_img
    open(OUT, 'wb').write(out)
    print(f'wrote {OUT}: {len(out)} bytes, sha256={hashlib.sha256(out).hexdigest()}')

    # ---- verify ----
    t2 = fit.parse(OUT)
    im2 = t2['root'].child('images')
    ok = True
    for name, node in (('fdt', im2.child('fdt')), ('kernel', im2.child('kernel')), ('resource', im2.child('resource'))):
        p, s = fit.u32(node.prop('data-position')), fit.u32(node.prop('data-size'))
        got = out[p:p + s]
        want = node.child('hash').prop('value')
        same = hashlib.sha256(got).digest() == want
        ok &= same
        print(f'verify {name:9s} pos={p:<10} size={s:<9} sha_ok={same} console_old={got.count(OLD)} console_new={got.count(NEW)}')
    kv = out[kern_off:kern_off + 200000].find(b'Linux version')
    print('kernel version string:', out[kern_off + kv:kern_off + kv + 80].split(b'\x00')[0].decode('latin1'))
    print('ALL OK' if ok else 'HASH MISMATCH')

main()
