import sys

def hex_dump(data, label, max_bytes=512):
    print(f"=== {label} ===")
    print(f"Total bytes available: {len(data)}")
    n = min(len(data), max_bytes)
    for i in range(0, n, 16):
        hex_part = ' '.join(f'{b:02x}' for b in data[i:i+16])
        ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in data[i:i+16])
        print(f'{i:06x}: {hex_part:<48} {ascii_part}')
    print()

# 1. zlsioh.dat
with open('assets/zlsioh.dat', 'rb') as f:
    data = f.read(1024)
hex_dump(data, "zlsioh.dat (first 1024 bytes)")

# Check if it has a standard header magic
magics = [data[:4], data[:8], data[:16]]
print(f"First 4 bytes: {data[:4].hex()}")
print(f"First 8 bytes: {data[:8].hex()}")
print(f"First 16 bytes: {data[:16].hex()}")
print()

# byte frequency analysis for randomness
from collections import Counter
freq = Counter(data[:512])
print(f"Unique byte values in first 512: {len(freq)}/256")
print()

# 2. data.unity3d
with open('assets/bin/Data/data.unity3d', 'rb') as f:
    d3 = f.read(1024)
hex_dump(d3, "data.unity3d (first 1024 bytes)")
print(f"First 4 bytes: {d3[:4].hex()}")
print(f"First 8 bytes: {d3[:8].hex()}")
print()

# 3. header_script.bin
with open('export/header_script.bin', 'rb') as f:
    hs = f.read(1024)
hex_dump(hs, "header_script.bin (first 1024 bytes)")
print(f"First 4 bytes: {hs[:4].hex()}")
print(f"First 8 bytes: {hs[:8].hex()}")
print()

# 4. Main bundle header (first 4KB)
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    main = f.read(4096)
hex_dump(main, "Main bundle header (first 4096 bytes)")
print(f"First 4 bytes: {main[:4].hex()}")
print(f"First 8 bytes: {main[:8].hex()}")

# Look for UnityFS magic
idx = main.find(b'UnityFS')
print(f"\nUnityFS magic found at offset: {idx}")
if idx >= 0:
    print(f"Context around UnityFS: {main[max(0,idx-4):idx+32].hex()}")
