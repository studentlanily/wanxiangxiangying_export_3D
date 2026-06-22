import struct, os, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ========== Quick verification of sub-bundle validity ==========
print("Verifying sub-bundles have valid headers...")
with open('assets/DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

# Find all UnityFS offsets
offsets = []
pos = 0
while True:
    idx = data.find(b'UnityFS', pos)
    if idx == -1:
        break
    offsets.append(idx)
    pos = idx + 1

print(f"Total bundles: {len(offsets)}")

# Verify the first 5 sub-bundles are proper
print("\nVerifying sub-bundle headers:")
for i, off in enumerate(offsets[:5]):
    # Read the version string area
    chunk = data[off:off+64]
    # Check for UnityFS\0 format
    assert chunk[0:7] == b'UnityFS', f"Bad signature at {off}"
    # Verify engine version is present
    eng_idx = chunk.find(b'2021.3.23f1')
    if eng_idx >= 0:
        print(f"  Bundle {i} at {off}: valid UnityFS 2021.3.23f1 header")
    else:
        # Check for other version strings
        eng_idx = chunk.find(b'5.x.x')
        if eng_idx >= 0:
            # Read engine version after player version
            ev_start = eng_idx + 6  # skip "5.x.x\0"
            ev = chunk[ev_start:chunk.index(b'\x00', ev_start)].decode('ascii', errors='replace')
            print(f"  Bundle {i} at {off}: valid UnityFS, engine={ev}")

# Check last few bundles too
print("\nLast 3 bundles:")
for i, off in enumerate(offsets[-3:]):
    chunk = data[off:off+64]
    eng_idx = chunk.find(b'5.x.x')
    if eng_idx >= 0:
        ev_start = eng_idx + 6
        ev = chunk[ev_start:chunk.index(b'\x00', ev_start)].decode('ascii', errors='replace')
        print(f"  Bundle at {off}: UnityFS, engine={ev}")
    else:
        print(f"  Bundle at {off}: first 16 bytes = {chunk[:16].hex()}")

# Check if any bundles have different engine versions
print("\nChecking for non-standard engine versions...")
engine_versions = set()
for off in offsets:
    chunk = data[off:off+64]
    idx = chunk.find(b'5.x.x')
    if idx >= 0:
        ev_start = idx + 6
        # Find null terminator within reasonable bounds
        null_idx = chunk.index(b'\x00', ev_start) if b'\x00' in chunk[ev_start:] else ev_start + 30
        ev = chunk[ev_start:null_idx].decode('ascii', errors='replace')
        engine_versions.add(ev)
    else:
        engine_versions.add("VERIFY_NEEDED")
print(f"Unique engine versions: {engine_versions}")

# ========== Check header field pattern across bundles ==========
print("\n\nHeader field analysis (sub-bundles 0-20):")
print(f"{'Idx':>4} {'Offset':>12} {'field_20':>12} {'field_24':>12} {'field_28':>12} {'field_2C':>12} {'flags':>12} {'comp':>4} {'gap_to_next':>12}")
print("-" * 90)

for i, off in enumerate(offsets[:20]):
    # Read the 20-byte header block at 0x20
    hdr = data[off+0x20:off+0x34]
    f1 = struct.unpack('<I', hdr[0:4])[0]   # field at 0x20
    f2 = struct.unpack('<I', hdr[4:8])[0]   # field at 0x24
    f3 = struct.unpack('<I', hdr[8:12])[0]  # field at 0x28
    f4 = struct.unpack('<I', hdr[12:16])[0] # field at 0x2C
    fl = struct.unpack('<I', hdr[16:20])[0] # flags at 0x30
    comp = (fl >> 6) & 0x3F
    
    # Gap to next bundle
    gap = offsets[i+1] - off if i+1 < len(offsets) else 0
    
    print(f"{i:4d} {off:12d} {f1:12d} {f2:12d} {f3:12d} {f4:12d} {fl:12d} {comp:4d} {gap:12d}")

# ========== Check if sub-bundles can be extracted by size ==========
print("\n\nChecking sub-bundle sizes vs header fields...")
# For sub-bundles, the gap between UnityFS markers is the approximate size
# Field at 0x28 might be the compressed header size
# Field at 0x2C might be the decompressed header size

# Let me check: if I read the header starting at 0x20+the fields,
# does the data seem to be compressed?
for i in range(1, min(6, len(offsets))):
    off = offsets[i]
    gap = offsets[i+1] - off if i+1 < len(offsets) else len(data) - off
    
    hdr = data[off+0x20:off+0x34]
    f1 = struct.unpack('<I', hdr[0:4])[0]
    f2 = struct.unpack('<I', hdr[4:8])[0]
    f3 = struct.unpack('<I', hdr[8:12])[0]
    f4 = struct.unpack('<I', hdr[12:16])[0]
    
    # Header data starts at offset 0x34 from bundle (after 0x20 + 20 bytes of fields)
    hdr_data_offset = off + 0x34
    
    # So compressed header block is at hdr_data_offset, size f3
    read_size = min(f3, gap - 0x34)
    if read_size > 0:
        hdr_block = data[hdr_data_offset:hdr_data_offset+read_size]
        
        # Check if it looks like standard Unity header block pattern
        # After skipping zeros, should find "1e 00 01 00" type tree marker
        for j in range(0, min(len(hdr_block), 64)):
            if hdr_block[j:j+4] == b'\x1e\x00\x01\x00':
                if j > 0:
                    print(f"  Bundle {i}: header block has {j} bytes of zeros before TypeTree data")
                else:
                    print(f"  Bundle {i}: header block directly starts with TypeTree data")
                break
        
        # Try LZ4 decompression
        import lz4.block
        try:
            if f4 > f3:
                dec = lz4.block.decompress(hdr_block, f4)
                print(f"  Bundle {i}: LZ4 decompressed header ({len(dec)} bytes)")
        except:
            pass
    
    print(f"  Bundle {i}: offset={off}, gap={gap}, f1={f1}, f2={f2}, f3={f3}, f4={f4}")

print("\nAnalysis complete.")
