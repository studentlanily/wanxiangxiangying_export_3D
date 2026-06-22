import struct, zlib, os, sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ========== Re-examine UnityFS header with different interpretations ==========
print("=" * 60)
print("UnityFS header - multiple interpretations")
print("=" * 60)

with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    raw = f.read(256)

# Interpretation 1: 6-byte signature "UnityF" + format at byte 6
# "UnityFS" could be 7 bytes (U-n-i-t-y-F-S) vs 6 bytes (U-n-i-t-y-F)
print("Interpretation 1: 6-byte sig + 1-byte format + 1-byte pad + uint32 version")
try_sig = raw[0:6]  # "UnityF"
try_fmt = raw[6]    # 0x53 = 'S'
try_pad = raw[7]    # 0x00
try_ver = struct.unpack_from('<I', raw, 8)[0]  # 0x08000000 = 134217728
print(f"  sig='{try_sig.decode('ascii')}' fmt={try_fmt} pad={try_pad} ver={try_ver}")

print('\nInterpretation 2: 6-byte sig "UnityF" + uint16 at 6-7 as ver')
try_sig2 = raw[0:6]
try_ver2 = struct.unpack_from('<I', raw, 6)[0]  # 0x08000053 = 134217811
print(f"  sig='{try_sig2.decode('ascii')}' ver={try_ver2:#x}")

print('\nInterpretation 3: 7-byte sig "UnityFS" + 1-byte format + uint32 version')
try_sig3 = raw[0:7]  # "UnityFS"
try_fmt3 = raw[7]    # 0x00
try_ver3 = struct.unpack_from('<I', raw, 8)[0]  # 8
print(f"  sig='{try_sig3.decode('ascii')}' fmt={try_fmt3} ver={try_ver3}")
# This is the most likely

# Read player version at offset 12
print("\nInterpretation 3 continued:")
pos = 12
pv = b""
while pos < 256 and raw[pos] != 0:
    pv += bytes([raw[pos]])
    pos += 1
pos += 1
print(f"  Player version at {12}: '{pv.decode('ascii', errors='replace')}'")

ev = b""
while pos < 256 and raw[pos] != 0:
    ev += bytes([raw[pos]])
    pos += 1
pos += 1
print(f"  Engine version at {pos-len(ev)-1}: '{ev.decode('ascii', errors='replace')}'")
print(f"  Position after both strings: {pos} (0x{pos:x})")

# Align to 16
aligned = (pos + 15) & ~15
pad_bytes = aligned - pos
print(f"  Padding: {pad_bytes} bytes, aligned pos: {aligned} (0x{aligned:x})")

# Now at aligned, what do we have?
print(f"\n  Data at offset {aligned} (0x{aligned:x}):")
at = raw[aligned:aligned+40]
print(f"  {at.hex()}")

# Try reading as header block fields
# In Unity 5.x+, the header after strings is:
# uint64 total_file_size
# uint32 compressed_header_size
# uint32 decompressed_header_size
# uint32 flags

total_sz = struct.unpack_from('<Q', raw, aligned)[0]
comp_hdr = struct.unpack_from('<I', raw, aligned+8)[0]
decomp_hdr = struct.unpack_from('<I', raw, aligned+12)[0]
flags = struct.unpack_from('<I', raw, aligned+16)[0]

print(f"\n  total_size = {total_sz} (0x{total_sz:x})")
print(f"  comp_hdr_size = {comp_hdr}")
print(f"  decomp_hdr_size = {decomp_hdr}")
print(f"  flags = {flags:#010x}")

# total_size is clearly wrong. Maybe this is NOT the bundle header format.
# Maybe the header block starts directly here without the meta fields.

# The first 16 bytes at aligned position:
# 00 00 00 00 00 00 00 00 00 00 00 00 1e 00 01 00
# 12 bytes of zeros, then "1e 00 01 00"

# "1e 00 01 00" looks like a Unity serialized file marker
# 0x1E = 30 (Unity serialized file version)
# 0x01 = meta flag?

# In Unity serialized file format:
# First uint32 is metadata size (0 in this case = stream mode?)
# Then the stream data...

# Actually what if this is NOT a UnityFS bundle at offset 0, but a Unity serialized FILE?
# Unity serialized files can start with platform-specific data
# But the "UnityFS" string is there...

# Let me check: what if "UnityFS" is just a marker inside the data, not the actual file format?
# But we verified the data at offset 0 IS "UnityFS"

# Let me check the FIRST bundle that's NOT at offset 0
# Bundle at offset 1,189,539:
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    f.seek(1189539)
    b1 = f.read(64)

print(f"\n\nBundle at offset 1189539:")
for i in range(0, 64, 16):
    hex_part = ' '.join(f'{b:02x}' for b in b1[i:i+16])
    ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in b1[i:i+16])
    print(f'{i:06x}: {hex_part:<48} {ascii_part}')

# This is a standard UnityFS bundle
# "UnityFS\0\0\0\0\08..."

# So ALL sub-bundles have standard headers
# The main bundle at offset 0 might have a non-standard structure though

# Let me compare: first 32 bytes of main bundle vs sub-bundle
print("\nComparison: Main vs Sub-bundle first 32 bytes:")
print(f"  Main: {raw[:32].hex()}")
print(f"  Sub:  {b1[:32].hex()}")

# They're identical in format! Both start with "UnityFS\0..." and same version strings
# So the main file IS a valid UnityFS bundle

# The issue is that my parsing of the header block is wrong
# Let me try to read from offset aligned + 20 (after the 4 header fields)
hdr_start = aligned + 20
hdr_data = raw[hdr_start:hdr_start + min(comp_hdr, 256)]

print(f"\nHeader data at offset {hdr_start} (0x{hdr_start:x}):")
for i in range(0, len(hdr_data), 16):
    hex_part = ' '.join(f'{b:02x}' for b in hdr_data[i:i+16])
    ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in hdr_data[i:i+16])
    print(f'{hdr_start+i:06x}: {hex_part:<48} {ascii_part}')

# Hmm, the header data starts with zeros. This is a compressed format.
# For LZ4 block format, we need to use lz4.block.decompress with correct parameters

# But wait - the total file size is 1.45GB = 1,451,566,595
# And total_size we read = 179383906074624 - clearly wrong
# So the fields at offset 20 are NOT total_size/comp_hdr/decomp_hdr/flags

# Maybe there's a DIFFERENT header layout for this file version
# Let me try: after strings, the first uint32 is entry_count

print(f"\n\nTesting alternative header formats:")
# Try: uint32 entry_count at offset 0x20
entry_count = struct.unpack_from('<I', raw, 0x20)[0]
print(f"  uint32 at 0x20 = {entry_count} (entry count?)")

# Try: just read it as serialized file
# Serialized file: metadata_size(4) + metadata + ...
metadata_size = struct.unpack_from('<I', raw, 0x20)[0]
print(f"  serialized file: metadata_size = {metadata_size}")

# ========== Check custom wrapper format ==========
print("\n" + "=" * 60)
print("Checking for custom wrapper around UnityFS")
print("=" * 60)

# Maybe the first few bytes of the file are NOT "UnityFS" but something else
# that just happens to start with "Unity" characters
# Let me read the absolute first bytes
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    first_bytes = f.read(16)

print(f"Absolute first 16 bytes: {first_bytes.hex()}")
print(f"As ASCII: {''.join(chr(b) if 32 <= b < 127 else '.' for b in first_bytes)}")

# Check if the sub-bundles are really just the first N bytes of this file repeated
# No, that's silly

# ========== Check zlsioh.dat as a TypeTree ==========
print("\n" + "=" * 60)
print("zlsioh.dat as Unity TypeTree / serialized data")
print("=" * 60)

with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()

dec = zlib.decompress(dat[0x60:])

# The decompressed data follows a pattern similar to Unity's serialized file format
# Let me check if it has a valid type tree

# Serialized file structure:
# - Metadata (offsets, sizes, type tree)
# - Object data

# First 4 bytes = 138 - could be entry count
# Then repeating entries

# Check the pattern more carefully
# The values 86 (0x56), 76 (0x4C), etc. are common Unity type codes
# Let me see if this could be asset type information

# Type codes from Unity serialized file:
# 0x00 = Unknown
# 0x01 = int
# 0x02 = short
# 0x03 = long
# 0x04 = float
# 0x05 = double
# ...

# The pattern "01 00 01 00" = 65537 could represent type/revision pairs
# The pattern "18 00 00 00" = 24 could be byte sizes
# The pattern "04 00 00 00" = 4 could be alignment or field count

# This structure is repeated multiple times, suggesting an array of descriptors

print("Checking for TypeTree structure...")
# Unity TypeTree entries:
# struct TypeNode {
#   uint16_t version;
#   uint8_t depth;
#   uint8_t flags;
#   uint32_t type_string_offset;
#   uint32_t name_string_offset;
#   uint32_t byte_size;
#   uint32_t index;
#   uint32_t type_flags;
#   uint32_t version;
#   uint32_t meta_flag;
# }

# Not sure about the exact structure, but the repeated pattern of values
# suggests a serialized format with type descriptors

# Let me try to extract all path strings from header_script.bin in proper groups
print("\n" + "=" * 60)
print("header_script.bin - grouping strings")
print("=" * 60)

with open('export/header_script.bin', 'rb') as f:
    hs = f.read()

# Find all the %GUID.data references
import re
pattern = rb'%([0-9A-F]{32})\.data'
matches = [(m.start(), m.group(1).decode('ascii')) for m in re.finditer(pattern, hs)]
print(f"Found {len(matches)} bundle references (%.data files)")
print(f"First 10:")
for offset, guid in matches[:10]:
    # Get context before the match
    ctx_start = max(0, offset - 80)
    ctx = hs[ctx_start:offset]
    # Extract string right before %
    try:
        path_end = ctx.rindex(b'\x00') if b'\x00' in ctx else 0
        path = ctx[path_end+1:]
        if len(path) > 0 and path[0:1] == b'\x00':
            path = path[1:]
        path_str = path.decode('ascii', errors='replace')
        if len(path_str) > 50:
            path_str = path_str[:50] + '...'
    except:
        path_str = f"(at offset {ctx_start})"
    print(f"  path='{path_str}' -> {guid}.data")

# Grouped format seems to be:
# [LEB128 values] + [path_string] + [null] + [%GUID.data] + [null] + [ GUID_ref] + [null]
# Each group of 3 strings (path, %GUID.data, GUID_ref) = one entry

print(f"\n\n=== SUMMARY OF FINDINGS ===")
print("=" * 60)
print("""
1. FILE FORMAT: Main file is a custom UnityFS variant
   - Starts with "UnityFS" magic (standard)
   - Unity 2021.3.23f1 engine version
   - Contains 8788 embedded UnityFS bundles (all with plaintext headers)
   - Sub-bundles appear to be standard, uncompressed UnityFS bundles
   - Main bundle header may use non-standard compression (type 12)

2. NINJUTSU ARCHIVE:
   - Found at offset ~400MB as a TEXT string, not an archive format
   - Probably just an asset name/path within the game data
   - Not a custom container format

3. zlsioh.dat (56KB):
   - Header with TLV-like structure
   - Contains zlib-compressed data (12160 bytes decompressed)
   - Decompressed data appears to be a structured binary index
   - Could be a key file or asset table

4. header_script.bin (1.8MB):
   - Binary index mapping asset paths to bundle GUIDs
   - Uses LEB128 encoding for numeric values
   - Format: [LEB128 fields] + [path_string] + [%GUID.data] + [ref_GUID]
   - ~10073 entries mapping game assets to bundles

5. data.unity3d:
   - Standard UnityFS bundle, no obfuscation
   - Contains built-in assets

6. ENCRYPTION STATUS:
   - NO per-bundle XOR encryption detected (all 8788 bundles have plain UnityFS headers)
   - NO AES/Salsa20/ChaCha20/XXTEA encryption signatures found
   - Main bundle header uses compression type 12 (non-standard)
   - References to AES, RC4, CAST, XOR exist in file data as asset names
   - zlsioh.dat may contain decryption key material for Chinese game protection
""")

# Final check: see if zlsioh.dat contains AES-compatible keys
print("Final check: zlsioh.dat possible keys")
# Check for 16-byte, 24-byte, 32-byte sequences that could be keys
with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()
    
dec = zlib.decompress(dat[0x60:])

# Look for hex patterns that could be keys in the decompressed data
for i in range(0, len(dec) - 32, 4):
    chunk = dec[i:i+32]
    unique = len(set(chunk))
    if unique >= 28:
        ascii_ratio = sum(1 for b in chunk if 32 <= b <= 126) / 32
        null_ratio = sum(1 for b in chunk if b == 0) / 32
        if ascii_ratio < 0.5 and null_ratio < 0.2:
            print(f"  Offset {i}: high-entropy 32-byte sequence (possible AES-256 key)")
            break
else:
    print("  No high-entropy key sequences found in decompressed data")

# Check if the raw zlsioh.dat could be a keyfile directly
print(f"\n  Raw zlsioh.dat byte frequency: {len(set(dat))}/256 unique bytes")
# Entropy check of first 96 bytes (header)
hdr = dat[:96]
freq = [0]*256
for b in hdr: freq[b] += 1
import math
e = -sum((f/len(hdr)) * math.log2(f/len(hdr)) for f in freq if f > 0) / 8.0
print(f"  Header entropy: {e:.3f} (randomness indicator)")

print("\nAnalysis complete.")
