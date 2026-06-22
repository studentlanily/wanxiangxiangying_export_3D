import os
import sys
from pathlib import Path
import UnityPy

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
OUTPUT_DIR = r"extracted_assets"

def extract_assets():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    env = UnityPy.load(ASSET_PATH)
    
    containers = []
    try:
        containers = list(env.container.items())
    except:
        pass
    
    print(f"Total items in container: {len(containers)}")
    
    for asset_path, obj in containers:
        try:
            dest_dir = os.path.join(OUTPUT_DIR, os.path.dirname(asset_path))
            os.makedirs(dest_dir, exist_ok=True)
            dest = os.path.join(OUTPUT_DIR, asset_path)
            data = obj.read()
            
            # Textures
            if obj.type.name == "Texture2D":
                try:
                    img = data.image
                    if img:
                        p = dest + ".png"
                        img.save(p)
                        print(f"[Texture] {asset_path} -> {p}")
                except:
                    # Try binary
                    try:
                        p = dest + ".bin"
                        with open(p, "wb") as f:
                            f.write(data.image_data)
                        print(f"[Texture-BIN] {asset_path} -> {p}")
                    except:
                        pass
            
            # Sprites
            elif obj.type.name == "Sprite":
                try:
                    img = data.image
                    if img:
                        p = dest + ".png"
                        img.save(p)
                        print(f"[Sprite] {asset_path} -> {p}")
                except:
                    pass
            
            # AudioClip
            elif obj.type.name == "AudioClip":
                try:
                    audio_data = data.audio_data
                    if audio_data:
                        fmt = getattr(data, 'format', 0)
                        ext_map = {0: "wav", 1: "ogg", 2: "mp3", 3: "aiff", 4: "xm", 5: "mod", 6: "s3m"}
                        ext = ext_map.get(fmt, "raw")
                        p = dest + f".{ext}"
                        with open(p, "wb") as f:
                            f.write(audio_data)
                        print(f"[Audio] {asset_path} -> {p}")
                except Exception as e:
                    print(f"[Audio-err] {asset_path}: {e}")
            
            # Mesh
            elif obj.type.name == "Mesh":
                try:
                    p = dest + ".obj"
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(data.export())
                    print(f"[Mesh] {asset_path} -> {p}")
                except Exception as e:
                    print(f"[Mesh-err] {asset_path}: {e}")
            
            # AnimationClip
            elif obj.type.name == "AnimationClip":
                try:
                    p = dest + ".json"
                    import json
                    dump = data.dump()
                    with open(p, "w", encoding="utf-8") as f:
                        if isinstance(dump, (dict, list)):
                            json.dump(dump, f, indent=2, default=str)
                        else:
                            f.write(str(dump))
                    print(f"[Animation] {asset_path} -> {p}")
                except Exception as e:
                    print(f"[Anim-err] {asset_path}: {e}")
            
            # Animator
            elif obj.type.name == "Animator":
                try:
                    p = dest + ".json"
                    dump = data.dump()
                    with open(p, "w", encoding="utf-8") as f:
                        import json
                        json.dump(dump, f, indent=2, default=str)
                    print(f"[Animator] {asset_path} -> {p}")
                except:
                    pass
            
            # GameObject / Transform / etc (dump readable)
            elif obj.type.name in ("GameObject", "Transform", "RectTransform",
                                    "Material", "Shader", "TextAsset", "MonoBehaviour",
                                    "Avatar", "RuntimeAnimatorController"):
                try:
                    dump = data.dump() if hasattr(data, 'dump') else str(data)
                    p = dest + ".json"
                    with open(p, "w", encoding="utf-8") as f:
                        import json
                        if isinstance(dump, (dict, list)):
                            json.dump(dump, f, indent=2, default=str)
                        else:
                            f.write(str(dump))
                    print(f"[{obj.type.name}] {asset_path} -> {p}")
                except:
                    pass
            
            # Scene - SerializedFile
            elif obj.type.name == "Scene":
                try:
                    p = dest + ".unity"
                    # Scene objects have serialized data
                    dump = data.dump() if hasattr(data, 'dump') else str(data)
                    with open(p, "w", encoding="utf-8") as f:
                        import json
                        if isinstance(dump, (dict, list)):
                            json.dump(dump, f, indent=2, default=str)
                        else:
                            f.write(str(dump))
                    print(f"[Scene] {asset_path} -> {p}")
                except:
                    pass
            
            # Font
            elif obj.type.name == "Font":
                try:
                    font_data = data.font_data
                    if font_data:
                        p = dest + ".ttf"
                        with open(p, "wb") as f:
                            f.write(font_data)
                        print(f"[Font] {asset_path} -> {p}")
                except:
                    pass
            
            # VideoClip
            elif obj.type.name == "VideoClip":
                try:
                    vd = data.video_data
                    if vd:
                        p = dest + ".mp4"
                        with open(p, "wb") as f:
                            f.write(vd)
                        print(f"[Video] {asset_path} -> {p}")
                except:
                    pass
            
            else:
                # Generic dump for other types
                try:
                    dump = data.dump() if hasattr(data, 'dump') else None
                    if dump:
                        p = dest + ".json"
                        with open(p, "w", encoding="utf-8") as f:
                            import json
                            json.dump(dump, f, indent=2, default=str)
                        print(f"[{obj.type.name}] {asset_path} -> {p}")
                except:
                    pass
            
        except Exception as e:
            print(f"[Error] {asset_path}: {e}", file=sys.stderr)
    
    # Also try enumerating by type for assets not in container
    print("\n--- Enumerating by asset type ---")
    for obj in env.objects:
        try:
            if obj.type.name in ("Texture2D", "Sprite", "AudioClip", "Mesh", "AnimationClip", "TextAsset", "MonoBehaviour"):
                data = obj.read()
                # Pick a filename from obj
                name = getattr(data, 'name', None) or obj.path_id
                safe_name = "".join(c if c.isalnum() or c in '._- ' else '_' for c in str(name))
                type_dir = os.path.join(OUTPUT_DIR, obj.type.name)
                os.makedirs(type_dir, exist_ok=True)
                dest = os.path.join(type_dir, safe_name)
                
                if obj.type.name == "Texture2D":
                    try:
                        img = data.image
                        if img:
                            img.save(dest + ".png")
                            print(f"[Texture] {obj.type.name}/{safe_name}.png")
                    except:
                        pass
                
                elif obj.type.name == "AudioClip":
                    try:
                        audio_data = data.audio_data
                        if audio_data:
                            fmt = getattr(data, 'format', 0)
                            ext_map = {0: "wav", 1: "ogg", 2: "mp3", 3: "aiff"}
                            ext = ext_map.get(fmt, "raw")
                            with open(dest + f".{ext}", "wb") as f:
                                f.write(audio_data)
                            print(f"[Audio] {safe_name}.{ext}")
                    except:
                        pass
                
                elif obj.type.name == "Mesh":
                    try:
                        with open(dest + ".obj", "w", encoding="utf-8") as f:
                            f.write(data.export())
                        print(f"[Mesh] {safe_name}.obj")
                    except:
                        pass
                
                elif obj.type.name == "AnimationClip":
                    try:
                        with open(dest + ".json", "w", encoding="utf-8") as f:
                            import json
                            json.dump(data.dump(), f, indent=2, default=str)
                        print(f"[Animation] {safe_name}.json")
                    except:
                        pass
                
                elif obj.type.name == "TextAsset":
                    try:
                        txt = data.text or data.script or (data.m_Script if hasattr(data, 'm_Script') else None)
                        if txt:
                            with open(dest + ".txt", "w", encoding="utf-8") as f:
                                f.write(str(txt))
                            print(f"[TextAsset] {safe_name}.txt")
                    except:
                        pass
        
        except Exception as e:
            pass
    
    print("\nExtraction complete!")

if __name__ == "__main__":
    extract_assets()
