import struct, zlib, os, sys

# Fix encoding for Windows console
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ========== 1. Continue header_script.bin analysis ==========
print("=" * 60)
print("header_script.bin - format analysis")
print("=" * 60)
with open('export/header_script.bin', 'rb') as f:
    hs = f.read()

# The ed b2 pattern appears 5884 times
# Let me understand: these are LEB128-encoded ints where ed b2 are continuation bytes
# But actually, let me check if it's a simpler format
# The values: ed=237=0xED=11101101, b2=178=0xB2=10110010
# Both have bit 7 set (continuation bit in LEB128)
# After ed b2, the next byte is the data byte (bit 7 = 0 in most cases)

# Let me check the distribution of bytes after ed b2
positions = []
pos = 0
while True:
    idx = hs.find(b'\xed\xb2', pos)
    if idx == -1:
        break
    positions.append(idx)
    pos = idx + 2

print(f"Number of \\xed\\xb2 markers: {len(positions)}")

# Check the byte following each ed b2 sequence
following = [hs[p+2] for p in positions if p+2 < len(hs)]
from collections import Counter
freq = Counter(following)
print(f"\nBytes following \\xed\\xb2 (top 20):")
for byte, count in freq.most_common(20):
    print(f"  0x{byte:02x} ({chr(byte) if 32 <= byte < 127 else '.'}): {count} times")

# The ed b2 bytes ARE the LEB128 continuation bytes!
# In LEB128: 0xed = 11101101 -> value_bits = 1101101 (0x6D) + continuation
#             0xb2 = 10110010 -> value_bits = 0110010 (0x32) + continuation
# This means ed b2 X where X is another continuation or the final byte

# Let me decode the full stream as LEB128 starting from different offsets
def decode_uleb128_stream(data, start, max_count=10):
    pos = start
    results = []
    for _ in range(max_count):
        if pos >= len(data):
            break
        val = 0
        shift = 0
        while pos < len(data):
            byte = data[pos]
            val |= (byte & 0x7F) << shift
            pos += 1
            if not (byte & 0x80):
                break
            shift += 7
        results.append(val)
    return results, pos

# Try to parse the first few entries
print("\n\nFull header_script.bin structure:")
print("Header bytes: 01 00 2c 11")

# After header, the stream seems to be: LEB128-encoded lengths + strings
# Let me try to parse the whole file
pos = 4
entry_count = 0
parsed_entries = []

while pos < len(hs) and entry_count < 20:
    # Read LEB128 sequence until we hit a printable ASCII byte
    leb_vals = []
    orig_pos = pos
    while pos < len(hs) and hs[pos] >= 0x20:  # if it starts with ASCII, it's a string
        break
    while pos < len(hs) and hs[pos] >= 0x80:
        leb_vals.append(hs[pos])
        pos += 1
    # If we found LEB128 bytes, decode them
    if leb_vals:
        # Decode as one or more ULEB128 values
        dec_pos = orig_pos
        vals = []
        while dec_pos < pos:
            val = 0
            shift = 0
            while dec_pos < pos or (dec_pos < len(hs) and hs[dec_pos] >= 0x80):
                byte = hs[dec_pos]
                val |= (byte & 0x7F) << shift
                dec_pos += 1
                if not (byte & 0x80):
                    break
                shift += 7
            if dec_pos <= pos:
                vals.append(val)
        if not vals:
            vals = [struct.unpack_from('<I', hs, orig_pos)[0]]
        leb_info = f"LEB128={vals}"
    else:
        # Read a possible length byte (0x00-0x1F range)
        if pos < len(hs) and hs[pos] < 0x20:
            len_byte = hs[pos]
            pos += 1
            leb_info = f"ctrl=0x{len_byte:02x}"
        else:
            leb_info = ""
    
    # Read null-terminated string
    if pos < len(hs):
        if hs[pos] == 0:
            pos += 1
            s = ""
        else:
            end = hs.index(b'\x00', pos) if b'\x00' in hs[pos:pos+500] else min(pos+500, len(hs))
            s = hs[pos:end].decode('ascii', errors='replace')
            pos = end + 1
        parsed_entries.append((leb_info, s))
        print(f"  Entry {entry_count}: {leb_info} str='{s}'")
        entry_count += 1
    else:
        break

# Check if the format is actually: [leb128_string_length][string_data][leb128...]
# with the ed b2 being length encodings for the previous string

# ========== 2. Parse the UnityFS main bundle header fully ==========
print("\n" + "=" * 60)
print("Main bundle UnityFS header parsing")
print("=" * 60)

with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    # Read signature
    sig = f.read(6).decode('ascii')
    fmt = struct.unpack('<H', f.read(2))[0]
    ver = struct.unpack('<I', f.read(4))[0]
    
    player_ver = b""
    while True:
        b = f.read(1)
        if b == b'\x00' or b == b'':
            break
        player_ver += b
    
    engine_ver = b""
    while True:
        b = f.read(1)
        if b == b'\x00' or b == b'':
            break
        engine_ver += b
    
    # Align to 16 bytes
    pos = f.tell()
    aligned = (pos + 15) & ~15
    f.read(aligned - pos)
    
    # Bundle header block
    total_size = struct.unpack('<Q', f.read(8))[0]
    comp_hdr_size = struct.unpack('<I', f.read(4))[0]
    decomp_hdr_size = struct.unpack('<I', f.read(4))[0]
    flags = struct.unpack('<I', f.read(4))[0]
    
    print(f"Signature: {sig}")
    print(f"Format: {fmt}")
    print(f"Version: {ver}")
    print(f"Player version: {player_ver.decode('ascii', errors='replace')}")
    print(f"Engine version: {engine_ver.decode('ascii', errors='replace')}")
    print(f"Total bundle size: {total_size}")
    print(f"Compressed header size: {comp_hdr_size}")
    print(f"Decompressed header size: {decomp_hdr_size}")
    print(f"Flags: {flags:#x}")
    
    compression = (flags >> 6) & 0x3F
    print(f"Compression type: {compression} (0=none, 1=LZMA, 2=LZ4, 3=LZ4HC)")
    
    print(f"\nData section offset (estimated): {f.tell()} + {comp_hdr_size} = {f.tell() + comp_hdr_size}")
    
    # Read header block
    hdr_data = f.read(comp_hdr_size)
    
    # Try decompressing if compressed
    if comp_hdr_size != decomp_hdr_size:
        # Try various decompression
        if compression == 2 or compression == 3:
            try:
                import lz4.block
                hdr_data = lz4.block.decompress(hdr_data, decomp_hdr_size)
                print(f"LZ4 decompressed header: {len(hdr_data)} bytes")
            except:
                print(f"LZ4 decompression failed, using raw data")
        elif compression == 1:
            try:
                import lzma
                hdr_data = lzma.decompress(hdr_data)
                print(f"LZMA decompressed header: {len(hdr_data)} bytes")
            except:
                print(f"LZMA decompression failed")
    else:
        print(f"Header data: {len(hdr_data)} bytes (uncompressed)")
    
    # Parse header block entries
    print(f"\nHeader block first 64 bytes:")
    for i in range(0, min(len(hdr_data), 64), 16):
        hex_part = ' '.join(f'{b:02x}' for b in hdr_data[i:i+16])
        ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in hdr_data[i:i+16])
        print(f'{i:06x}: {hex_part:<48} {ascii_part}')
    
    if len(hdr_data) >= 4:
        entry_count = struct.unpack_from('<I', hdr_data, 0)[0]
        print(f"\nHeader block entry count: {entry_count}")
        
        # Parse directory entries
        if 0 < entry_count < 50000:
            pos_h = 4
            print(f"\nFirst 20 directory entries:")
            for i in range(min(entry_count, 20)):
                if pos_h + 22 > len(hdr_data):
                    break
                off, sz = struct.unpack_from('<QQ', hdr_data, pos_h)
                type_id, flags_h = struct.unpack_from('<IH', hdr_data, pos_h + 16)
                # name is null-terminated
                try:
                    name_end = hdr_data.index(b'\x00', pos_h + 18)
                except:
                    break
                name = hdr_data[pos_h+18:name_end].decode('ascii', errors='replace')
                print(f"  [{i:3d}] off={off:12d} sz={sz:12d} type={type_id:4d} flags={flags_h:#06x} name='{name}'")
                pos_h = name_end + 1
                if pos_h >= len(hdr_data):
                    break

# ========== 3. Analyze the zlsioh.dat decompressed data more ==========
print("\n" + "=" * 60)
print("zlsioh.dat decompressed analysis")
print("=" * 60)

with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()

dec = zlib.decompress(dat[0x60:])

# Parse structure - looks like it might be a serialized array
# 8a 00 00 00 = 138 entries?
# 01 00 00 00 = version 1?
# 56 00 00 00 = 86
# 01 00 01 00 = type?
# then repeating pattern of:
# 00 00 00 00 (4 bytes align)
# 18 00 00 00 (24)
# 01 00 01 00
# 01 00 00 00
# 00 00 00 00
# 04 00 00 00
# 70 10 f5 01 (32810096?)
# 00 00 0e 00
# 01 00 00 00
# ...

# Let me extract all values and try to find structure
print(f"Decompressed size: {len(dec)} bytes")
print(f"First 256 bytes structure:")
pos = 0
while pos < min(len(dec), 256):
    row = min(16, len(dec) - pos)
    hex_part = ' '.join(f'{b:02x}' for b in dec[pos:pos+row])
    ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in dec[pos:pos+row])
    vals = []
    for offset in range(0, row, 4):
        if pos + offset + 4 <= len(dec):
            v = struct.unpack_from('<I', dec, pos+offset)[0]
            vals.append(f"{v}")
    print(f'{pos:06x}: {hex_part:<48} {ascii_part}  [{",".join(vals)}]')
    pos += row

# ========== 4. Check for specific CN encryption patterns ==========
print("\n" + "=" * 60)
print("Chinese game encryption pattern detection")
print("=" * 60)

with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

# Pattern 1: XOR key derived from filename
# Many CN games use XOR where the key is derived from the bundle name
# Let me test with common keys

# Check the first few bytes of the header for any obfuscation pattern
# If bundles ARE XOR-encrypted, we'd see non-"UnityFS" first bytes
# But we found all 8788 bundles start with "UnityFS"

# Pattern 2: Check for LZ4/LZMA compression with custom header
# Pattern 3: Check for AES-CBC with IV prepended

# Let me look for the encrypted subset bundles mentioned by the user
# The user said "8788 nested UnityFS bundles concatenated together"
# But the UnityFS count is 8788, and they ALL start with UnityFS header
# This means either:
# 1. No per-bundle encryption is used
# 2. The encryption was already removed during extraction
# 3. Only SOME bundles are encrypted

# Let me check if there's a bundle that DOESN'T start with UnityFS
# by looking for gaps in the scan

# Let me scan for bundles by their STRUCUTRE rather than magic
# If bundles are XOR-encrypted with a single-byte key, we can detect it

print("Testing all 8788 bundles for non-standard headers...")
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

# Find all UnityFS
unix_offsets = []
pos = 0
while True:
    idx = data.find(b'UnityFS', pos)
    if idx == -1:
        break
    unix_offsets.append(idx)
    pos = idx + 1

# For each bundle, check that bytes before UnityFS are valid (previous bundle ends here)
# If there's data between bundles that doesn't belong, it might be encrypted bundles
print(f"Found {len(unix_offsets)} UnityFS headers")
print(f"File size: {len(data)} bytes")

# Check the last ~100MB for any non-UnityFS data
# The user said UnityFS bundles start at ~1349 MB
# But we found bundles starting at offset 0!
# So the file IS the first UnityFS bundle, which CONTAINS the others

# Check file offset 1349MB area
mb1349 = 1349 * 1024 * 1024
if mb1349 < len(data):
    print(f"\nData around 1349MB:")
    seg = data[mb1349:mb1349+128]
    for i in range(0, len(seg), 16):
        hex_part = ' '.join(f'{b:02x}' for b in seg[i:i+16])
        ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in seg[i:i+16])
        print(f'{mb1349+i:010x}: {hex_part:<48} {ascii_part}')

# Check if there's an additional index after the main UnityFS header data
# that lists the sub-bundle offsets
# Find the first bundle at non-zero offset that starts near 1349MB
print(f"\nBundles near 1349MB:")
for off in unix_offsets:
    if abs(off - mb1349) < 1000000:
        print(f"  Bundle at offset {off} ({off/1024/1024:.2f} MB)")

# ========== 5. Check for obfuscated bundles (without UnityFS magic) ==========
print("\n" + "=" * 60)
print("Scanning for potential obfuscated bundles")
print("=" * 60)

# Common Unity bundle magic bytes:
# UnityFS, UnityWeb, Web, etc.
# If bundles are XOR-encrypted with a single key, we can test
# the first 7 bytes against known keys

# Test: look for blocks of data between known UnityFS bundles
# that might be encrypted bundles we're missing
for i in range(min(5, len(unix_offsets)-1)):
    gap_start = unix_offsets[i] + 8  # after UnityFS header
    gap_end = unix_offsets[i+1]
    if gap_end > gap_start:
        gap_data = data[gap_start:gap_end]
        # Check if this looks like more data or just padding
        if len(gap_data) > 100 and len(set(gap_data[:64])) > 10:
            # Could be more data (not just zeros/padding)
            pass

# Look for UnityFS-like patterns with single-byte XOR
print("Testing XOR decryption of first bytes at various offsets...")
test_offsets = list(range(0, min(100000, len(data)), 1024))
for off in test_offsets[:50]:
    test_bytes = data[off:off+7]
    for key in [0x55, 0xAA, 0xFF, 0x6C, 0x37, 0x13, 0x87]:
        xored = bytes([b ^ key for b in test_bytes])
        if xored == b'UnityFS':
            print(f"  XOR key 0x{key:02x} reveals UnityFS at offset {off}")

# Check for the common Chinese game pattern: XOR with bundle index
# but we already saw all bundles have plain UnityFS headers

# Check directory entries in main bundle for Archive or encryption references
print("\nChecking if main bundle header has any encryption indicators...")
# The main bundle header entries should list sub-bundles
print("Searching for any encryption-related strings across the entire file...")
keywords = [b'encrypt', b'Encrypt', b'decrypt', b'Decrypt', b'obfus', b'Obfus', b'XOR', b'xor', b'AES', b'aes', b'tea', b'TEA', b'key\x00']
for kw in keywords:
    idx = data.find(kw)
    if idx != -1:
        context = data[max(0,idx-1):idx+len(kw)+1]
        print(f"  '{kw.decode('ascii', errors='replace')}' at offset {idx}: context={context.hex()}")

print("\nAnalysis complete.")
