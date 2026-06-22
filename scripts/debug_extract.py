import UnityPy
import os

with open(r'assets\DEA5626E0B62132957523F4E8D21CBE7.data', 'rb') as f:
    data = f.read()

positions = []
pos = 0
for _ in range(100):
    pos = data.find(b'UnityFS', pos)
    if pos < 0:
        break
    positions.append(pos)
    pos += 1

# Test a selection of bundles
for idx in [1, 3, 6, 15, 19, 50, 100, 200]:
    if idx >= len(positions):
        continue
    pos = positions[idx]
    next_pos = data.find(b'UnityFS', pos + 1)
    if next_pos < 0:
        next_pos = len(data)
    bundle = data[pos:next_pos]
    
    print(f"Bundle {idx}: size={len(bundle)}")
    
    try:
        env = UnityPy.load(bundle)
        bf = list(env.files.values())[0]
        file_names = list(bf.files.keys())
        print(f"  Files: {file_names[:5]}")
        
        for ap, obj in env.container.items():
            print(f"  Asset: {ap}")
            print(f"    Type: {obj.type.name}")
            
            if obj.type.name == "AudioClip":
                d = obj.read()
                print(f"    Name: {getattr(d, 'm_Name', '?')}")
                stream = getattr(d, 'm_Resource', None) or getattr(d, 'm_Stream', None)
                if stream:
                    print(f"    Stream path={getattr(stream, 'path', '?')} off={getattr(stream, 'offset', '?')} sz={getattr(stream, 'size', '?')}")
                ad = getattr(d, 'm_AudioData', None)
                print(f"    m_AudioData: type={type(ad).__name__} len={len(ad) if ad else 0}")
                
                # Try reading from resource
                for fname, fobj in bf.files.items():
                    if '.resource' in fname:
                        print(f"    Resource file '{fname}' has size {fobj.Length}")
                        if stream and hasattr(stream, 'offset'):
                            try:
                                fobj.seek(stream.offset)
                                rdata = fobj.read(stream.size)
                                print(f"    Read {len(rdata)} bytes from resource")
                                if rdata[:4] == b'OggS':
                                    print(f"    Detected OGG format!")
                            except Exception as e:
                                print(f"    Resource read error: {e}")
    
    except Exception as e:
        print(f"  Error: {e}")
    
    print()
