import struct

# ========== 1. Analyze zlsioh.dat structure ==========
with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()

print("=" * 60)
print("1. zlsioh.dat analysis")
print("=" * 60)
print(f"File size: {len(dat)} bytes")

# Parse header
# First bytes: 01 06 03 00 17 00 00 00
magic = dat[:4]
unk1, version, field_count = struct.unpack_from('<BHB', dat, 0)
print(f"Header: magic={unk1}, version={version}, field_count={field_count}")

# Look at structure - seems like a TLV or index format
pos = 4
entries = []
while pos < min(len(dat), 200):
    if pos + 8 > len(dat):
        break
    t, l = struct.unpack_from('<HH', dat, pos)
    if t == 0 and l == 0:
        break
    val = dat[pos+4:pos+4+l]
    entries.append((t, l, val[:min(32, l)]))
    pos += 4 + l
    if pos > 200:
        break

print(f"\nFirst few TLV entries (type, length, value):")
for t, l, v in entries[:10]:
    ascii_v = ''.join(chr(b) if 32 <= b < 127 else '.' for b in v)
    print(f"  type={t:04x} len={l:4d} val={v.hex()[:48]} '{ascii_v}'")

# Check for zlib at offset 0x60
print(f"\nBytes at 0x60: {dat[0x60:0x64].hex()} (78 da = zlib default)")
if dat[0x60] == 0x78 and dat[0x61] in [0x01, 0x5e, 0x9c, 0xda]:
    print("CONFIRMED: zlib compressed data at offset 0x60")

# Try to decompress
import zlib
try:
    decompressed = zlib.decompress(dat[0x60:])
    print(f"\nDecompressed zlib data: {len(decompressed)} bytes -> {decompressed[:200]}")
    # Show first 200 bytes as hex
    for i in range(0, min(len(decompressed), 200), 16):
        hex_part = ' '.join(f'{b:02x}' for b in decompressed[i:i+16])
        ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in decompressed[i:i+16])
        print(f'{i:06x}: {hex_part:<48} {ascii_part}')
except Exception as e:
    print(f"Decompression failed: {e}")
    # Maybe it's raw deflate (no header)
    try:
        decompressed = zlib.decompress(dat[0x60:], -zlib.MAX_WBITS)
        print(f"\nRaw deflate decompress: {len(decompressed)} bytes -> {decompressed[:200]}")
    except Exception as e2:
        print(f"Raw deflate also failed: {e2}")

# Check for AES/Salsa20/ChaCha key material
print(f"\nByte frequency analysis (first 512 bytes): {len(set(dat[:512]))}/256 unique")
print(f"Byte frequency analysis (offset 0x60+): {len(set(dat[0x60:0x60+512]))}/256 unique")

# Check for any common key strings
key_strings = [b'AES', b'Salsa', b'ChaCha', b'XXTEA', b'key', b'encrypt', b'xor']
for ks in key_strings:
    if ks in dat:
        print(f"Found string '{ks.decode()}' at offset {dat.find(ks)}")

# ========== 2. XOR test on bundles ==========
print("\n" + "=" * 60)
print("2. XOR encryption tests")
print("=" * 60)

# Open main bundle and read first bundle header
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    header = f.read(0x100)

# UnityFS magic should be UnityFS\0\0\0\0\b5.x.x\0...
# but check if bundles later in the file are XORed
# First, count how many UnityFS headers we can find
f = open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb')
data = f.read()
f.close()

# Find all UnityFS magic occurrences
offsets = []
search_start = 0
while True:
    idx = data.find(b'UnityFS', search_start)
    if idx == -1:
        break
    offsets.append(idx)
    search_start = idx + 1

print(f"Number of 'UnityFS' occurrences in main file: {len(offsets)}")
if len(offsets) > 5:
    print(f"First 5 offsets: {offsets[:5]}")
    print(f"Last 5 offsets: {offsets[-5:]}")
    # Check spacing
    gaps = [offsets[i+1] - offsets[i] for i in range(min(10, len(offsets)-1))]
    print(f"First 10 gaps between bundles: {gaps}")

# Test XOR against first bundle data at each found offset
common_xor_keys = [
    b'\x00' * 64,  # no XOR  
    bytes([0xFF] * 64),  # invert
    bytes([0x55] * 64),
    bytes([0xAA] * 64),
    bytes([0x37] * 64),
    bytes([0x6C] * 64),
    bytes([0x13] * 64),
    bytes([0x87] * 64),
    b'\x2A\x00\x00\x00',  # common Unity pattern
    bytes([0x61] * 64),  # 'a'
    bytes([0x73] * 64),  # 's'
]

print("\nTesting XOR on second bundle (offset {})...".format(offsets[1] if len(offsets) > 1 else 'N/A'))
if len(offsets) > 1:
    # Check if the bundle at offset[1] has a valid UnityFS header or if it's obfuscated
    bundle_header = data[offsets[1]:offsets[1]+32]
    print(f"Second bundle raw header: {bundle_header[:8].hex()}")
    # Check if any common XOR produces 'UnityFS'
    target = b'UnityFS'
    for key_val in [0x00, 0xFF, 0x55, 0xAA, 0x37, 0x6C, 0x13, 0x87, 0x61, 0x73, 0x2A, 0x5E]:
        xored = bytes([b ^ key_val for b in bundle_header[:7]])
        if xored[:7] == target:
            print(f"  XOR key 0x{key_val:02x} produces 'UnityFS'!")
            break
    else:
        print("  No simple single-byte XOR found")

# Check if later bundles might be XOR-encrypted by looking at first bytes
print("\nFirst 8 bytes of bundles at various offsets:")
for i, off in enumerate(offsets[:20]):
    h = data[off:off+8]
    print(f"  Bundle {i}: offset={off:10d}  header={h.hex()}")

# ========== 3. Analyze header_script.bin structure ==========
print("\n" + "=" * 60)
print("3. header_script.bin analysis")
print("=" * 60)
with open('export/header_script.bin', 'rb') as f:
    hs = f.read()

print(f"File size: {len(hs)} bytes")
print(f"First 4 bytes: {hs[:4].hex()}")
# Parse the binary format:
# 01 00 2c 11 - looks like version + some count
# Then we see patterns with ed b2 markers
# The structure seems to be: entries with path + guid pairs

# Find strings
import re
strings = re.findall(b'[\x20-\x7e]{4,}', hs)
print(f"\nFound {len(strings)} ASCII strings (>=4 chars)")
for s in strings[:20]:
    print(f"  '{s.decode(errors='replace')}'")

# Count the ed b2 pattern frequency
edb2_count = hs.count(b'\xed\xb2')
print(f"\n'ed b2' pattern count: {edb2_count}")

# Look at the structure around string entries
# Find pattern: NUL byte + 2 bytes length + string
print("\nExamining entry structure...")
# Look for ed b2 XX pattern - might be variable-length encoded ints
# ed b2 seems to repeat a lot - could be part of 7-bit encoded integers
# in Protocol Buffers or similar varint encoding
# 0xed = 237, 0xb2 = 178 - these could be continuation bytes in varint encoding
# In LEB128/varint: 0xed = 11101101 -> continuation=1, value=0x6d
# 0xb2 = 10110010 -> continuation=1, value=0x32
# This looks like it could be LEB128 encoded integers!

# Try to decode as LEB128
def decode_uleb128(data, offset):
    result = 0
    shift = 0
    while offset < len(data):
        byte = data[offset]
        result |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return result, offset + 1
        shift += 7
        offset += 1
    return None, offset

print("\nLEB128 decoding test at start:")
pos = 0
for i in range(10):
    val, newpos = decode_uleb128(hs, pos)
    if val is None:
        break
    print(f"  LEB128[{i}] pos={pos}: value={val} (0x{val:x})")
    pos = newpos

# Test with the ed b2 bytes
print("\nLEB128 decoding at offset 0x08 (after first 8 bytes):")
pos = 8
for i in range(20):
    if pos >= len(hs):
        break
    val, newpos = decode_uleb128(hs, pos)
    if val is None:
        break
    context = hs[pos:min(pos+4, len(hs))].hex()
    print(f"  LEB128[{i}] pos={pos}: value={val} (0x{val:x}) bytes={context}")
    pos = newpos
    if val == 0:
        break

# ========== 4. Check for obfuscation in data.unity3d ==========
print("\n" + "=" * 60)
print("4. data.unity3d obfuscation analysis")
print("=" * 60)
with open('assets/bin/Data/data.unity3d', 'rb') as f:
    d3 = f.read()

print(f"File size: {len(d3)} bytes")
print(f"UnityFS header: valid (starts with UnityFS)")
# Parse UnityFS header
# UnityFS\0 + version(4) + player_version + engine_version
# At offset 0x20: file_size, compressed_size, decompressed_size, flag
magic = d3[:7]
ver, = struct.unpack_from('<I', d3, 8)
player_ver = d3[0x10:d3.index(b'\x00', 0x10)]
print(f"UnityFS version: {ver}")
print(f"Player version: {player_ver.decode(errors='replace')}")

# Read header data
bundle_size, compressed_size, decompressed_size, flags = struct.unpack_from('<IIII', d3, 0x14)
print(f"Bundle size: {bundle_size}")
print(f"Compressed size: {compressed_size}")
print(f"Decompressed size: {decompressed_size}")
print(f"Flags: {flags:#x}")

# Check if LZ4 or LZMA compressed
compress_type = (flags >> 6) & 0x3F
print(f"Compression type: {compress_type} (0=none, 1=LZMA, 2=LZ4, 3=LZ4HC)")
if compress_type == 2 or compress_type == 3:
    print("  LZ4 compressed - standard Unity")
elif compress_type == 0:
    print("  Uncompressed - standard Unity")

# ========== 5. Look for Ninjutsu Archive format details ==========
print("\n" + "=" * 60)
print("5. Ninjutsu Archive format")
print("=" * 60)
# Find "Ninjutsu" and "Archive" strings
for s in [b'Ninjutsu', b'Archive']:
    idx = data.find(s)
    while idx != -1:
        print(f"'{s.decode()}' at offset {idx} (0x{idx:x})")
        # Show 64 bytes context
        ctx = data[max(0,idx-16):idx+48]
        h = ' '.join(f'{b:02x}' for b in ctx[:32])
        a = ''.join(chr(b) if 32 <= b < 127 else '.' for b in ctx)
        print(f"  context: {h}")
        print(f"           {a}")
        idx = data.find(s, idx+1)

# Find all occurrences
print("\nSearching for all 'Ninjutsu' occurrences...")
idx = data.find(b'Ninjutsu')
count = 0
while idx != -1:
    count += 1
    idx = data.find(b'Ninjutsu', idx+1)
print(f"Total 'Ninjutsu' occurrences: {count}")

# ========== 6. Check for encryption signatures ==========
print("\n" + "=" * 60)
print("6. Encryption signature search")
print("=" * 60)

# Search for known encryption signatures
signatures = {
    'AES': b'AES',
    'Salsa20': b'Salsa20',  
    'SALSA20': b'SALSA20',
    'ChaCha20': b'ChaCha20',
    'CHACHA20': b'CHACHA20',
    'XXTEA': b'XXTEA',
    'xxtea': b'xxtea',
    'XOR': b'XOR',
    'encrypt': b'encrypt',
    'Encrypt': b'Encrypt',
    'decrypt': b'decrypt',
    'Decrypt': b'Decrypt',
    'obfuscate': b'obfuscate',
    'Obfuscate': b'Obfuscate',
    'cipher': b'cipher',
    'Cipher': b'Cipher',
    'tea_key': b'tea',
    'RC4': b'RC4',
    'rc4': b'rc4',
    'Blowfish': b'Blowfish',
    'Twofish': b'Twofish',
    'Serpent': b'Serpent',
    'CAST': b'CAST',
    'Camellia': b'Camellia',
    'AES/CBC': b'AES/CBC',
    'PBKDF2': b'PBKDF2',
    'MD5': b'MD5',
    'SHA256': b'SHA256',
    'SHA1': b'SHA1',
}

for name, sig in signatures.items():
    idx = data.find(sig)
    if idx != -1:
        print(f"Found '{name}' at offset {idx}")

# ========== 7. Check high-entropy regions ==========
print("\n" + "=" * 60)
print("7. Entropy analysis (sampling)")
print("=" * 60)
# Sample entropy at various regions
import math

def entropy(sample):
    if len(sample) == 0:
        return 0
    freq = [0] * 256
    for b in sample:
        freq[b] += 1
    e = 0.0
    for f in freq:
        if f > 0:
            p = f / len(sample)
            e -= p * math.log2(p)
    return e / 8.0  # normalized 0-1

# Check entropy at key locations
checks = [
    ("Main bundle header (4KB)", data[:4096]),
    ("zlsioh.dat header", dat[:512]),
    ("zlsioh.dat zlib start", dat[0x60:0x60+512]),
    ("Ninjutsu Archive start", data[offsets[0]:offsets[0]+512] if len(offsets) > 0 else None),
    ("Bundle 0 first 4KB", data[offsets[0]:offsets[0]+4096] if len(offsets) > 0 else None),
    ("Bundle 1 first 4KB", data[offsets[1]:offsets[1]+4096] if len(offsets) > 1 else None),
    ("Bundle 100 first 256B", data[offsets[100]:offsets[100]+256] if len(offsets) > 100 else None),
    ("Offset ~399MB", data[399*1024*1024:399*1024*1024+4096]),
    ("Offset ~800MB", data[800*1024*1024:800*1024*1024+4096]),
    ("Offset ~1.2GB", data[1200*1024*1024:1200*1024*1024+4096]),
]

for name, sample in checks:
    if sample:
        e = entropy(sample)
        print(f"  {name}: entropy = {e:.3f} {'HIGH' if e > 0.9 else 'MEDIUM' if e > 0.7 else 'LOW'}")

print("\nAnalysis complete.")
