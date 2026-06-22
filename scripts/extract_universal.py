import UnityPy
import json
import os

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
OUTPUT_DIR = r"extracted_all"

os.makedirs(OUTPUT_DIR, exist_ok=True)

with open(ASSET_PATH, 'rb') as f:
    data = f.read()

positions = []
pos = 0
while True:
    pos = data.find(b'UnityFS', pos)
    if pos < 0:
        break
    positions.append(pos)
    pos += 1

print(f"Found {len(positions)} bundles")

total = 0
type_counts = {}

for idx in range(1, len(positions)):
    if idx % 500 == 0:
        print(f"Progress: {idx}/{len(positions)-1} ({total} assets)")
    
    pos = positions[idx]
    next_pos = data.find(b'UnityFS', pos + 1)
    if next_pos < 0:
        next_pos = len(data)
    bundle_data = data[pos:next_pos]
    
    if len(bundle_data) < 1000:
        continue
    
    try:
        env = UnityPy.load(bundle_data)
        bf = list(env.files.values())[0]
        
        for asset_path, obj in env.container.items():
            t = obj.type.name
            type_counts[t] = type_counts.get(t, 0) + 1
            total += 1
            
            # Build output path from asset path
            rel_path = asset_path.lstrip('/')
            if rel_path.startswith('assets/'):
                rel_path = rel_path[7:]
            
            out_full = os.path.join(OUTPUT_DIR, rel_path)
            out_dir = os.path.dirname(out_full)
            os.makedirs(out_dir, exist_ok=True)
            
            try:
                d = obj.read()
            except:
                continue
            
            # Texture2D
            if t == "Texture2D":
                try:
                    img = d.image
                    if img:
                        img.save(out_full + ".png")
                        continue
                except:
                    pass
                try:
                    raw = d.image_data if hasattr(d, 'image_data') else None
                    if raw and len(raw) > 0:
                        if isinstance(raw, str):
                            raw = raw.encode('utf-8', errors='surrogatepass')
                        with open(out_full + ".bin", "wb") as f:
                            f.write(raw)
                        continue
                except:
                    pass
            
            # Sprite
            elif t == "Sprite":
                try:
                    img = d.image
                    if img:
                        img.save(out_full + ".png")
                        continue
                except:
                    pass
            
            # AudioClip
            elif t == "AudioClip":
                try:
                    # Read from resource stream
                    stream = getattr(d, 'm_Resource', None) or getattr(d, 'm_Stream', None)
                    audio_data = None
                    
                    if stream:
                        off = getattr(stream, 'offset', 0) or getattr(stream, 'Offset', 0)
                        sz = getattr(stream, 'size', 0) or getattr(stream, 'Size', 0)
                        if sz > 0:
                            for fname, fobj in bf.files.items():
                                if '.resource' in fname or '.resS' in fname:
                                    try:
                                        fobj.seek(off)
                                        audio_data = fobj.read(sz)
                                        break
                                    except:
                                        pass
                    
                    if not audio_data:
                        audio_data = getattr(d, 'm_AudioData', None)
                        if isinstance(audio_data, str):
                            audio_data = audio_data.encode('utf-8', errors='surrogatepass')
                    
                    if audio_data and len(audio_data) > 0:
                        ext = "bin"
                        if audio_data[:4] == b'OggS': ext = "ogg"
                        elif audio_data[:4] == b'RIFF': ext = "wav"
                        elif audio_data[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xfa'): ext = "mp3"
                        with open(out_full + f".{ext}", "wb") as f:
                            f.write(audio_data)
                        continue
                except:
                    pass
                
                # Save raw bytes from object_reader as fallback
                try:
                    raw = obj.get_raw_data() if hasattr(obj, 'get_raw_data') else None
                    if raw:
                        with open(out_full + ".bin", "wb") as f:
                            f.write(raw)
                        continue
                except:
                    pass
            
            # Mesh
            elif t == "Mesh":
                try:
                    exp = d.export()
                    if exp:
                        with open(out_full + ".obj", "w", encoding="utf-8") as f:
                            f.write(exp)
                        continue
                except:
                    pass
            
            # TextAsset
            elif t == "TextAsset":
                try:
                    script = d.m_Script
                    if script:
                        if isinstance(script, str):
                            data_bytes = script.encode('utf-8', errors='surrogatepass')
                        else:
                            data_bytes = script
                        # Detect if it's text or binary
                        try:
                            text = data_bytes.decode('utf-8')
                            if all(c.isprintable() or c in '\n\r\t' for c in text[:1000]):
                                with open(out_full + ".txt", "w", encoding="utf-8") as f:
                                    f.write(text)
                                continue
                        except:
                            pass
                        with open(out_full + ".bin", "wb") as f:
                            f.write(data_bytes)
                        continue
                except:
                    pass
            
            # Try to save raw data for any other type
            try:
                raw = obj.get_raw_data() if hasattr(obj, 'get_raw_data') else None
                if not raw:
                    # Try reading from object reader
                    reader = obj.reader if hasattr(obj, 'reader') else None
                    if reader:
                        reader.seek(obj.data_offset if hasattr(obj, 'data_offset') else 0)
                        raw = reader.read(obj.data_size if hasattr(obj, 'data_size') else reader.Length)
                if raw and len(raw) > 0:
                    with open(out_full + ".bin", "wb") as f:
                        f.write(raw)
            except:
                pass
            
    except Exception as e:
        pass

print(f"\n=== Extraction Complete ===")
print(f"Total assets: {total}")
print(f"Output: {os.path.abspath(OUTPUT_DIR)}")
print(f"\nAll types found:")
for t, c in sorted(type_counts.items(), key=lambda x: -x[1]):
    print(f"  {t}: {c}")
