import struct, zlib, os, sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ========== Proper UnityFS header parsing ==========
print("=" * 60)
print("Proper UnityFS header parsing")
print("=" * 60)

with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    raw = f.read(256)

# Hex of first 64 bytes
for i in range(0, 64, 16):
    hex_part = ' '.join(f'{b:02x}' for b in raw[i:i+16])
    ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in raw[i:i+16])
    print(f'{i:06x}: {hex_part:<48} {ascii_part}')

# Parse UnityFS properly
# bytes 0-5: "UnityFS" (6 bytes)
# byte 6: format version (1 byte) - usually 0x00 or 0x06  
# byte 7: padding (1 byte)
# bytes 8-11: bundle version (uint32) - 0x08 = 8 for Unity 5+
# bytes 12+: null-terminated player version string
# then: null-terminated engine version string

offset = 0
sig = raw[0:6].decode('ascii')
fmt_byte = raw[6]
pad = raw[7]
ver = struct.unpack_from('<I', raw, 8)[0]
print(f"\nSignature: '{sig}'")
print(f"Format byte: {fmt_byte}")
print(f"Bundle version: {ver}")

# Read player version (null-terminated string starting at offset 12)
pos = 12
player_ver = b""
while pos < len(raw) and raw[pos] != 0:
    player_ver += bytes([raw[pos]])
    pos += 1
if raw[pos] == 0:
    pos += 1  # skip null
print(f"Player version: '{player_ver.decode('ascii', errors='replace')}'")

# Read engine version
engine_ver = b""
while pos < len(raw) and raw[pos] != 0:
    engine_ver += bytes([raw[pos]])
    pos += 1
if raw[pos] == 0:
    pos += 1  # skip null
print(f"Engine version: '{engine_ver.decode('ascii', errors='replace')}'")
print(f"Position after strings: {pos} (0x{pos:x})")

# Align to 16-byte boundary
aligned = (pos + 15) & ~15
print(f"Aligned position: {aligned} (0x{aligned:x})")
padding = aligned - pos
print(f"Padding bytes: {padding}")

if padding > 0:
    pos = aligned

# Read the bundle header block
total_size = struct.unpack_from('<Q', raw, pos)[0]
comp_hdr_size = struct.unpack_from('<I', raw, pos+8)[0]
decomp_hdr_size = struct.unpack_from('<I', raw, pos+12)[0]
flags = struct.unpack_from('<I', raw, pos+16)[0]

print(f"\nBundle header (at offset 0x{pos:x}):")
print(f"  Total bundle size: {total_size}")
print(f"  Compressed header size: {comp_hdr_size}")
print(f"  Decompressed header size: {decomp_hdr_size}")
print(f"  Flags: {flags:#010x}")

# Parse compression type
comp_type = (flags >> 6) & 0x3F
print(f"  Compression type (bits 6-10): {comp_type} (0=none, 1=LZMA, 2=LZ4, 3=LZ4HC)")

data_offset = pos + 20 + comp_hdr_size
print(f"  Estimated data offset: {data_offset} (0x{data_offset:x})")

# Read the compressed header block
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    f.seek(pos + 20)  # skip bundle header
    hdr_compressed = f.read(comp_hdr_size)

print(f"\nHeader block raw ({len(hdr_compressed)} bytes):")
for i in range(0, min(len(hdr_compressed), 64), 16):
    hex_part = ' '.join(f'{b:02x}' for b in hdr_compressed[i:i+16])
    ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in hdr_compressed[i:i+16])
    print(f'{i:06x}: {hex_part:<48} {ascii_part}')

# Try LZ4 decompression (block format)
hdr_decompressed = None
if comp_hdr_size != decomp_hdr_size:
    try:
        import lz4.block
        hdr_decompressed = lz4.block.decompress(hdr_compressed, decomp_hdr_size)
        print(f"\nLZ4 block decompressed: {len(hdr_decompressed)} bytes")
    except Exception as e:
        print(f"\nLZ4 block failed: {e}")
        try:
            # Try with different settings
            import lz4
            hdr_decompressed = lz4.block.decompress(hdr_compressed, uncompressed_size=decomp_hdr_size)
            print(f"LZ4 (alt) decompressed: {len(hdr_decompressed)} bytes")
        except Exception as e2:
            print(f"LZ4 alt also failed: {e2}")
    
    # Try LZMA
    if hdr_decompressed is None:
        try:
            import lzma
            hdr_decompressed = lzma.decompress(hdr_compressed)
            print(f"LZMA decompressed: {len(hdr_decompressed)} bytes")
        except Exception as e3:
            print(f"LZMA failed: {e3}")
    
    # Try zlib
    if hdr_decompressed is None:
        try:
            hdr_decompressed = zlib.decompress(hdr_compressed)
            print(f"zlib decompressed: {len(hdr_decompressed)} bytes")
        except:
            pass
    
    # Try raw deflate
    if hdr_decompressed is None:
        try:
            hdr_decompressed = zlib.decompress(hdr_compressed, -zlib.MAX_WBITS)
            print(f"Raw deflate decompressed: {len(hdr_decompressed)} bytes")
        except:
            pass

if hdr_decompressed is not None:
    print(f"\nDecompressed header block first 128 bytes:")
    for i in range(0, min(len(hdr_decompressed), 128), 16):
        hex_part = ' '.join(f'{b:02x}' for b in hdr_decompressed[i:i+16])
        ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in hdr_decompressed[i:i+16])
        print(f'{i:06x}: {hex_part:<48} {ascii_part}')
    
    if len(hdr_decompressed) >= 4:
        entry_count = struct.unpack_from('<I', hdr_decompressed, 0)[0]
        print(f"\nEntry count: {entry_count}")
        if 0 < entry_count < 100000:
            pos_h = 4
            print(f"\nFirst 10 directory entries:")
            for i in range(min(entry_count, 10)):
                if pos_h + 22 > len(hdr_decompressed):
                    break
                off, sz = struct.unpack_from('<QQ', hdr_decompressed, pos_h)
                type_id, flags_h = struct.unpack_from('<IH', hdr_decompressed, pos_h + 16)
                try:
                    name_end = hdr_decompressed.index(b'\x00', pos_h + 18)
                except:
                    break
                name = hdr_decompressed[pos_h+18:name_end].decode('ascii', errors='replace')
                print(f"  [{i}] off={off:12d} sz={sz:12d} type={type_id:4d} flags={flags_h:#06x} '{name}'")
                pos_h = name_end + 1
else:
    print("\nCould not decompress header block")

# ========== Check for custom compression signature ==========
print("\n" + "=" * 60)
print("Custom compression/encryption check")
print("=" * 60)

# The flags compression type = 12 is non-standard
# This could mean:
# 1. The header is encrypted with a custom algorithm before compression
# 2. The compression is custom
# 3. The flags field is not what we think

# Check if the raw compressed data has any recognizable header
print(f"Raw compressed header first 4 bytes: {hdr_compressed[:4].hex()}")
print(f"Raw compressed header bytes 4-8: {hdr_compressed[4:8].hex()}")

# Check for LZ4 magic (0x184D2204 in little endian)
lz4_magic = struct.pack('<I', 0x184D2204)
if hdr_compressed[:4] == lz4_magic:
    print("LZ4 frame format detected!")
else:
    # LZ4 block format has no magic, just data
    pass

# Check for LZMA properties byte
if hdr_compressed[0] < 0x10:  # LZMA properties (5C, 5D, etc.)
    print(f"LZMA properties byte: {hdr_compressed[0]:02x}")

# Check zlib magic
if hdr_compressed[0] == 0x78 and hdr_compressed[1] in [0x01, 0x5E, 0x9C, 0xDA]:
    print("zlib magic detected!")

# Brute-force test for single-byte XOR on header
print("\nTesting XOR on compressed header bytes...")
# If the header is XOR-encrypted with a single byte before compression,
# XOR the file data and try decompression
test_data = hdr_compressed[:min(len(hdr_compressed), 100)]
for key in range(256):
    xored = bytes([b ^ key for b in test_data])
    # Check if zlib magic appears after XOR
    if xored[0] == 0x78 and xored[1] in [0x01, 0x5E, 0x9C, 0xDA]:
        print(f"XOR key 0x{key:02x}: zlib magic appears!")
        # Try full decompress
        full_xored = bytes([b ^ key for b in hdr_compressed])
        try:
            dec = zlib.decompress(full_xored)
            print(f"  SUCCESS: zlib decompressed to {len(dec)} bytes!")
            for i in range(0, min(len(dec), 128), 16):
                hex_part = ' '.join(f'{b:02x}' for b in dec[i:i+16])
                ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in dec[i:i+16])
                print(f'  {i:06x}: {hex_part:<48} {ascii_part}')
        except:
            pass

# ========== zlsioh.dat detailed format analysis ==========
print("\n" + "=" * 60)
print("zlsioh.dat - possible key file analysis")
print("=" * 60)

with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()

dec = zlib.decompress(dat[0x60:])

# The decompressed data appears to be a serialized structure
# 0x8a = 138 entries?
# Let me look for byte patterns that suggest array-of-struct

# Check if this could be a Unity **SerializedFile** or **TypeTree** header
# The pattern 00 00 00 00 18 00 00 00 01 00 01 00 01 00 00 00 
# looks like it could be a serialized type descriptor

# Check for Unity serialized file magic: 00 00 00 00 00 00 00 00 1E 00 01 00
print("Checking if decompressed data is a Unity serialized file...")
# Unity serialized files start with metadata size + data size
# or with a type tree

# Check if it has a valid type tree
# First 4 bytes could be entry count for something
entry_count = struct.unpack_from('<I', dec, 0)[0]
print(f"First uint32 (possible entry count): {entry_count}")

# Look for the common Unity type tree header pattern
# 1E 00 01 00 = 30 version, 1 revision? Actually "1E 00 01 00" is:
# 0x1E = 30 (type tree version?)
# 0x0001 = 1

# Check for the pattern at offset 4
print(f"Bytes at offset 4-8: {dec[4:8].hex()} => uint32={struct.unpack_from('<I', dec, 4)[0]}")

# The data at offset 8 onwards has a repeating pattern:
# 56 00 00 00 = 86 (some count)
# 01 00 01 00 = type?
# 00 00 00 00 = padding
# 18 00 00 00 = 24
# 01 00 01 00
# 01 00 00 00 = flags?
# 00 00 00 00
# 04 00 00 00 = 4
# 70 10 f5 01 = 0x01f51070 = 32837744
# 00 00 0e 00 = 0x000e0000 = 917504

# This pattern is repeated: 56, 4c, etc. - these could be type IDs or sizes
# Let me extract as pairs of (flag, value)

print("\nPossible structure (4-byte aligned fields):")
for i in range(0, min(len(dec), 200), 4):
    v = struct.unpack_from('<I', dec, i)[0]
    print(f"  [{i:4d}] 0x{v:08x} ({v})", end="")
    # Try as float
    import struct
    try:
        f_val = struct.unpack_from('<f', dec, i)[0]
        if not (abs(f_val) > 1e30):
            print(f"  float={f_val:.6f}", end="")
    except:
        pass
    print()

# Check for AES keys (16, 24, or 32 byte sequences with high entropy)
print("\nSearching for potential key material in zlsioh.dat:")
# AES-128: 16 bytes, AES-192: 24 bytes, AES-256: 32 bytes
# Salsa20/ChaCha20: 32 bytes key + 8 bytes nonce

# Scan for 32-byte high-entropy sequences
for pos in range(0, len(dec) - 32, 4):
    chunk = dec[pos:pos+32]
    unique = len(set(chunk))
    if unique >= 28:  # high entropy
        # Check if it's all printable ASCII (not a key)
        printable = sum(1 for b in chunk if 32 <= b < 127)
        if printable < 20:
            print(f"  Potential key at offset {pos}: {chunk[:16].hex()}...")

# ========== header_script.bin - understand the binary format ==========
print("\n" + "=" * 60)
print("header_script.bin binary format - final analysis")
print("=" * 60)

with open('export/header_script.bin', 'rb') as f:
    hs = f.read()

# After 4-byte header (01 00 2c 11 = version=1, count=0x112c=4396?)
# the data has ed b2 markers that are LEB128 continuation bytes

# Format seems to be:
# header(4) + repeated entries of: [LEB128...] + [relative_offset(1)] + [string] + [nul] + ...

# Let me look at the actual sizes in the file
print(f"File size: {len(hs)} bytes")
print(f"Header: {hs[:4].hex()}")

# Check if first uint32 = entry count
count = struct.unpack_from('<I', hs, 0)[0]
print(f"As uint32 LE: {count}")

# Or if it's two uint16 values
v1, v2 = struct.unpack_from('<HH', hs, 0)
print(f"As uint16 pair: v1={v1}, v2={v2}")

# The file seems to be a structured index with path->GUID mappings
# Path strings: "music_sound_skill01..."
# Bundle reference: "%GUID.data" 
# Another GUID: " SECONDGUID"
# These are separated by LEB128 encoded values

# Let me just extract all path+GUID pairs
print("\nExtracting path/GUID pairs:")
strings = []
pos = 0
while pos < len(hs):
    # Skip LEB128 bytes and control bytes
    while pos < len(hs) and (hs[pos] >= 0x80 or hs[pos] == 0x00):
        pos += 1
    if pos >= len(hs):
        break
    # Collect string until null
    start = pos
    while pos < len(hs) and hs[pos] != 0:
        pos += 1
    if pos > start:
        s = hs[start:pos].decode('ascii', errors='replace')
        if len(s) > 3 and all(32 <= ord(c) < 127 or ord(c) == 0 for c in s):
            strings.append(s)
    if pos < len(hs) and hs[pos] == 0:
        pos += 1

print(f"Total strings found: {len(strings)}")
print("First 20 strings:")
for i, s in enumerate(strings[:20]):
    print(f"  [{i}] '{s}'")

# Look for pattern: path, then %GUID.data, then GUID, then ...
# This should be groups of 3 strings
print(f"\nGrouped entries (path, data_file, guid):")
for i in range(0, min(len(strings), 60), 3):
    if i+2 < len(strings):
        grp = strings[i:i+3]
        # Check if it matches expected format
        if grp[1].startswith('%') and grp[1].endswith('.data') and len(grp[2]) >= 32:
            print(f"  [{i//3}] path='{grp[0]}'")
            print(f"       file='{grp[1]}'")
            print(f"       guid='{grp[2]}'")
        elif grp[0].startswith('%') and grp[0].endswith('.data'):
            # Maybe offset by 1
            pass

print("\nAnalysis complete.")
