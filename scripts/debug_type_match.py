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

# Test a few specific bundles for type name matching
test_indices = [1, 3, 6, 15, 19]

# Also check if there's an issue with the container iteration
for idx in test_indices:
    pos = positions[idx]
    next_pos = data.find(b'UnityFS', pos + 1)
    if next_pos < 0:
        next_pos = len(data)
    bundle = data[pos:next_pos]
    
    try:
        env = UnityPy.load(bundle)
        print(f"Bundle {idx}:")
        for ap, obj in env.container.items():
            tname = obj.type.name
            print(f"  type.name = '{tname}' (repr={repr(tname)})")
            
            # Check if the extract_streamed type matching would work
            if tname in ("AudioClip", "AnimationClip", "GameObject", "Material", "MonoBehaviour", "Animator"):
                print(f"    -> WOULD MATCH!")
            else:
                print(f"    -> no match")
        
        print()
    except Exception as e:
        print(f"Bundle {idx}: Error - {e}\n")
