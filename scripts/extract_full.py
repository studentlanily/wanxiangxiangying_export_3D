import os
import sys
import json
import struct
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import UnityPy

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
OUTPUT_DIR = r"extracted_assets"
MAPPING_FILE = r"export\asset_mapping.json"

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

def extract_bundle(args):
    idx, bundle_data, base_dir = args
    results = []
    try:
        env = UnityPy.load(bundle_data)
        for asset_path, obj in env.container.items():
            try:
                d = obj.read()
                name = getattr(d, 'm_Name', None) or getattr(d, 'name', None) or str(obj.path_id)
                safe_name = "".join(c if c.isalnum() or c in '._- ' else '_' for c in str(name))
                type_name = obj.type.name
                
                type_dir = os.path.join(base_dir, type_name)
                os.makedirs(type_dir, exist_ok=True)
                dest_prefix = os.path.join(type_dir, safe_name)
                exported = False
                
                if type_name == "Texture2D":
                    try:
                        img = d.image
                        if img:
                            img.save(dest_prefix + ".png")
                            exported = True
                    except:
                        pass
                    if not exported and hasattr(d, 'image_data') and d.image_data:
                        with open(dest_prefix + ".bin", "wb") as f:
                            f.write(d.image_data)
                        exported = True
                
                elif type_name == "Sprite":
                    try:
                        img = d.image
                        if img:
                            img.save(dest_prefix + ".png")
                            exported = True
                    except:
                        pass
                
                elif type_name == "AudioClip":
                    try:
                        audio = d.audio_data
                        if audio:
                            fmt = getattr(d, 'format', 0)
                            ext_map = {0: "wav", 1: "ogg", 2: "mp3", 3: "aiff"}
                            ext = ext_map.get(fmt, "raw")
                            with open(dest_prefix + f".{ext}", "wb") as f:
                                f.write(audio)
                            exported = True
                    except:
                        pass
                
                elif type_name == "Mesh":
                    try:
                        exp = d.export()
                        if exp:
                            with open(dest_prefix + ".obj", "w", encoding="utf-8") as f:
                                f.write(exp)
                            exported = True
                    except:
                        pass
                
                elif type_name == "TextAsset":
                    try:
                        script = d.m_Script
                        if script:
                            data_bytes = script.encode('utf-8', errors='surrogatepass') if isinstance(script, str) else script
                            with open(dest_prefix + ".bin", "wb") as f:
                                f.write(data_bytes)
                            exported = True
                    except:
                        pass
                
                elif type_name == "AnimationClip":
                    try:
                        dump = d.dump()
                        if dump:
                            with open(dest_prefix + ".json", "w", encoding="utf-8") as f:
                                json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                            exported = True
                    except:
                        pass
                
                elif type_name == "Font":
                    try:
                        if hasattr(d, 'font_data') and d.font_data:
                            with open(dest_prefix + ".ttf", "wb") as f:
                                f.write(d.font_data)
                            exported = True
                    except:
                        pass
                
                elif type_name == "VideoClip":
                    try:
                        if hasattr(d, 'video_data') and d.video_data:
                            with open(dest_prefix + ".mp4", "wb") as f:
                                f.write(d.video_data)
                            exported = True
                    except:
                        pass
                
                elif type_name in ("GameObject", "Animator", "MonoBehaviour", "Material",
                                   "Shader", "Avatar", "RuntimeAnimatorController", "QualitySettings"):
                    try:
                        dump = d.dump() if hasattr(d, 'dump') else None
                        if dump:
                            with open(dest_prefix + ".json", "w", encoding="utf-8") as f:
                                json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                            exported = True
                    except:
                        pass
                
                if exported:
                    results.append({
                        "bundle_idx": idx,
                        "asset_path": asset_path,
                        "type": type_name,
                        "name": name,
                        "file": os.path.join(type_name, safe_name)
                    })
            
            except:
                pass
        
        return results
    except:
        return []

def main():
    print(f"Reading {ASSET_PATH}...")
    with open(ASSET_PATH, 'rb') as f:
        data = f.read()
    print(f"File size: {len(data)} bytes ({len(data)/1024/1024:.1f} MB)")

    positions = find_bundles(data)
    print(f"Found {len(positions)} UnityFS bundles")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Prepare bundle args (skip header)
    bundle_args = []
    for i, pos in enumerate(positions):
        if i == 0:
            continue
        bundle_data = get_bundle_data(data, pos)
        if len(bundle_data) < 1000:
            continue
        bundle_args.append((i, bundle_data, OUTPUT_DIR))
    
    print(f"Processing {len(bundle_args)} bundles...")
    
    # Process sequentially (UnityPy has thread safety issues)
    all_results = []
    asset_types = Counter()
    total = len(bundle_args)
    
    for idx, args in enumerate(bundle_args):
        if idx % 200 == 0:
            print(f"  [{idx}/{total}] ({100*idx/total:.0f}%) - {len(all_results)} assets found...")
        results = extract_bundle(args)
        all_results.extend(results)
        for r in results:
            asset_types[r["type"]] += 1
    
    print(f"\n=== Extraction Complete ===")
    print(f"Total assets extracted: {len(all_results)}")
    print("\nAssets by type:")
    for t, c in asset_types.most_common():
        print(f"  {t}: {c}")
    
    # Save mapping for reference
    mapping = {"asset_types": dict(asset_types), "assets": all_results}
    with open(MAPPING_FILE, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2, ensure_ascii=False)
    print(f"\nMapping saved to {MAPPING_FILE}")
    print(f"Output directory: {os.path.abspath(OUTPUT_DIR)}")

if __name__ == "__main__":
    main()
