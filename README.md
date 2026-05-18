# wanxiangxiangying_export_3D
对软件万象相印3D资源的解包

## 3D模型 (export_3d/)
1377个Mesh模型，按角色分类，含贴图(PNG)和OBJ文件。

export_3d/
├── role_*/                (100+角色, 含本体/时装/武器)
├── boss_*/                (Boss模型)
├── scenes/                (271个场景模型)
├── shishen_*/             (式神系列)
├── shishou_*/             (式神兽/宠物系列, 29种)
├── effects/               (特效模型)
└── other/                 (其他道具/物品)

## Spine骨骼动画 (export_spine/)
262个Spine角色，标准Spine 3.8格式，含`.atlas`+`.skel`+`.png`。

export_spine/
├── xiaoren/               (46个战斗小人, 含技能动画)
├── lihui/                 (87个角色立绘, 含时装/活动)
├── touxiang/              (108个头像, 分前层/后层)
├── dongtai/               (11个动态角色)
├── wenquan/               (9个温泉场景)
└── scene/                 (1个场景树)

### 查看方式
- [Spine Viewer](https://zh.esotericsoftware.com/spine-viewer) — 在线拖入查看
- Spine编辑器 — `File → Import Data` 选择`.atlas`文件

