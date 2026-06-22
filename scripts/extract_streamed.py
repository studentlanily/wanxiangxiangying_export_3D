import os
import sys
import json
import UnityPy
from collections import Counter

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
OUTPUT_DIR = r"extracted_assets_v2"

def extract_streamed_assets(bundle_data, base_dir):
    """Extract streamed assets (AudioClip, AnimationClip, etc.)"""
    results = {}
    
    try:
        env = UnityPy.load(bundle_data)
    except:
        return results
    
    # Get assets_file reference for resource access
    bf = list(env.files.values())[0]
    
    for asset_path, obj in env.container.items():
        try:
            d = obj.read()
        except:
            continue
        
        type_name = obj.type.name
        name = getattr(d, 'm_Name', None) or getattr(d, 'name', None) or str(obj.path_id)
        safe_name = "".join(c if c.isalnum() or c in '._- ' else '_' for c in str(name))[:80]
        
        base_type_dir = os.path.join(base_dir, type_name)
        os.makedirs(base_type_dir, exist_ok=True)
        prefix = os.path.join(base_type_dir, safe_name)
        
        # === AudioClip ===
        if type_name == "AudioClip":
            sample_rate = getattr(d, 'm_Frequency', 0)
            channels = getattr(d, 'm_Channels', 0)
            bits = getattr(d, 'm_BitsPerSample', 16)
            comp = getattr(d, 'm_CompressionFormat', 0)
            
            # Method 1: read from resource stream
            stream = getattr(d, 'm_Resource', None) or getattr(d, 'm_Stream', None)
            audio_data = None
            
            if stream and hasattr(stream, 'size') and stream.size > 0:
                path = stream.path if hasattr(stream, 'path') else ''
                offset = stream.offset if hasattr(stream, 'offset') else 0
                size = stream.size if hasattr(stream, 'size') else 0
                
                # Find resource file in bundle
                for fname, fobj in bf.files.items():
                    if fname.endswith('.resource'):
                        try:
                            fobj.seek(offset)
                            audio_data = fobj.read(size)
                            break
                        except:
                            pass
            
            # Method 2: try m_AudioData
            if not audio_data:
                audio_data = getattr(d, 'm_AudioData', None)
                if audio_data and isinstance(audio_data, str):
                    audio_data = audio_data.encode('utf-8', errors='surrogatepass')
            
            if audio_data and len(audio_data) > 0:
                # Determine extension
                ext_map = {0: "wav", 1: "ogg", 2: "mp3", 3: "aiff"}
                ext = ext_map.get(comp, "ogg")
                
                # Try to detect format from magic bytes
                if len(audio_data) >= 4:
                    if audio_data[:4] == b'OggS':
                        ext = "ogg"
                    elif audio_data[:4] == b'RIFF':
                        ext = "wav"
                    elif audio_data[:2] == b'\xff\xfb' or audio_data[:2] == b'\xff\xf3':
                        ext = "mp3"
                
                outpath = f"{prefix}.{ext}"
                with open(outpath, "wb") as f:
                    f.write(audio_data)
                results[asset_path] = ("AudioClip", outpath)
                print(f"  [Audio] {name}.{ext}")
                continue
            
            # Method 3: save raw resource data as-is
            if stream and hasattr(stream, 'size') and stream.size > 0:
                for fname, fobj in bf.files.items():
                    if fname.endswith('.resource'):
                        try:
                            fobj.seek(stream.offset)
                            raw = fobj.read(stream.size)
                            if raw:
                                outpath = f"{prefix}.raw"
                                with open(outpath, "wb") as f:
                                    f.write(raw)
                                results[asset_path] = ("AudioClip", outpath)
                                print(f"  [Audio-Raw] {name}.raw ({len(raw)} bytes)")
                        except:
                            pass
        
        # === AnimationClip ===
        elif type_name == "AnimationClip":
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    outpath = f"{prefix}.json"
                    with open(outpath, "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    results[asset_path] = ("AnimationClip", outpath)
                    print(f"  [Anim] {name}.json")
            except:
                pass
        
        # === GameObject ===
        elif type_name == "GameObject" or type_name == "Transform" or type_name == "RectTransform":
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    outpath = f"{prefix}.json"
                    with open(outpath, "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    results[asset_path] = (type_name, outpath)
                    print(f"  [{type_name}] {name}.json")
            except:
                pass
        
        # === Material / Shader ===
        elif type_name in ("Material", "Shader"):
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    outpath = f"{prefix}.json"
                    with open(outpath, "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    results[asset_path] = (type_name, outpath)
                    print(f"  [{type_name}] {name}.json")
            except:
                pass
        
        # === MonoBehaviour ===
        elif type_name == "MonoBehaviour":
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    outpath = f"{prefix}.json"
                    with open(outpath, "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    results[asset_path] = (type_name, outpath)
            except:
                pass
        
        # === Animator / Avatar / Controller ===
        elif type_name in ("Animator", "Avatar", "RuntimeAnimatorController"):
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    outpath = f"{prefix}.json"
                    with open(outpath, "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    results[asset_path] = (type_name, outpath)
                    print(f"  [{type_name}] {name}.json")
            except:
                pass
    
    return results

def main():
    print(f"Reading {ASSET_PATH}...")
    with open(ASSET_PATH, 'rb') as f:
        data = f.read()
    
    # Find all bundle positions
    positions = []
    pos = 0
    while True:
        pos = data.find(b'UnityFS', pos)
        if pos < 0:
            break
        positions.append(pos)
        pos += 1
    
    print(f"Found {len(positions)} bundles")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    total_extracted = 0
    type_counts = Counter()
    skipped = 0
    
    for idx in range(1, len(positions)):
        if idx % 1000 == 0:
            print(f"Progress: {idx}/{len(positions)-1} ({total_extracted} extracted so far)...")
        
        pos = positions[idx]
        next_pos = data.find(b'UnityFS', pos + 1)
        if next_pos < 0:
            next_pos = len(data)
        bundle_data = data[pos:next_pos]
        
        if len(bundle_data) < 1000:
            skipped += 1
            continue
        
        try:
            results = extract_streamed_assets(bundle_data, OUTPUT_DIR)
            for ap, (typ, path) in results.items():
                total_extracted += 1
                type_counts[typ] += 1
        except:
            pass
    
    print(f"\n=== Targeted Extraction Complete ===")
    print(f"Total streamed assets extracted: {total_extracted}")
    print(f"Skipped (too small): {skipped}")
    print("\nBy type:")
    for t, c in type_counts.most_common():
        print(f"  {t}: {c}")
    print(f"\nOutput: {os.path.abspath(OUTPUT_DIR)}")

if __name__ == "__main__":
    main()
