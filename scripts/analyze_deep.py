import struct, zlib, os

# ========== 1. zlsioh.dat - full decompression ==========
print("=" * 60)
print("zlsioh.dat - decompressed content analysis")
print("=" * 60)
with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()

# Parse header more carefully
# 01 06 03 00 17 00 00 00
h = dat[0:8]
print(f"Header bytes: {h.hex()}")

# Try parsing as: version(2) + type(2) + count(4) ?
v1, v2, count = struct.unpack_from('<HHI', dat, 0)
print(f"Header parse: v1={v1}, v2={v2}, count={count}")

# The TLV entries
pos = 8
entries = []
while pos < 0x60:
    if pos + 4 > len(dat):
        break
    t = struct.unpack_from('<H', dat, pos)[0]
    l = struct.unpack_from('<H', dat, pos+2)[0]
    if l == 0:
        print(f"  TLV[{len(entries)}] type={t:#06x} len={l}")
        pos += 4
        continue
    val = dat[pos+4:pos+4+l]
    ascii_v = ''.join(chr(b) if 32 <= b < 127 else '.' for b in val[:64])
    print(f"  TLV[{len(entries)}] type={t:#06x} len={l} val(hex)={val[:32].hex()} ascii='{ascii_v}'")
    entries.append((t, l, val))
    pos += 4 + l
    if pos >= 0x60:
        break

print(f"\n  Total TLV entries before zlib: {len(entries)}")
print(f"  Zlib starts at offset 0x60 ({dat[0x60]:02x} {dat[0x61]:02x})")

# Decompress and analyze
dec = zlib.decompress(dat[0x60:])
print(f"\n  Decompressed size: {len(dec)} bytes")
print(f"  First 32 bytes: {dec[:32].hex()}")

# The decompressed data seems to be another structured binary
# First bytes: 8a 00 00 00 01 00 00 00 56 00 00 00 ...
# This looks like an index with (type, count, size) entries
print(f"\n  Decompressed header parse:")
pos = 0
for i in range(20):
    if pos + 4 > len(dec):
        break
    val = struct.unpack_from('<I', dec, pos)[0]
    context = dec[pos:pos+8].hex()
    print(f"    [{i}] offset={pos:#06x}: value={val} (0x{val:x}) context={context}")
    pos += 4
    if val == 0 and pos >= 0x10:
        break

# ========== 2. header_script.bin detailed analysis ==========
print("\n" + "=" * 60)
print("header_script.bin - format analysis")
print("=" * 60)
with open('export/header_script.bin', 'rb') as f:
    hs = f.read()

# The ed b2 pattern appears 5884 times - probably LEB128 continuation bytes
# Let me understand the format better
# It seems like: header(4) + entries with (LEB128+string+LEB128+string+...) pattern

# Look at the structure: the strings are paths (like "music_sound_skill01...")
# followed by "%GUID.data" (the bundle filename) 
# followed by " SECONDGUID" (another reference)
# The ed b2 markers seem to encode offsets or deltas

# Let me look for the pattern more carefully
print("Entry structure analysis (first entry):")
# After header (4 bytes), we have LEB128 values
# Looking at bytes 4-50:
relevant = hs[4:80]
print(f"  Raw bytes 4-80: {relevant.hex()}")
print(f"  ASCII: {''.join(chr(b) if 32 <= b < 127 else '.' for b in relevant)}")

# The ed b2 values seem to be 3-byte sequences: ed b2 XX
# where ed b2 are the continuation markers (upper bit set)
# And XX is the data byte
# In LEB128: ed = 11101101, b2 = 10110010 - both have continuation bit set

# Actually wait - let me think about this differently
# Let me just find the first string entry boundary

idx = hs.find(b'music_sound')
print(f"\n  First path string at offset: {idx}")
print(f"  Bytes before path: {hs[idx-20:idx].hex()}")

# Parse the format: it seems like
# [LEB128 encoded string lengths/offsets] + [path string] + [LEB128 marker] + [%GUID.data string] + [LEB128 marker] + [ GUID string] + [LEB128 markers...]

# Let me look at a few entries in sequence
print("\nFirst 3 entries parsed:")
pos = 4
for entry in range(5):
    if pos >= len(hs):
        break
    # Skip LEB128 values until we hit a string (printable ASCII)
    while pos < len(hs) and (hs[pos] < 0x20 or hs[pos] > 0x7e):
        # Could be LEB128 sequences  
        leb_vals = []
        orig_pos = pos
        while pos < len(hs) and hs[pos] >= 0x80:
            leb_vals.append(hs[pos])
            pos += 1
        if pos < len(hs) and hs[pos] < 0x20:
            leb_vals.append(hs[pos])
            pos += 1
        if leb_vals:
            print(f"  LEB128 sequence at {orig_pos}: {[hex(v) for v in leb_vals]}")
        elif pos < len(hs):
            break
    if pos >= len(hs):
        break
    # Read string
    end = hs.index(b'\x00', pos) if b'\x00' in hs[pos:pos+200] else pos + 200
    s = hs[pos:end]
    print(f"  String at {pos}: '{s.decode('ascii', errors='replace')}'")
    pos = end + 1

# Check for XOR encryption on string content
print("\n  Checking if strings are XOR obfuscated...")
# The strings in header_script.bin are plaintext, so no XOR obfuscation

# ========== 3. Check Ninjutsu Archive structure ==========
print("\n" + "=" * 60)
print("Ninjutsu Archive structure")
print("=" * 60)
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    f.seek(419144200)
    data = f.read(4096)

# Print from 40 bytes before the first "Ninjutsu" to see the structure
print("Ninjutsu Archive raw context (offset 419144200):")
for i in range(0, len(data), 16):
    hex_part = ' '.join(f'{b:02x}' for b in data[i:i+16])
    ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in data[i:i+16])
    offset = 419144200 + i
    print(f'{offset:010x}: {hex_part:<48} {ascii_part}')

# ========== 4. Search for encryption-related patterns ==========
print("\n" + "=" * 60)
print("Searching for encryption-related data")
print("=" * 60)
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

# Look for common Chinese game protection patterns
# Many Chinese Unity games use:
# - XOR with a key derived from the bundle name
# - AES-128-CBC with hardcoded key
# - XXTEA
# - Custom XOR/rolling XOR

# Check for XXTEA signature (delta constant 0x9e3779b9)
target = struct.pack('<I', 0x9e3779b9)
idx = data.find(target)
print(f"XXTEA delta (0x9e3779b9): found at {idx}" if idx >= 0 else "XXTEA delta: NOT found")

target_be = struct.pack('>I', 0x9e3779b9)
idx = data.find(target_be)
print(f"XXTEA delta BE: found at {idx}" if idx >= 0 else "XXTEA delta BE: NOT found")

# Check for Salsa20 constants ("expand 32-byte k" or "expand 16-byte k")
salsa = b'expand 32-byte k'
idx = data.find(salsa)
print(f"Salsa20 'expand 32-byte k': found at {idx}" if idx >= 0 else "Salsa20: NOT found")

salsa16 = b'expand 16-byte k'
idx = data.find(salsa16)
print(f"Salsa20 'expand 16-byte k': found at {idx}" if idx >= 0 else "Salsa20 16-byte: NOT found")

# Check for ChaCha constants
chacha = b'expand 32-byte k'  # same constant
print("(ChaCha20 uses same constant as Salsa20)")

# Look for potential AES keys (32-byte sequences with high entropy)
# Search for "AES" related strings
for sig in [b'AESKey', b'AES_KEY', b'aes_key', b'aesKey', b'encryptionKey', b'EncryptionKey']:
    idx = data.find(sig)
    if idx >= 0:
        ctx = data[idx:idx+64]
        print(f"'{sig.decode()}': found at {idx}, context={ctx[:48].hex()}")

# Search for Salsa20 specifically by finding the sequence of key setup
# Common Salsa20 implementations have "sigma" or "tau" constants
for sig in [b'sigma', b'tau ', b'SIGMA']:
    idx = data.find(sig)
    if idx >= 0:
        print(f"Salsa 'sigma/tau': found at {idx}")

# Check for typical CN Unity game protection: "m_Encrypt" or "m_Decrypt"
for sig in [b'm_Encrypt', b'm_Decrypt', b'Decrypt', b'Encrypt', b'DecryptBytes', b'EncryptBytes']:
    idx = data.find(sig)
    if idx >= 0:
        ctx = ''
        try:
            ctx = data[idx:idx+80]
            ctx_str = ctx.decode('ascii', errors='replace')
            ctx_str = ctx_str.replace('\x00', '.')
        except:
            ctx_str = ctx[:32].hex()
        print(f"'{sig.decode()}': found at {idx}")

# Search for AssetBundle encryption keywords near README or configs
for sig in [b'AssetBundle', b'AssetBundleEncrypt', b'BundleEncrypt', b'BundleDecrypt']:
    idx = data.find(sig)
    if idx >= 0:
        print(f"'{sig.decode()}': found at {idx}")
        
# Search specifically in first ~10MB for obfuscation patterns  
print("\nSearching header region (first 10MB) for encryption relevance...")
header_region = data[:10*1024*1024]
for sig in [b'XOREncrypt', b'XorEncrypt', b'xor_key', b'AES', b'RC4', b'XXTEA', b'obfusc', b'BundleEncrypt']:
    idx = header_region.find(sig)
    if idx >= 0:
        print(f"'{sig.decode()}': found in first 10MB at offset {idx}")

# ========== 5. Check the segment structure around bundle offsets ==========
print("\n" + "=" * 60)
print("Non-UnityFS data check between bundles")
print("=" * 60)

# Check if there's a structure INDEXING the sub-bundles
# Look at offset 0x30 (where UnityFS header has offset to data block)
# UnityFS header structure:
# 0x00: "UnityFS\0\0\0\0" (12 bytes)
# 0x0C: version (4 bytes) = 8 here doesn't work with my initial offset
# Actually let me re-parse UnityFS header correctly

# UnityFS header format:
# Offset  Size  Field
# 0x00    8     signature "UnityFS\0\0\0\0" wait no
# Actually: "UnityFS\0" + version
# Let me check

# From observed data:
# 0x00: 55 6e 69 74 79 46 53 00 = "UnityFS\0" (8 bytes)
# 0x08: 00 00 00 08 = version 8 (4 bytes)
# 0x0C: 35 2e 78 2e 78 00 = "5.x.x\0" (player version string)
# 0x12: 32 30 32 31 2e 33 2e 32 33 66 31 00 = "2021.3.23f1\0" (engine version)
# 0x1F: 00 = padding
# 0x20: 00 00 00 12 = bundle size (low)
# 0x24: 26 a3 00 00 = bundle size (high)
# 0x28: 00 82 00 00 = compressed size (low)
# 0x2C: 00 dd 00 00 = compressed size (high)
# 0x30: 02 43 00 00 = decompressed size (low)
# 0x34: 00 00 00 00 = decompressed size (high)
# 0x38: 00 00 00 00 = flags? 

# Hmm, the sizes don't add up. Let me re-parse:
# At offset 0x20 (32): 
# 0x20-0x27: 00 00 00 12 26 a3 00 00 = bundle size?
# Actually 0x12260000 = 304 native? No, these are not matching

# Let me look at UnityFS format more carefully
# Standard UnityFS:
# offset 0x00: "UnityFS" (6 bytes) + 2 unknown bytes
# offset 0x08: version (int32)
# offset 0x0C: player version string (null-terminated)  
# offset ???: engine version string (null-terminated)
# Then: total file size (int64)
# Then: compressed header size (int32)
# Then: decompressed header size (int32)
# Then: flags (int32)

f = open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb')
header = f.read(64)
f.close()

print(f"\nMain bundle first 64 bytes:")
for i in range(0, 64, 16):
    hex_part = ' '.join(f'{b:02x}' for b in header[i:i+16])
    ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in header[i:i+16])
    print(f'{i:06x}: {hex_part:<48} {ascii_part}')

# Let me properly parse the UnityFS header
# based on the UnityFS spec
# Actually for Unity 5+, the format is:
# "UnityFS" (6) + format(1) + zeros(1) = 8 bytes
# version (uint32) = 0x08 = 8 (at offset 8)
# player version = "5.x.x\0" (at offset 12)  
# engine version = "2021.3.23f1\0" (at offset 19)
# total bundle size (int64) = at offset 32
# offset to data (int32) = at offset 40? or compressed size

# Let me just find the data section offset
# Read the bundle header block
f = open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb')
f.read(256)
# After reading 256 bytes, the header block is over
# Actually need to properly parse

# Let me try different parse based on common UnityFS format
# Version 8 (Unity 2021):
# struct UnityFSHeader {
#   char signature[6]; // "UnityFS"
#   uint8_t format;    // 0
#   uint8_t _pad;      // 0
#   uint32_t version;  // 8
#   char player_version[null_terminated];
#   char engine_version[null_terminated];
#   // There's a bundle header with sizes
#   // Then the bundle data
# }

# Actually with version 8 in Unity 2021, the structure may differ
# Let me try to read the header block more carefully

f.seek(0)
sig = f.read(6)
print(f"\nSignature: {sig}")
format_ver = struct.unpack('<H', f.read(2))[0]
print(f"Format: {format_ver}")
version = struct.unpack('<I', f.read(4))[0]
print(f"Version: {version}")

# Read null-terminated strings
player_ver = b""
while True:
    b = f.read(1)
    if b == b'\x00' or b == b'':
        break
    player_ver += b
print(f"Player version: {player_ver.decode('ascii', errors='replace')}")

engine_ver = b""
while True:
    b = f.read(1)
    if b == b'\x00' or b == b'':
        break
    engine_ver += b
print(f"Engine version: {engine_ver.decode('ascii', errors='replace')}")

# Now at the bundle header block
# For UnityFS, after the strings we have alignment
# Then the bundle header block (compressed or not)

# Read to offset 0x20
pos = f.tell()
print(f"Current position after strings: {pos} (0x{pos:x})")

# The next portion is:
# total_file_size (int64)
# compressed_header_size (int32) 
# decompressed_header_size (int32)
# flags (int32)

aligned_pos = (pos + 15) & ~15  # align to 16
if aligned_pos != pos:
    # skip padding
    pad = aligned_pos - pos
    f.read(pad)
    print(f"Skipped {pad} bytes of padding")

# At offset 32 now
total_size = struct.unpack('<Q', f.read(8))[0]
comp_header_size = struct.unpack('<I', f.read(4))[0]
decomp_header_size = struct.unpack('<I', f.read(4))[0]
flags = struct.unpack('<I', f.read(4))[0]
print(f"\nBundle header block:")
print(f"  Total file size: {total_size}")
print(f"  Compressed header size: {comp_header_size}")
print(f"  Decompressed header size: {decomp_header_size}")
print(f"  Flags: {flags:#x}")

# The header block (compressed or not) follows
# The header block contains the bundle's directory (list of assets)
# After the header block is the data block

if comp_header_size == decomp_header_size:
    print("  Header is uncompressed")
else:
    compression = (flags >> 6) & 0x3F
    print(f"  Header compression: {compression} (0=none, 1=LZMA, 2=LZ4, 3=LZ4HC)")
    
# If header is compressed (LZ4), decompress it
header_data = f.read(comp_header_size)
if comp_header_size < decomp_header_size:
    # Try LZ4 decompression
    try:
        import lz4.block
        header_data = lz4.block.decompress(header_data, decomp_header_size)
        print(f"  LZ4 decompressed header: {len(header_data)} bytes")
    except:
        print(f"  Could not LZ4 decompress header (maybe LZMA or different format)")
        # Try LZMA
        try:
            import lzma
            header_data = lzma.decompress(header_data)
            print(f"  LZMA decompressed header: {len(header_data)} bytes")
        except:
            print(f"  Raw header data: {header_data[:64].hex()}")
else:
    print(f"  Reading header block: {len(header_data)} bytes")

# Parse the header block (this contains the bundle directory)
# UnityFS header block format:
# struct UnityFSHeaderBlock {
#   int32 entry_count;
#   Entry entries[entry_count];
# }
# Each Entry:
#   int64 offset;
#   int64 size;
#   int32 type;
#   int16 flags;
#   char name[null_terminated];

if len(header_data) >= 4:
    entry_count = struct.unpack_from('<I', header_data, 0)[0]
    print(f"\n  Bundle header entry count: {entry_count}")
    if entry_count > 0 and entry_count < 1000:
        print(f"  First entries:")
        pos_h = 4
        for i in range(min(entry_count, 10)):
            if pos_h + 22 > len(header_data):
                break
            offset, size = struct.unpack_from('<QQ', header_data, pos_h)
            type_id, flags_h = struct.unpack_from('<IH', header_data, pos_h + 16)
            # Read null-terminated name
            name_end = header_data.index(b'\x00', pos_h + 18)
            name = header_data[pos_h+18:name_end]
            print(f"    [{i}] offset={offset} size={size} type={type_id} flags={flags_h} name='{name.decode('ascii', errors='replace')}'")
            pos_h = name_end + 1
            if pos_h >= len(header_data):
                break

# The header block should list sub-assets/bundles
# The "nested UnityFS bundles" might be listed as entries here

f.close()

print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
print("Analysis complete - checking for obfuscation")
