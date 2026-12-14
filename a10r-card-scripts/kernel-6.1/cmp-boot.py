import sys

a = open(r"D:\A10R-card\images\boot-patched.img", "rb").read()
b = open(r"D:\A10R-card\images\boot-console.img", "rb").read()
print("len", len(a), len(b))
d = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
print("diff bytes:", len(d))
rng = []
for i in d:
    if rng and i == rng[-1][1] + 1:
        rng[-1][1] = i
    else:
        rng.append([i, i])
for s, e in rng[:20]:
    print(f"  {s}..{e} ({e-s+1} bytes)\n    patched={a[s:e+1][:48]!r}\n    console={b[s:e+1][:48]!r}")

for name, blob in (("patched", a), ("console", b)):
    for off in (2048, 37017088 + 2048):
        i = blob.find(b"root=PARTUUID", off, off + 400000)
        print(name, "bootargs@", off, "->", blob[max(0, i - 170):i + 170].split(b"\x00")[0].decode("latin1") if i > 0 else "not found")
