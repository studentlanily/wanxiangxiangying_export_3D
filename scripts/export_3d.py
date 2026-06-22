"""
3D资源导出工具 - 按角色/场景自动归类
用法: python export_3d.py [角色名]
示例: python export_3d.py          # 导出全部
      python export_3d.py mingren  # 只导出"鸣人"相关
      python export_3d.py boss     # 只导出Boss相关
"""
import os
import sys
import re
import UnityPy
from collections import defaultdict

ASSET_PATH = r"assets\DEA5626E0B62132957523F4E8D21CBE7.data"
OUTPUT_DIR = r"export_3d"

def find_matching_textures(mesh_name, textures):
    """Find textures that match a mesh by character name"""
    # Extract base character name (e.g., "role_mingren" from "role_mingren_body_cloth")
    parts = mesh_name.split('_')
    matches = []
    # Try increasingly specific name matches
    for i in range(len(parts), 1, -1):
        prefix = '_'.join(parts[:i])
        for tex_name in textures:
            if tex_name.startswith(prefix) or prefix.startswith(tex_name):
                matches.append(tex_name)
    return matches[:5]  # Return top 5 matches

def organize_by_character():
    """Organize existing OBJ files by character name"""
    mesh_dir = r"extracted_assets\Mesh"
    tex_dir = r"extracted_assets\Texture2D"
    out_dir = OUTPUT_DIR
    
    if not os.path.isdir(mesh_dir):
        print(f"Mesh directory not found: {mesh_dir}")
        print("Run extract_all.py or extract_full.py first")
        return
    
    # Collect all mesh files
    meshes = [f for f in os.listdir(mesh_dir) if f.endswith('.obj')]
    textures = [f.replace('.png', '').replace('.bin', '') for f in os.listdir(tex_dir) 
                if f.endswith('.png') or f.endswith('.bin')]
    
    print(f"Found {len(meshes)} meshes, {len(textures)} textures")
    
    # Group by prefix
    groups = defaultdict(list)
    for m in meshes:
        name = m[:-4]  # Remove .obj
        # Extract category prefix (role_, boss_, scene_, etc.)
        prefix = name.split('_')[0] if '_' in name else 'other'
        # For role_xxx, group by the full role name
        if prefix.startswith('role') or prefix.startswith('boss') or prefix.startswith('shishen') or prefix.startswith('shishou'):
            # role_mingren_body -> role_mingren
            parts = name.split('_')
            group = '_'.join(parts[:3]) if len(parts) >= 3 else '_'.join(parts[:2])
        elif prefix.startswith('scene') or prefix.startswith('scence') or prefix.startswith('sence'):
            group = 'scenes'
        elif prefix.startswith('eff') or prefix.startswith('fx_'):
            group = 'effects'
        else:
            group = 'other'
        
        groups[group].append(name)
    
    # Export organized structure
    for group, items in sorted(groups.items()):
        group_dir = os.path.join(out_dir, group)
        os.makedirs(group_dir, exist_ok=True)
        
        for name in items:
            src_mesh = os.path.join(mesh_dir, name + '.obj')
            if os.path.exists(src_mesh):
                # Copy mesh
                dst = os.path.join(group_dir, name + '.obj')
                with open(src_mesh, 'rb') as sf, open(dst, 'wb') as df:
                    df.write(sf.read())
                
                # Find and link matching textures
                matching = find_matching_textures(name, textures)
                for tex in matching[:3]:
                    tex_src = os.path.join(tex_dir, tex + '.png')
                    if os.path.exists(tex_src):
                        tex_dst = os.path.join(group_dir, tex + '.png')
                        if not os.path.exists(tex_dst):
                            with open(tex_src, 'rb') as sf, open(tex_dst, 'wb') as df:
                                df.write(sf.read())
    
    print(f"\nOrganized into {len(groups)} groups:")
    for g, items in sorted(groups.items()):
        print(f"  {g}/  ({len(items)} models)")


def export_mesh_by_name(filter_name=None):
    """Export meshes directly from bundles, filtered by name"""
    print(f"Reading {ASSET_PATH}...")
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
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    exported = 0
    
    for idx in range(1, len(positions), 100):  # Sample every 100th bundle
        pos = positions[idx]
        next_pos = data.find(b'UnityFS', pos + 1)
        if next_pos < 0:
            next_pos = len(data)
        bundle_data = data[pos:next_pos]
        
        if len(bundle_data) < 10000:
            continue
        
        try:
            env = UnityPy.load(bundle_data)
            for asset_path, obj in env.container.items():
                if obj.type.name != "Mesh":
                    continue
                    
                d = obj.read()
                name = getattr(d, 'm_Name', None) or getattr(d, 'name', '')
                
                # Apply filter
                if filter_name and filter_name.lower() not in name.lower():
                    continue
                
                # Determine output group
                parts = name.split('_')
                if len(parts) >= 2 and parts[0] in ('role', 'boss', 'shishen', 'shishou'):
                    group = '_'.join(parts[:min(3, len(parts))])
                elif parts[0] in ('scene', 'scence', 'sence'):
                    group = 'scenes'
                elif parts[0] in ('eff', 'fx'):
                    group = 'effects'
                else:
                    group = 'other'
                
                group_dir = os.path.join(OUTPUT_DIR, group)
                os.makedirs(group_dir, exist_ok=True)
                
                outpath = os.path.join(group_dir, name + '.obj')
                exp = d.export()
                if exp:
                    with open(outpath, 'w', encoding='utf-8') as f:
                        f.write(exp)
                    exported += 1
                    print(f"  {group}/{name}.obj")
        
        except:
            pass
    
    print(f"\nExported {exported} meshes to {OUTPUT_DIR}/")
    return exported


if __name__ == "__main__":
    if len(sys.argv) > 1:
        keyword = sys.argv[1]
        print(f"Exporting meshes matching: {keyword}")
        export_mesh_by_name(keyword)
    else:
        organize_by_character()
