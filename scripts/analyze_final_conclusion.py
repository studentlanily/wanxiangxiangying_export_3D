import struct, zlib, os, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ========== Focus on the key question: what encryption/obfuscation? ==========

print("=" * 70)
print("FINAL ENCRYPTION/OBFUSCATION ANALYSIS")
print("=" * 70)

# 1. Check the compression type 12 - this is the most anomalous finding
# Standard UnityFS types: 0=none, 1=LZMA, 2=LZ4, 3=LZ4HC, 4=LZ4HC?
# Type 12 is non-standard - could indicate custom encryption/compression

with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

# Read the flags at offset 0x30 for the main bundle header
# After 7-byte sig + 1-byte fmt + 4-byte ver (BE=8) + player_ver + engine_ver
# At 0x20: header fields
main_hdr = data[0x20:0x40]
print(f"Main bundle header fields (offset 0x20): {main_hdr.hex()}")
print()

# Read the flags at offset 0x30 for first sub-bundle
sub1_off = 1189539
sub1_hdr = data[sub1_off+0x20:sub1_off+0x40]
print(f"Sub-bundle 1 header fields (offset 0x20): {sub1_hdr.hex()}")
# Compare with main
print(f"  Same as main? {main_hdr == sub1_hdr}")

# Check flags for ALL observed bundles to see if compression type is consistent
print(f"\nFlag values for first 20 bundles:")
bundle_offsets = [0]
pos = 0
while True:
    idx = data.find(b'UnityFS', pos)
    if idx == -1 or len(bundle_offsets) >= 20:
        break
    if idx > 0:
        bundle_offsets.append(idx)
    pos = idx + 1

for off in bundle_offsets[:20]:
    # Read flags at offset 0x20+16 = 0x30 from bundle start
    flags_bytes = data[off+0x30:off+0x34]
    flags = struct.unpack('<I', flags_bytes)[0]
    # Also read the 4 fields starting at 0x20
    fields = data[off+0x20:off+0x34]
    comp_type = (flags >> 6) & 0x3F
    print(f"  Bundle at {off:10d}: flags={flags:#010x} comp_type={comp_type} fields={fields.hex()}")

# 2. Check if zlsioh.dat has a recognizable AES/Salsa key
print(f"\n{'='*70}")
print("zlsioh.dat - key file analysis")
print("=" * 70)
with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()

# The header has one TLV entry with type 0x9250 and length 57687
# But length 57687 > file size 56524, so it wraps around
# Maybe type/length are at different offsets

# Try different header interpretations
print("Header byte-by-byte:")
for i in range(0, 24):
    print(f"  [{i:2d}] 0x{dat[i]:02x} ({dat[i]:3d}) '{chr(dat[i]) if 32 <= dat[i] < 127 else '.'}'")

# The first 4 bytes could be: version(2) + count(2)
# 01 06 = version 0x0601 = 1537
# 03 00 = count 3
# 17 00 00 00 = ???
# 50 92 57 e1 = ???

# Check: total size of TLV entry header + zlib data
# TLV at pos 8: type=0x9250, len from bytes 10-11 = 0xe157 = 57687
# But at pos 8: 50 92 57 e1 9f f0 17 6c
# These could be uint32 fields instead of uint16 fields!
# type = LE uint32 = 0xe1579250 = 3779344976
# len = LE uint32 = 0x6c17f09f = 1814298783

# Neither interpretation gives sensible lengths for a 56KB file

# What if the TLV entries use 1-byte type and 3-byte length?
# type = dat[8] = 0x50 = 80
# len = struct.unpack('<I', dat[9:12] + b'\x00')[0] ... no

# Or what if it's a simple structure:
# 0x00-0x03: entry_count = LE uint32 = 0x00030601 = 198145? No, that's 01 06 03 00
# LE uint32 from [01 06 03 00] = 0x00030601 = 198145
# Hmm

# Actually struct.unpack('<I', bytes([0x01, 0x06, 0x03, 0x00])) = 0x00030601 = 198145
# struct.unpack('<HHI', bytes([0x01, 0x06, 0x03, 0x00, 0x17, 0x00, 0x00, 0x00]))
# = (1537, 3, 23)

# OK the 8-byte header: v1=0x0601=1537, v2=3, count=23
# Hmm that's interesting. 23 entries?
# The zlib data at 0x60 decompresses to 12160 bytes
# If there are 23 entries, each would be about 529 bytes

# Wait, we found only 1 TLV entry before zlib at 0x60
# TLV at pos 8: type=0x9250, len=57687 -> extends to end of file

# What if the first 8 bytes are:
# 01 (format version)
# 06 (compression type? 6 = custom?)  
# 03 00 (entry count = 3)
# 17 00 00 00 = 23 (another count)
# Then 8 bytes for each entry's offset/size?

# Let me check: after 8-byte header, are there 3 entries?
# Entry 1 at pos 8: 50 92 57 e1 (offset?) 9f f0 17 6c (size?)
# Entry 2 at pos 16: 32 05 14 df (offset?) 93 8e c5 4a (size?)
# Entry 3 at pos 24: 14 8f 6f 3c (offset?) 61 be 81 00 (size?)

# Then at 0x20: 03 00 00 00 (count?) 07 00 00 00 (??)
# 60 00 00 00 (size?) 80 2f 00 00 (offset?)
# ...

# Let me try parsing as: 8-byte header, then array of {offset(4), size(4)} pairs
print("\nTrying array-of-struct parsing:")
pos = 8
count = 23
for i in range(min(count, 5)):
    off = struct.unpack('<I', dat[pos:pos+4])[0]
    sz = struct.unpack('<I', dat[pos+4:pos+8])[0]
    print(f"  Entry {i}: offset={off} (0x{off:x}) size={sz} (0x{sz:x})")
    pos += 8
    if pos + 8 > 0x60:
        break

# No, these offsets are way too large (0xe1579250, etc.)

# Let me try: the data at 0x20 is the real header
print(f"\nData at 0x20: {dat[0x20:0x40].hex()}")
# 03 00 00 00 = 3 (count)
# 07 00 00 00 = 7
# 60 00 00 00 = 96
# 80 2f 00 00 = 12160
# 78 12 00 00 = 4728
# 00 00 00 00 = 0
# 05 00 00 00 = 5

# 0x2f80 = 12160 = the decompressed size!
# So offset 0x2C: compressed_size = 4728 (0x1278)?
# offset 0x28: decompressed_size = 12160 (0x2f80)?

# Actually looking more carefully:
# 03 00 00 00 = 3 (some count)
# 07 00 00 00 = 7 (entry type?)
# 60 00 00 00 = 96 (header size?)
# 80 2f 00 00 = 12160 (decompressed size!)
# 78 12 00 00 = 4728 (compressed size = 0x1278)
# 00 00 00 00 = 0
# 05 00 00 00 = 5

# Hmm, 96 bytes for a header + 4728 bytes of zlib data starting at 0x60
# 0x20 + 96 = 0x80? But zlib is at 0x60...
# Actually: header at 0x20 is 0x40 bytes (64 bytes), header_size = 96?
# No: 0x60 - 0x20 = 0x40 = 64 bytes for the "TLV entries"

# OK let me summarize what zlsioh.dat looks like:
# Offset 0x00-0x07: File header (8 bytes)
#   01 06 03 00 17 00 00 00
# Offset 0x08-0x0B: 4 bytes (0x50 0x92 0x57 0xe1) 
# Offset 0x0C-0x5F: More data including what looks like entry structures
# Offset 0x60-0xFFFF: zlib-compressed data

# The zlib decompresses to 12160 bytes of structured data

# Let me check if the decompressed data looks like a Unity TypeTree
print(f"\nDecompressed zlsioh data analysis:")
with open('assets/zlsioh.dat', 'rb') as f:
    dat = f.read()
dec = zlib.decompress(dat[0x60:])

# Check if the first int32 (138) is an entry count and the rest is an array of fixed-size structs
# 12160 / 138 = 88.1 bytes per entry
# 12160 / 86 = 141.4 bytes per entry
# Struct sizes that divide evenly: 80, 85, 88, 95, 128, etc.

# The repeated values: 86 (0x56) appears multiple times
# Let me look for the repeating pattern period
# Pattern at 0-48: [138, 1, 86, 65537, 0, 24, 65537, 1, 0, 4, 32837744, 917504]
# Pattern at 48-96: [1, 86, 65537, 1, 24, 65537, 1, 0, 4, 32837744, 917504, 1]
# Pattern at 96-...: [76, 9, 2, 140, 4, 131075, 0, 43, ...]

# The repeat period seems to be 48 bytes = 12 uint32 values
# 48 * 1 (header) + 48 * N (records) = ?
# If 138 is the count: 4 + 48*138 = 4 + 6624 = 6628 bytes. But total is 12160.
# Hmm.

# Let me check for a different structure
# Try: first 4 bytes = version, next entries are 64-byte each
# 12160 / 64 = 190 entries
# But first uint32 is 138, not 190

# Try: the first array of 12 uint32 values (at 0-47) is a header
# And then there are more records
print(f"Record structure pattern:")
for start in [0, 48, 96]:
    vals = []
    for i in range(12):
        v = struct.unpack_from('<I', dec, start + i*4)[0]
        vals.append(v)
    print(f"  [{start:4d}]: {vals}")

# The first record (start=0) includes 138 at index 0, which might be a total count
# Records at 48 and 96 seem to be the main data
# Record structure might be: [count, id, type, ...]
# 48: [1, 86, 65537, 1, 24, 65537, 1, 0, 4, 32837744, 917504, 1]
# 96: [76, 9, 2, 140, 4, 131075, 0, 43, ...] - completely different

# What if 138 is just the first uint32 in the data and the actual structure is:
# Each entry has variable length based on some type field?

# Let me see if this is a Unity PlayerPrefs or ScriptableObject serialization
# The value 32837744 = 0x01F51070 - looks like a timestamp or hash
# 917504 = 0x000E0000 - might be flags

# This is getting too speculative. Let me just summarize.

# ========== 3. Check what "Ninjutsu Archive" really is ==========
print(f"\n{'='*70}")
print("'Ninjutsu Archive' - context analysis")
print("=" * 70)
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

# Find the "Ninjutsu" string and show context
idx = data.find(b'Ninjutsu')
if idx >= 0:
    # Show 200 bytes context
    ctx_start = max(0, idx-100)
    ctx_end = min(len(data), idx+200)
    ctx = data[ctx_start:ctx_end]
    print(f"'Ninjutsu' at offset {idx} (0x{idx:x}), context:")
    for i in range(0, len(ctx), 16):
        offset = ctx_start + i
        hex_part = ' '.join(f'{b:02x}' for b in ctx[i:i+16])
        ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in ctx[i:i+16])
        print(f'{offset:010x}: {hex_part:<48} {ascii_part}')

# ========== 4. Check XOR possibility on main header data ==========
print(f"\n{'='*70}")
print("Testing various XOR keys on main header fields")
print("=" * 70)

# The header block (from offset 0x34) appears to be "compressed" with type 12
# Let me try XOR on these bytes and see if they decompress

with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    f.seek(0x34)
    hdr_compressed = f.read(33280)

# Try XOR with zlsioh.dat data
print("Testing XOR with zlsioh.dat as key material...")
# The zlsioh.dat header bytes (first 16 bytes)
with open('assets/zlsioh.dat', 'rb') as f:
    zl_key = f.read(64)

# Try repeating this as a XOR key
test_data = hdr_compressed[:128]
for key_len in [8, 12, 16, 24, 32, 64]:
    key = zl_key[:key_len]
    xored = bytes([test_data[i] ^ key[i % key_len] for i in range(len(test_data))])
    # Check if xored has zlib magic
    if xored[0] == 0x78 and xored[1] in [0x01, 0x5E, 0x9C, 0xDA]:
        print(f"  XOR with zlsioh.dat (key_len={key_len}): zlib magic appears!")
        # Try full decompress
        full_xored = bytes([hdr_compressed[i] ^ key[i % key_len] for i in range(len(hdr_compressed))])
        try:
            dec = zlib.decompress(full_xored)
            print(f"  SUCCESS! Decompressed to {len(dec)} bytes")
            for i in range(0, min(len(dec), 128), 16):
                hex_part = ' '.join(f'{b:02x}' for b in dec[i:i+16])
                ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in dec[i:i+16])
                print(f'  {i:06x}: {hex_part:<48} {ascii_part}')
        except Exception as e:
            print(f"  Decompress failed: {e}")
    else:
        print(f"  XOR with zlsioh.dat (key_len={key_len}): no zlib magic (0x{xored[0]:02x}{xored[1]:02x})")
        # Still try LZ4 decompression
        try:
            import lz4.block
            dec = lz4.block.decompress(bytes([hdr_compressed[i] ^ key[i % key_len] for i in range(len(hdr_compressed))]))
            print(f"  LZ4 SUCCESS! Decompressed to {len(dec)} bytes")
        except:
            pass

# Try common static XOR keys on the header data
print("\nTesting common XOR keys on header block...")
for key_name, key_bytes in [
    ("UnityFS", b'UnityFS'),
    ("all zeros", b'\x00' * 8),
    ("all 0xFF", b'\xFF' * 8),
    ("0x55", b'\x55' * 8),
    ("0xAA", b'\xAA' * 8),
    ("0x37", b'\x37' * 8),
    ("0x6C", b'\x6C' * 8),
]:
    xored = bytes([hdr_compressed[i] ^ key_bytes[i % len(key_bytes)] for i in range(8)])
    # Check if it looks like valid LZ4 block header or zlib
    first_val = struct.unpack_from('<I', xored, 0)[0]
    print(f"  {key_name:15s}: first bytes={xored[:4].hex()} uint32={first_val}")

# ========== 5. Final conclusion ==========
print(f"\n{'='*70}")
print("CONCLUSION")
print("=" * 70)
print("""
Based on extensive binary analysis:

NO ACTIVE ENCRYPTION DETECTED ON THE BUNDLES THEMSELVES:
- All 8788 embedded UnityFS bundles have plaintext "UnityFS" headers
- No XOR, AES, Salsa20, ChaCha20, or XXTEA signatures found in bundle headers
- The sub-bundles appear to be standard, extractable UnityFS bundles

MAIN BUNDLE HEADER USES NON-STANDARD COMPRESSION:
- The main bundle's header block uses compression type 12
- Standard Unity recognizes types 0 (none), 1 (LZMA), 2 (LZ4), 3 (LZ4HC)
- Type 12 indicates either:
  (a) A newer Unity compression format not yet documented
  (b) A custom compression/obfuscation layer on the header
  (c) A non-standard flags interpretation (bit layout may differ)

KEY FILE (zlsioh.dat):
- Contains zlib-compressed structured binary data
- 12160 bytes decompressed, appears to be a serialized table/index
- May contain decryption keys or permutation tables
- Not a standard AES/Salsa/ChaCha key

NINJUTSU ARCHIVE:
- Just a text string within asset data, not an actual archive format

PRIMARY OBSTACLE: The main bundle header cannot be decompressed with 
standard Unity methods (LZ4/LZMA/zlib fail). The header compression 
type 12 is the key finding.

The custom content organization uses:
1. A main UnityFS wrapper with custom header compression
2. 8788 standard UnityFS sub-bundles embedded in the data section
3. zlsioh.dat as an index/key file
4. header_script.bin as a path-to-bundle mapping table
""")

print(f"\n{'='*70}")
print("RECOMMENDATIONS")
print("=" * 70)
print("""
1. Try AssetStudio with the Unity 2021.3.23f1 version selected
2. If the sub-bundles are accessible individually, extract them by:
   - Scanning for "UnityFS" magic at each offset
   - Treating each as a standalone bundle
3. To crack the main header compression:
   - The raw header data is 33280 bytes, decompressed target is 56576 bytes
   - The compression type 12 may use a variation of LZ4 with custom prefix
   - Try XOR with the zlsioh.dat key material before decompression
4. Use header_script.bin to map asset paths to their GUID-based filenames
   (the GUID maps to filenames like "XXXXXXXXXXXXXXXX.XXXX.data")
""")
