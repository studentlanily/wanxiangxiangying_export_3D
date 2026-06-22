import UnityPy
import json
import os

OUT = r"export\debug_dumps"
os.makedirs(OUT, exist_ok=True)

with open(r'assets\DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

positions = []
pos = 0
for _ in range(20):
    pos = data.find(b'UnityFS', pos)
    if pos < 0:
        break
    positions.append(pos)
    pos += 1

for idx in [3, 6, 15, 19]:
    if idx >= len(positions):
        continue
    pos = positions[idx]
    next_pos = data.find(b'UnityFS', pos + 1)
    if next_pos < 0:
        next_pos = len(data)
    bundle = data[pos:next_pos]
    
    try:
        env = UnityPy.load(bundle)
        for ap, obj in env.container.items():
            t = obj.type.name
            try:
                d = obj.read()
            except:
                print(f"Bundle {idx}: Cannot read {ap} ({t})")
                continue
            
            name = getattr(d, 'm_Name', None) or getattr(d, 'name', None) or str(obj.path_id)
            safe = "".join(c if c.isalnum() or c in '._- ' else '_' for c in str(name))[:50]
            
            if t == "AnimationClip":
                try:
                    dump = d.dump()
                    if dump:
                        fp = os.path.join(OUT, f"b{idx}_{safe}.json")
                        with open(fp, "w") as f:
                            json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                        print(f"Bundle {idx}: AnimationClip {name} -> DUMP OK ({len(dump)} keys)")
                    else:
                        print(f"Bundle {idx}: AnimationClip {name} -> dump returned None")
                except Exception as e:
                    print(f"Bundle {idx}: AnimationClip {name} -> dump error: {e}")
            
            elif t == "GameObject":
                try:
                    dump = d.dump()
                    if dump:
                        fp = os.path.join(OUT, f"b{idx}_{safe}.json")
                        with open(fp, "w") as f:
                            json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                        print(f"Bundle {idx}: GameObject {name} -> DUMP OK ({len(dump)} keys)")
                    else:
                        print(f"Bundle {idx}: GameObject {name} -> dump returned None")
                except Exception as e:
                    print(f"Bundle {idx}: GameObject {name} -> dump error: {e}")
            
            elif t == "Material":
                try:
                    dump = d.dump()
                    if dump:
                        fp = os.path.join(OUT, f"b{idx}_{safe}.json")
                        with open(fp, "w") as f:
                            json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                        print(f"Bundle {idx}: Material {name} -> DUMP OK")
                    else:
                        print(f"Bundle {idx}: Material {name} -> dump returned None")
                except Exception as e:
                    print(f"Bundle {idx}: Material {name} -> dump error: {e}")
            
            elif t == "AudioClip":
                print(f"Bundle {idx}: AudioClip {name} -> m_AudioData type={type(getattr(d,'m_AudioData',None)).__name__}")
                # Try reading from resource
                bf = list(env.files.values())[0]
                for fn, fobj in bf.files.items():
                    if '.resource' in fn.lower():
                        print(f"  Resource: {fn}, size={fobj.Length}")
                        # Try reading the whole resource
                        fobj.seek(0)
                        rdata = fobj.read(min(10000, fobj.Length))
                        print(f"  First bytes: {rdata[:20].hex()} {rdata[:20]}")
                        if rdata[:4] == b'OggS':
                            print(f"  -> OGG format!")
                            fobj.seek(0)
                            full = fobj.read(fobj.Length)
                            fp = os.path.join(OUT, f"b{idx}_{safe}.ogg")
                            with open(fp, "wb") as f:
                                f.write(full)
                            print(f"  -> Saved as OGG ({len(full)} bytes)")
                        elif rdata[:4] == b'RIFF':
                            print(f"  -> WAV format!")
    except Exception as e:
        print(f"Bundle {idx}: Error: {e}")
