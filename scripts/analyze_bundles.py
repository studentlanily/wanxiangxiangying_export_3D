import os
import struct
import sys
import json
from pathlib import Path

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
RAW_OUTPUT = r"extracted_raw_bundles"
OUTPUT_DIR = r"extracted_assets"

def find_unityfs_bundles(data):
    """Find all UnityFS bundle positions in the data"""
    positions = []
    pos = 0
    target = b'UnityFS'
    while True:
        pos = data.find(target, pos)
        if pos < 0:
            break
        positions.append(pos)
        pos += 1
    return positions

def extract_bundle(data, offset):
    """Extract a single UnityFS bundle starting at offset"""
    # Estimate size: next UnityFS marker or end of file
    next_pos = data.find(b'UnityFS', offset + 1)
    if next_pos < 0:
        next_pos = len(data)
    return data[offset:next_pos]

def main():
    print("Reading file...")
    with open(ASSET_PATH, 'rb') as f:
        data = f.read()
    print(f"File size: {len(data)} bytes ({len(data)/1024/1024:.2f} MB)")

    positions = find_unityfs_bundles(data)
    print(f"Found {len(positions)} UnityFS bundles")

    os.makedirs(RAW_OUTPUT, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # First, let's analyze the header bundle (offset 0) for the container mapping
    header_bundle_data = extract_bundle(data, positions[0])
    with open(os.path.join(RAW_OUTPUT, "header_bundle.bundle"), 'wb') as f:
        f.write(header_bundle_data)
    print(f"Header bundle size: {len(header_bundle_data)} bytes")

    # Now let's extract the container info from the header bundle
    try:
        import UnityPy
        env = UnityPy.load(os.path.join(RAW_OUTPUT, "header_bundle.bundle"))
        print("\nHeader bundle contents:")
        for p, obj in env.container.items():
            d = obj.read()
            txt = getattr(d, 'text', None)
            if txt:
                print(f"  {p}: {txt[:500]}")
    except Exception as e:
        print(f"Error processing header bundle: {e}")

    # Next, let's try to process tail bundles in batches
    # For efficiency, let's process only bundles that are likely to contain
    # textures, models, audio (larger bundles)
    
    print(f"\nProcessing tail bundles...")
    processed = 0
    assets_by_type = {}
    
    for i, pos in enumerate(positions):
        if i == 0:
            continue  # Skip header bundle
            
        bundle_data = extract_bundle(data, pos)
        
        # Only process bundles that might have real assets (>50KB and <11MB)
        if len(bundle_data) < 51200 or len(bundle_data) > 15000000:
            continue
            
        # Save raw bundle
        bundle_name = f"bundle_{i:04d}_{pos}.bundle"
        bundle_path = os.path.join(RAW_OUTPUT, bundle_name)
        
        # Process with UnityPy
        try:
            env = UnityPy.load(bundle_data)
            has_assets = False
            for asset_path, obj in env.container.items():
                try:
                    obj.read()
                    tname = obj.type.name
                    if tname not in assets_by_type:
                        assets_by_type[tname] = 0
                    assets_by_type[tname] += 1
                    has_assets = True
                except:
                    pass
            
            if has_assets:
                # Only save the bundle if it had useful assets
                with open(bundle_path, 'wb') as f:
                    f.write(bundle_data)
                processed += 1
                if processed % 50 == 0:
                    print(f"  Processed {processed} bundles...")
        except:
            pass
    
    print(f"\nSuccessfully processed {processed} bundles containing assets")
    print("Asset types found:", json.dumps(assets_by_type, indent=2))

if __name__ == "__main__":
    main()
