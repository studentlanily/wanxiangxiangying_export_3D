import os
import sys
import json
from pathlib import Path
import UnityPy

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
OUTPUT_DIR = r"extracted_assets"
RAW_DIR = r"extracted_raw"

def find_bundles(data):
    positions = []
    pos = 0
    while True:
        pos = data.find(b'UnityFS', pos)
        if pos < 0:
            break
        positions.append(pos)
        pos += 1
    return positions

def get_bundle_data(data, offset):
    next_pos = data.find(b'UnityFS', offset + 1)
    if next_pos < 0:
        next_pos = len(data)
    return data[offset:next_pos]

def extract_asset(obj, asset_path, base_dir):
    """Extract a single asset from a UnityPy object"""
    try:
        d = obj.read()
    except:
        return False
    
    name = getattr(d, 'm_Name', None) or getattr(d, 'name', None) or str(obj.path_id)
    safe_name = "".join(c if c.isalnum() or c in '._- ' else '_' for c in str(name))
    
    type_dir = os.path.join(base_dir, obj.type.name)
    os.makedirs(type_dir, exist_ok=True)
    
    type_name = obj.type.name
    
    try:
        if type_name == "Texture2D":
            img = d.image
            if img:
                img.save(os.path.join(type_dir, safe_name + ".png"))
                return True
            else:
                # Save raw data
                if hasattr(d, 'image_data') and d.image_data:
                    with open(os.path.join(type_dir, safe_name + ".bin"), "wb") as f:
                        f.write(d.image_data)
                    return True
        
        elif type_name == "Sprite":
            img = d.image
            if img:
                img.save(os.path.join(type_dir, safe_name + ".png"))
                return True
        
        elif type_name == "AudioClip":
            audio = d.audio_data
            if audio:
                fmt = getattr(d, 'format', 0)
                ext_map = {0: "wav", 1: "ogg", 2: "mp3", 3: "aiff", 4: "xm", 5: "mod", 6: "s3m"}
                ext = ext_map.get(fmt, "raw")
                with open(os.path.join(type_dir, safe_name + f".{ext}"), "wb") as f:
                    f.write(audio)
                return True
        
        elif type_name == "Mesh":
            exp = d.export()
            if exp:
                with open(os.path.join(type_dir, safe_name + ".obj"), "w", encoding="utf-8") as f:
                    f.write(exp)
                return True
        
        elif type_name == "TextAsset":
            script = d.m_Script
            if script:
                data_bytes = script.encode('utf-8', errors='surrogatepass') if isinstance(script, str) else script
                with open(os.path.join(type_dir, safe_name + ".bin"), "wb") as f:
                    f.write(data_bytes)
                return True
        
        elif type_name == "AnimationClip":
            dump = d.dump()
            if dump:
                with open(os.path.join(type_dir, safe_name + ".json"), "w", encoding="utf-8") as f:
                    json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                return True
        
        elif type_name == "Animator":
            dump = d.dump()
            if dump:
                with open(os.path.join(type_dir, safe_name + ".json"), "w", encoding="utf-8") as f:
                    json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                return True
        
        elif type_name == "Font":
            if hasattr(d, 'font_data') and d.font_data:
                with open(os.path.join(type_dir, safe_name + ".ttf"), "wb") as f:
                    f.write(d.font_data)
                return True
        
        elif type_name == "VideoClip":
            if hasattr(d, 'video_data') and d.video_data:
                with open(os.path.join(type_dir, safe_name + ".mp4"), "wb") as f:
                    f.write(d.video_data)
                return True
        
        else:
            # Generic dump for other types
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    with open(os.path.join(type_dir, safe_name + ".json"), "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    return True
            except:
                pass
    
    except Exception as e:
        pass
    
    return False

def main():
    print(f"Reading {ASSET_PATH}...")
    with open(ASSET_PATH, 'rb') as f:
        data = f.read()
    print(f"File size: {len(data)} bytes ({len(data)/1024/1024:.1f} MB)")

    positions = find_bundles(data)
    print(f"Found {len(positions)} UnityFS bundles")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    processed = 0
    total_assets = 0
    errors = 0
    asset_types = {}
    
    # Process bundles starting from position 1 (skip header bundle at 0)
    # The header bundle just has the index
    for i, pos in enumerate(positions):
        if i == 0:
            continue  # Skip header bundle (it only has the index)
        
        bundle_data = get_bundle_data(data, pos)
        
        # Skip very small bundles (likely just CAB/resource stubs)
        if len(bundle_data) < 1000:
            continue
        
        try:
            env = UnityPy.load(bundle_data)
            bundle_dir = os.path.join(OUTPUT_DIR, f"bundle_{i:05d}")
            
            has_assets = False
            for asset_path, obj in env.container.items():
                try:
                    if extract_asset(obj, asset_path, bundle_dir):
                        has_assets = True
                        total_assets += 1
                        tname = obj.type.name
                        asset_types[tname] = asset_types.get(tname, 0) + 1
                except:
                    pass
            
            if has_assets:
                processed += 1
                if processed % 100 == 0:
                    print(f"  Processed {processed}/{len(positions)-1} bundles ({total_assets} assets)...")
        
        except Exception as e:
            errors += 1
            if errors > 100:
                # Too many errors, skip bundles that fail
                pass
    
    print(f"\n=== Extraction Summary ===")
    print(f"Bundles processed: {processed}")
    print(f"Total assets extracted: {total_assets}")
    print(f"Errors: {errors}")
    print("\nAssets by type:")
    for t, c in sorted(asset_types.items(), key=lambda x: -x[1]):
        print(f"  {t}: {c}")
    print(f"\nOutput directory: {os.path.abspath(OUTPUT_DIR)}")

if __name__ == "__main__":
    main()
