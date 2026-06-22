import os
import sys
import json
import struct
from pathlib import Path
import UnityPy

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
OUTPUT_DIR = r"extracted_assets_v2"
MAPPING_FILE = r"export\asset_mapping_v2.json"

try:
    import soundfile as sf
    HAS_SF = True
except:
    HAS_SF = False

try:
    import numpy as np
    HAS_NP = True
except:
    HAS_NP = False

def save_pcm_as_wav(data, sample_rate, channels, bits_per_sample, outpath):
    """Convert raw PCM audio data to WAV"""
    if HAS_SF and HAS_NP:
        try:
            dtype_map = {8: np.int16, 16: np.int16, 24: np.int32, 32: np.float32}
            dtype = dtype_map.get(bits_per_sample, np.int16)
            if bits_per_sample == 8:
                audio = np.frombuffer(data, dtype=np.uint8).astype(np.float32) - 128.0
                audio = (audio / 128.0).astype(np.float32)
                sf.write(outpath, audio, sample_rate, subtype='PCM_16')
            elif bits_per_sample == 16:
                audio = np.frombuffer(data, dtype=np.int16)
                sf.write(outpath, audio, sample_rate, subtype='PCM_16')
            elif bits_per_sample == 24:
                audio = np.frombuffer(data, dtype=np.uint8)
                audio = audio.reshape(-1, 3).astype(np.int32)
                audio = (audio[:, 0] | (audio[:, 1] << 8) | (audio[:, 2] << 16))
                audio = np.where(audio > 0x7FFFFF, audio - 0x1000000, audio)
                sf.write(outpath, audio, sample_rate, subtype='PCM_24')
            else:
                return False
            return True
        except:
            pass
    # Fallback: write raw PCM as .raw
    try:
        with open(outpath + f"_{sample_rate}hz_{channels}ch_{bits_per_sample}bit.raw", "wb") as f:
            f.write(data)
        return True
    except:
        return False

def get_audio_from_clip(d, assets_file):
    """Extract audio data from AudioClip, handling streamed data"""
    # Try direct audio_data if available
    audio = getattr(d, 'audio_data', None) or getattr(d, 'm_AudioData', None)
    if audio and len(audio) > 0:
        if isinstance(audio, str):
            audio = audio.encode('utf-8', errors='surrogatepass')
        return audio
    
    # Try to read from resource stream
    m_Stream = getattr(d, 'm_Resource', None) or getattr(d, 'm_Stream', None)
    if m_Stream and hasattr(m_Stream, 'path') and hasattr(m_Stream, 'size') and m_Stream.size > 0:
        path = m_Stream.path if hasattr(m_Stream, 'path') else ''
        offset = m_Stream.offset if hasattr(m_Stream, 'offset') else 0
        size = m_Stream.size if hasattr(m_Stream, 'size') else m_Stream.Size if hasattr(m_Stream, 'Size') else 0
        
        if size > 0 and assets_file:
            # Try to find resource file
            res_name = f"{path}.resource" if path else None
            if res_name and hasattr(assets_file, 'files') and res_name in assets_file.files:
                reader = assets_file.files[res_name]
                if hasattr(reader, 'read'):
                    reader.seek(offset)
                    try:
                        return reader.read(size)
                    except:
                        pass
    
    return None

def extract_bundle_assets(env, bundle_name, base_dir):
    """Extract all assets from a UnityPy environment"""
    results = []
    
    for asset_path, obj in env.container.items():
        try:
            d = obj.read()
        except:
            continue
        
        name = getattr(d, 'm_Name', None) or getattr(d, 'name', None) or str(obj.path_id)
        safe_name = "".join(c if c.isalnum() or c in '._- ' else '_' for c in str(name))[:100]
        type_name = obj.type.name
        
        type_dir = os.path.join(base_dir, type_name)
        os.makedirs(type_dir, exist_ok=True)
        dest_prefix = os.path.join(type_dir, safe_name)
        exported = False
        
        # Texture2D
        if type_name == "Texture2D":
            try:
                img = d.image
                if img:
                    img.save(dest_prefix + ".png")
                    exported = True
            except:
                pass
            if not exported and hasattr(d, 'image_data') and d.image_data and len(d.image_data) > 0:
                raw = d.image_data
                if isinstance(raw, str):
                    raw = raw.encode('utf-8', errors='surrogatepass')
                with open(dest_prefix + ".bin", "wb") as f:
                    f.write(raw)
                exported = True
        
        # Sprite
        elif type_name == "Sprite":
            try:
                img = d.image
                if img:
                    img.save(dest_prefix + ".png")
                    exported = True
            except:
                pass
        
        # AudioClip
        elif type_name == "AudioClip":
            sample_rate = getattr(d, 'm_Frequency', 0)
            channels = getattr(d, 'm_Channels', 0)
            bits = getattr(d, 'm_BitsPerSample', 16)
            comp = getattr(d, 'm_CompressionFormat', 0)
            load_type = getattr(d, 'm_LoadType', 0)
            
            # Get the assets_file for streamed data access
            assets_file = getattr(d, 'assets_file', None)
            audio_data = get_audio_from_clip(d, assets_file)
            
            if audio_data and len(audio_data) > 0:
                # Try to convert to common audio format
                if load_type == 0:  # DecompressOnLoad - already decoded
                    if sample_rate > 0 and channels > 0:
                        if save_pcm_as_wav(audio_data, sample_rate, channels, bits, dest_prefix + ".wav"):
                            exported = True
                        else:
                            with open(dest_prefix + ".raw", "wb") as f:
                                f.write(audio_data)
                            exported = True
                    else:
                        ext_map = {0: "wav", 1: "ogg", 2: "mp3", 3: "aiff"}
                        ext = ext_map.get(comp, "raw")
                        with open(dest_prefix + f".{ext}", "wb") as f:
                            f.write(audio_data)
                        exported = True
                else:
                    # Compressed - write as-is
                    ext_map = {0: "wav", 1: "ogg", 2: "mp3", 3: "aiff", 4: "xm", 5: "mod", 6: "s3m"}
                    ext = ext_map.get(comp, "raw")
                    with open(dest_prefix + f".{ext}", "wb") as f:
                        f.write(audio_data)
                    exported = True
        
        # Mesh
        elif type_name == "Mesh":
            try:
                exp = d.export()
                if exp:
                    with open(dest_prefix + ".obj", "w", encoding="utf-8") as f:
                        f.write(exp)
                    exported = True
            except:
                pass
        
        # TextAsset
        elif type_name == "TextAsset":
            try:
                script = d.m_Script
                if script:
                    if isinstance(script, str):
                        # Try to detect text vs binary
                        if all(32 <= ord(c) < 127 or c in '\n\r\t' for c in script[:1000]):
                            with open(dest_prefix + ".txt", "w", encoding="utf-8", errors="replace") as f:
                                f.write(script)
                        else:
                            data_bytes = script.encode('utf-8', errors='surrogatepass')
                            with open(dest_prefix + ".bin", "wb") as f:
                                f.write(data_bytes)
                    else:
                        with open(dest_prefix + ".bin", "wb") as f:
                            f.write(script)
                    exported = True
            except:
                pass
        
        # AnimationClip
        elif type_name == "AnimationClip":
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    with open(dest_prefix + ".json", "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    exported = True
            except:
                pass
        
        # Animator
        elif type_name == "Animator":
            try:
                dump = d.dump() if hasattr(d, 'dump') else None
                if dump:
                    with open(dest_prefix + ".json", "w", encoding="utf-8") as f:
                        json.dump(dump, f, indent=2, default=str, ensure_ascii=False)
                    exported = True
            except:
                pass
        
        # Font
        elif type_name == "Font":
            try:
                fd = d.font_data if hasattr(d, 'font_data') else None
                if fd:
                    with open(dest_prefix + ".ttf", "wb") as f:
                        f.write(fd)
                    exported = True
            except:
                pass
        
        # VideoClip
        elif type_name == "VideoClip":
            try:
                vd = d.video_data if hasattr(d, 'video_data') else None
                if vd:
                    with open(dest_prefix + ".mp4", "wb") as f:
                        f.write(vd)
                    exported = True
            except:
                pass
        
        # Generic dump for GameObject, Material, MonoBehaviour, etc.
        elif type_name in ("GameObject", "Material", "MonoBehaviour", "Shader",
                           "Avatar", "RuntimeAnimatorController", "QualitySettings", 
                           "AudioMixerController", "AudioMixerGroupController",
                           "AudioMixerSnapshotController", "Cubemap"):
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
                "asset_path": asset_path,
                "type": type_name,
                "name": name,
                "file": os.path.join(type_name, safe_name)
            })
    
    return results

def main():
    print(f"Reading {ASSET_PATH}...")
    with open(ASSET_PATH, 'rb') as f:
        data = f.read()
    print(f"File size: {len(data)} bytes ({len(data)/1024/1024:.1f} MB)")

    # Find all UnityFS bundle positions
    positions = []
    pos = 0
    while True:
        pos = data.find(b'UnityFS', pos)
        if pos < 0:
            break
        positions.append(pos)
        pos += 1
    print(f"Found {len(positions)} UnityFS bundles")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Install optional dependencies message
    if not HAS_SF:
        print("Note: pip install soundfile numpy for better audio conversion")

    from collections import Counter
    all_results = []
    asset_types = Counter()
    total = len(positions) - 1  # skip header bundle
    
    for idx in range(1, len(positions)):
        if idx % 500 == 0:
            print(f"  [{idx}/{total}] ({100*idx/total:.0f}%) - {len(all_results)} assets...")
        
        pos = positions[idx]
        next_pos = data.find(b'UnityFS', pos + 1)
        if next_pos < 0:
            next_pos = len(data)
        bundle_data = data[pos:next_pos]
        
        if len(bundle_data) < 1000:
            continue
        
        try:
            env = UnityPy.load(bundle_data)
            bundle_name = f"bundle_{idx:05d}"
            results = extract_bundle_assets(env, bundle_name, OUTPUT_DIR)
            all_results.extend(results)
            for r in results:
                asset_types[r["type"]] += 1
        except:
            pass
    
    print(f"\n=== Extraction Complete ===")
    print(f"Total assets: {len(all_results)}")
    print(f"Output: {os.path.abspath(OUTPUT_DIR)}")
    print("\nBy type:")
    for t, c in asset_types.most_common():
        print(f"  {t}: {c}")
    
    with open(MAPPING_FILE, "w", encoding="utf-8") as f:
        json.dump({"asset_types": dict(asset_types), "assets": all_results}, 
                  f, indent=2, ensure_ascii=False)
    print(f"\nMapping saved to {MAPPING_FILE}")

if __name__ == "__main__":
    main()
