"""Minimal FDT (flattened device tree) reader/writer for Rockchip FIT images.

Usage:
  python fit-tool.py dump <file.dtb|fit.img> [--max-bytes N]
  python fit-tool.py replace-kernel <src-fit> <new-kernel.bin> <out-fit>
"""
import struct, sys, hashlib

FDT_MAGIC = 0xd00dfeed
FDT_BEGIN_NODE, FDT_END_NODE, FDT_PROP, FDT_NOP, FDT_END = 1, 2, 3, 4, 9


class Node:
    def __init__(self, name):
        self.name = name
        self.props = []          # list of (name, bytes)
        self.children = []
        self.offset = None       # struct offset, for diagnostics

    def prop(self, name):
        for n, v in self.props:
            if n == name:
                return v
        return None

    def set_prop(self, name, value):
        for i, (n, v) in enumerate(self.props):
            if n == name:
                self.props[i] = (name, value)
                return
        self.props.append((name, value))

    def child(self, name):
        for c in self.children:
            if c.name == name:
                return c
        return None


def _cstr(b, start):
    end = b.index(b'\0', start)
    return b[start:end].decode('utf-8', 'replace'), end + 1


def parse(path):
    raw = open(path, 'rb').read()
    magic, totalsize, off_struct, off_strings, off_rsv, version, lastcomp, cpuid, size_strings, size_struct = \
        struct.unpack_from('>10I', raw, 0)
    assert magic == FDT_MAGIC, hex(magic)
    strings = raw[off_strings:off_strings + size_strings]
    pos = off_struct
    root = None
    stack = []
    while True:
        tag = struct.unpack_from('>I', raw, pos)[0]
        pos += 4
        if tag == FDT_BEGIN_NODE:
            name, pos = _cstr(raw, pos)
            pos = (pos + 3) & ~3
            node = Node(name)
            node.offset = pos
            if stack:
                stack[-1].children.append(node)
            else:
                root = node
            stack.append(node)
        elif tag == FDT_END_NODE:
            stack.pop()
        elif tag == FDT_PROP:
            ln, nameoff = struct.unpack_from('>II', raw, pos)
            pos += 8
            val = raw[pos:pos + ln]
            pos += ln
            pos = (pos + 3) & ~3
            name, _ = _cstr(strings, nameoff)
            stack[-1].props.append((name, val))
        elif tag == FDT_NOP:
            pass
        elif tag == FDT_END:
            break
        else:
            raise SystemExit(f'bad tag {tag} at {pos-4}')
    return dict(raw=raw, totalsize=totalsize, off_struct=off_struct, off_strings=off_strings,
                off_rsv=off_rsv, cpuid=cpuid, version=version, root=root, raw_len=len(raw))


def u32(b):
    return struct.unpack('>I', b)[0] if len(b) == 4 else None


def dump(tree, max_bytes=None):
    root = tree['root']
    print(f"FIT totalsize={tree['totalsize']} file_len={tree['raw_len']} version={tree['version']}")

    def walk(n, depth=0):
        ind = '  ' * depth
        print(f"{ind}/{n.name}")
        for name, val in n.props:
            info = ''
            if len(val) == 4:
                info = f' = {u32(val)}'
            elif len(val) <= 64 and all(32 <= c < 127 for c in val):
                info = f' = "{val.decode()}"'
            elif len(val) in (32, 64):
                info = f' = hex:{val.hex()}'
            print(f"{ind}  {name}{info} (len {len(val)})")
        for c in n.children:
            walk(c, depth + 1)

    walk(root)


def serialise(tree, new_kernel=None):
    """Re-emit the tree. If new_kernel is given, replace /images/kernel data and hashes."""
    root = tree['root']
    if new_kernel is not None:
        images = root.child('images')
        kernel = images.child('kernel')
        old = kernel.prop('data')
        print(f'  old kernel data: {len(old)} bytes -> new: {len(new_kernel)} bytes')
        kernel.set_prop('data', new_kernel)
        kernel.set_prop('data-size', struct.pack('>I', len(new_kernel)))
        # update hash values for the kernel sub-image
        for sub in kernel.children:
            hv = sub.prop('value')
            if hv is not None:
                sub.set_prop('value', hashlib.sha256(new_kernel).digest() if len(hv) == 32
                             else hashlib.md5(new_kernel).digest())

    # collect strings
    strings = bytearray()
    str_index = {}

    def str_off(s):
        if s in str_index:
            return str_index[s]
        off = len(strings)
        strings.extend(s.encode() + b'\0')
        str_index[s] = off
        return off

    body = bytearray()

    def emit(n):
        body.extend(struct.pack('>I', FDT_BEGIN_NODE))
        body.extend(n.name.encode() + b'\0')
        while len(body) % 4:
            body.append(0)
        for name, val in n.props:
            body.extend(struct.pack('>I', FDT_PROP))
            body.extend(struct.pack('>II', len(val), str_off(name)))
            body.extend(val)
            while len(body) % 4:
                body.append(0)
        for c in n.children:
            emit(c)
        body.extend(struct.pack('>I', FDT_END_NODE))

    emit(root)
    body.extend(struct.pack('>I', FDT_END))

    rsv = bytearray(struct.pack('>QQ', 0, 0))
    off_rsv = 0x38
    off_struct = off_rsv + len(rsv)
    off_strings = (off_struct + len(body) + 3) & ~3
    pad = off_strings - (off_struct + len(body))
    body.extend(b'\0' * pad)
    totalsize = off_strings + len(strings)
    hdr = struct.pack('>10I', FDT_MAGIC, totalsize, off_struct, off_strings, off_rsv,
                      17, 16, 0, len(strings), len(body))
    hdr = hdr.ljust(off_rsv, b'\0')
    return bytes(hdr) + bytes(rsv) + bytes(body) + bytes(strings)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'dump':
        dump(parse(sys.argv[2]))
    elif cmd == 'replace-kernel':
        src, kfile, out = sys.argv[2], sys.argv[3], sys.argv[4]
        t = parse(src)
        k = open(kfile, 'rb').read()
        blob = serialise(t, new_kernel=k)
        open(out, 'wb').write(blob)
        print(f'wrote {out}: {len(blob)} bytes')
