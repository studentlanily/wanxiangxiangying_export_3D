import os
import re
import shutil

ASSET_DIR = r"extracted_assets"
OUTPUT_DIR = r"export_spine"

TEXTASSET_DIR = os.path.join(ASSET_DIR, "TextAsset")
TEXTURE_DIR = os.path.join(ASSET_DIR, "Texture2D")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def strip_skel_header(data):
    """Strip custom header from Spine .skel.bin files.
    The header is: marker(1) + base64_key(N) + version_len(1) + version_str.
    We search for the standard Spine version string pattern like "3.8.75".
    """
    if len(data) < 4:
        return data
    # Search for version string pattern (e.g. "3.8.75")
    match = re.search(rb'\x07(\d+\.\d+\.\d+)', data[:128])
    if match:
        return data[match.start():]
    return data

def parse_atlas(atlas_text):
    """Parse Spine atlas text to extract referenced PNG file names."""
    pngs = []
    for line in atlas_text.splitlines():
        line = line.strip()
        if line.lower().endswith('.png'):
            pngs.append(line)
    return pngs

def find_png_in_texture_dir(png_name):
    """Find a matching PNG in the Texture2D directory."""
    for f in os.listdir(TEXTURE_DIR):
        fn_lower = f.lower()
        pn_lower = png_name.lower()
        if fn_lower == pn_lower:
            return os.path.join(TEXTURE_DIR, f)
    return None

def main():
    atlas_files = [f for f in os.listdir(TEXTASSET_DIR) if f.endswith('.atlas.bin')]
    skel_files = [f for f in os.listdir(TEXTASSET_DIR) if f.endswith('.skel.bin')]

    # Process atlas files + textures
    atlas_count = 0
    texture_count = 0
    for atlas_file in atlas_files:
        src_path = os.path.join(TEXTASSET_DIR, atlas_file)
        try:
            with open(src_path, 'r', encoding='utf-8', errors='replace') as f:
                atlas_text = f.read()
        except:
            continue

        # Determine group (xiaoren, lihui, touxiang, etc.)
        parts = atlas_file.replace('.atlas.bin', '').split('_', 2)
        group = parts[1] if len(parts) > 1 else "other"
        char_name = atlas_file.replace('.atlas.bin', '')

        char_dir = os.path.join(OUTPUT_DIR, group, char_name)
        os.makedirs(char_dir, exist_ok=True)

        # Save atlas text
        atlas_out = os.path.join(char_dir, f"{char_name}.atlas")
        with open(atlas_out, 'w', encoding='utf-8') as f:
            f.write(atlas_text)
        atlas_count += 1

        # Find matching textures
        ref_pngs = parse_atlas(atlas_text)
        for png_name in ref_pngs:
            png_path = find_png_in_texture_dir(png_name)
            if png_path:
                dst = os.path.join(char_dir, png_name)
                shutil.copy2(png_path, dst)
                texture_count += 1
            else:
                print(f"  [!] Texture not found: {png_name} (for {char_name})")

    # Process skeleton files
    skel_count = 0
    for skel_file in skel_files:
        src_path = os.path.join(TEXTASSET_DIR, skel_file)
        try:
            with open(src_path, 'rb') as f:
                raw = f.read()
        except:
            continue

        data = strip_skel_header(raw)
        parts = skel_file.replace('.skel.bin', '').split('_', 2)
        group = parts[1] if len(parts) > 1 else "other"
        char_name = skel_file.replace('.skel.bin', '')

        char_dir = os.path.join(OUTPUT_DIR, group, char_name)
        os.makedirs(char_dir, exist_ok=True)

        skel_out = os.path.join(char_dir, f"{char_name}.skel")
        with open(skel_out, 'wb') as f:
            f.write(data)
        skel_count += 1

    # Summary
    print(f"=== Spine Extraction Complete ===")
    print(f"Atlas files: {atlas_count}")
    print(f"Skeleton files: {skel_count}")
    print(f"Textures copied: {texture_count}")
    print(f"Output: {os.path.abspath(OUTPUT_DIR)}")

    # List groups
    groups = [d for d in os.listdir(OUTPUT_DIR) if os.path.isdir(os.path.join(OUTPUT_DIR, d))]
    print(f"\nGroups: {len(groups)}")
    for g in sorted(groups):
        chars = len(os.listdir(os.path.join(OUTPUT_DIR, g)))
        print(f"  {g}: {chars} characters")

if __name__ == "__main__":
    main()
