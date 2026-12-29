# OM-1 Color Mod & Firmware Research Workspace

基于 **OM-1（同时支持 OM-1 II 移植版 `E14P` 与原厂 OM-1 v1.9 `E143` 双血统）** 的纯 Python 固件注入工具及配套 `om-emu` 仿真环境，默认同时集成三大功能：

- **CCWheel-5P**：5 套独立 12 色区色彩配置（`21`、`54..56`、`57`）
- **Crop Modes**：新增 `5:4` / `XPan (65:24)` / `21:9` 画幅、实时取景框线与全链路联动（后背屏与 EVF 均支持摇杆/对焦框）
- **Half-Frame Diptych（`3:4×2`）**：两次快门 A53 自动合成 `5184×3456` Q94 双联画、双半屏定格预览、高清自动回看、`WARM A53` 预热进度条与完整 Touch-AF（v5.8 双血统纯 Python 版）

> **⚠️ 版权与免责声明**  
> 本仓库 **不包含任何官方或修改后的相机固件二进制文件**（`.BIN` / `.bin` / NAND 解包镜像等已在 `.gitignore` 中排除）。请自行准备合规基线镜像，并自行评估刷机风险。

---

## 一、快速开始（纯 Python，无需 WSL / 交叉编译器）

只需 **Python 3.8+**（仅标准库，Windows / macOS / Linux 原生运行，零第三方依赖）。仓库已随附双血统预编译清单（[`mods/ccwheel-5p/prebuilt*.json`](./mods/ccwheel-5p/)、[`mods/crop-modes/prebuilt*.json`](./mods/crop-modes/)、[`mods/diptych/prebuilt*.json`](./mods/diptych/)），仅含原创 Hook 字节码、图标与重定位表。

### 1. 一键构建

```bash
# 默认同时注入 CCWheel-5P + Crop Modes + Diptych（自动识别 E14P / E143 基线或衍生改版）
python patch_firmware.py <path/to/OM1-2-PORT-VERSION_or_E143_or_MOD.BIN>
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--no-diptych` | 关闭半格拼图（仅注入 CCWheel-5P + Crop Modes，保持旧版输出名） |
| `--no-crop` | 关闭 Crop Modes |
| `--no-ccwheel` | 关闭 CCWheel-5P |
| `--out-dir <dir>` | 指定输出目录（默认 `./out-fs1`） |
| `--extract-only` | 仅解扰并校验 Block 0，导出 `<lineage>-base-main.bin` |
| `--keep-base` | 构建后保留 `<lineage>-base-main.bin` |

### 2. 输出文件与刷机

| 血统 | 完整容器 / SD 卡刷机文件（默认写入 `out-fs1/`） |
| --- | --- |
| `e14p`（OM-1 II 移植版） | `E1431900-fs1-ccwheel-5p-crop-diptych.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DCOLYMP/E1439999.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DIPTYCH/DIPTA53.DAT` |
| `e143`（原厂 OM-1 v1.9） | `E1431900-e143-ccwheel-5p-crop-diptych.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DCOLYMP/E1439999.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DIPTYCH/DIPTA53.DAT` |

将对应目录中的 `DCOLYMP/` **和 `DIPTYCH/`** 一并复制到格式化后的 SD 卡根目录按常规方式刷机（若使用 `--no-diptych` 则无需 `DIPTYCH/`）。  
> **提示**：两个血统共用同一 SD 卡文件名 `DCOLYMP/E1439999.BIN`，连续构建不同基线时后者会覆盖前者；请最后构建要刷入的基线。

> **🛑 普通用户 & AI Agent 停止提示**  
> 看到 `[done] Build & static self-checks passed` 即已完成全部构建与静态自检（固件头、校验和、血统锚点、Hook 字节与洞界/重定位一致性）。  
> **除非用户明确要求跑模拟器或修改了 `.s` / `.ld` 源码，否则不需要也不应启动 `emulator/om-emu/` 或运行 `tests/verify_*.py`。** 详见 [`AGENTS.md`](./AGENTS.md)。

---

## 二、功能说明与验证状态

### 1. Crop Modes（新增画幅模式，思路移植自 `caduceus-om3`）

在原厂 Image Aspect（设定 269）菜单中新增 **`5:4`、`XPan (65:24)`、`21:9`** 三种画幅，与原厂 `4:3 / 16:9 / 3:2 / 1:1 / 3:4` 并列（菜单、SCP 条带/单元图标与顶栏图标扩展为 8 项，复用原厂隐藏值 `5/6/7`，不新增设定编号）：

- **实时取景框线**：支持后背 LCD（样式 `29 / 26 / 27`）、EVF Style 3（`22 / 30 / 31`）与 EVF Style 1/2（新增 `33 / 34 / 35`）；三分法 / 6×4 / 黄金分割网格自动压缩至裁切条带内。
- **AF 目标选框（后背屏与 EVF 均已打通）**：`cr_spec` 将 AF 规格映射为基础画幅（`5:4→4:3`、`XPan/21:9→16:9`），同时新增 `cr_gc269` 包装 7 处未走 `cr_gv0` 的 `get_client(269)` 调用点（含 `AF_Target_Actuator::set_cursor_enable_base_3`），修复了此前 XPan/21:9 下 `+60` 光标使能表指针为 NULL 导致真机后背屏摇杆死机的问题，已移除旧版 `CR_EYE == 2` 门控。排查与修复全过程见 [`docs/CROP_MODES_PITFALLS.md`](./docs/CROP_MODES_PITFALLS.md)。
- **全链路联动**：放大对焦区域、实时直方图裁剪、回放边框与标签、Image Aspect 尺寸记录随画幅切换。
- **保存保护与开机恢复（Save Guard）**：关机保存（Store M）前临时写回基础比例并记录 `'CR\0<id>'` 标记，下次开机自动恢复所选画幅，保持 NVRAM 校验和有效。

**当前验证状态**：
- **已在真机验证**：`E1439999.BIN`（双功能合集）启动、取景框线、以及新增画幅下后背屏 Live View 摇杆/对焦框正常移动不死机。
- **已在 `om-emu` 验证（E14P / E143）**：启动与 `--sec-ready` 审计、字符串/图标、LCD 与 EVF 框线、条带内网格、后背屏与 EVF AF 选框渲染/移动、保存保护与冷启动恢复、与第三方补丁（如 Q-LUT）钩子链共存。
- **仍待真机逐项确认**：拍照/实际取景裁切、直方图、回放、放大对焦以及 Image Aspect 菜单内各项细节。

### 2. CCWheel-5P（为何色轮外观与 OM-3 不同）

OM-1 / OM-1 II 固件未编译进 OM-3（`E147`）的 `5440–5443` 编辑器，本项目拼合了两部分**原生能力**：

1. **交互外壳与贴图来自原厂 Color Creator（`CC1`）**：沿用原厂页面外壳（`E14P` 控件 `5028` / `E143` 控件 `5027`），色环底图与圆点映射到原厂 `CC1` 图集（`slot2_id_tab`）。
2. **12 边形矢量渲染来自被屏蔽的 PEN-F 血统 `CC2`（C3D 模式 9）**：通过 `hookC3DAllow` 放行模式 `9`、将 `VARIOUS_DRAW` type `0` 重定向至 api `5`、补足 21 MB C3D 堆并回填 Slot 2 贴图指针，同时补上 1.5× 缩放、灰色描边（`hookStrokePaint`）与 `0.20f` 半透明填充。详见 [`docs/CCWHEEL_5P_SUMMARY.md`](./docs/CCWHEEL_5P_SUMMARY.md)。

---

## 三、固件兼容性矩阵

[`patch_firmware.py`](./patch_firmware.py) 自动识别血统、在 Section 1/2 空闲 `0xFF` 区域动态重定位 `.text` 代码洞与 `DATA_CAVE`，并同步衍生 `PM_PAGE` 描述符与 Section 边界字：

| 类型 | 说明 | 特征 |
| --- | --- | --- |
| `e14p` 官方基线 | OM-1 II 移植版 `OM1-2-PORT-VERSION.BIN` | Block 0 `33,554,368 B`，SHA-256 前缀 `9c43cf0ff5ef7a97`，`END1=0x6030d000` |
| `e14p` 衍生改版 | 基于上述移植版继续修改且未冲突的固件（如 `E1439999.BIN`） | 自动避开已占用区域并链式衔接既有钩子 |
| `e143` 官方基线 | 原厂 OM-1 v1.9 `OLY_E_143_1900_0000_0000.BIN` | Block 0 `33,554,368 B`，SHA-256 前缀 `7f791611580925f3`，`END1=0x602f5000` |
| `e143` 衍生改版 | 基于原厂 OM-1 v1.9 继续修改且未冲突的固件 | 完整保留既有修改与后续区块 |

**安全拦截**：原厂 OM-1 II（`E146`，头非 `OE\x14\x30`）、非 v1.9 固件、已注入色轮补丁或存在 Hook 冲突的镜像会直接报错中止。

---

## 四、开发者：修改汇编源码与 `om-emu` 验证

仅在修改 `.s` / `.ld` 源码或使用模拟器调试时需要。

### 1. 工具链与解包
- **MN10300/AM33 交叉汇编器**（GNU Binutils 2.43，`--target=am33_2.0-linux-gnu`）：
  ```bash
  ./configure --target=am33_2.0-linux-gnu --disable-nls --disable-werror
  make -j"$(nproc)" all-gas all-ld all-binutils
  ```
  加入 `PATH` 或设置 `MN10300_BINUTILS=<binutils-build-dir>`。
- **提取基线主块**：
  ```bash
  python patch_firmware.py <path/to/BASE.BIN> --extract-only
  ```

### 2. 重新汇编与构建

```bash
# 重新汇编并同步 prebuilt.json / prebuilt_e143.json（支持 e14p | e143 | all）
bash mods/ccwheel-5p/asm_ccwheel_5p.sh all
bash mods/crop-modes/asm_crop_modes.sh all   # Windows 下建议在 WSL 中运行
bash mods/diptych/asm_diptych.sh all         # 含 exreg1 与 MN10300 栈帧 0/0 审计

# 统一构建与封包（顺序：CCWheel-5P -> Crop Modes -> Half-Frame Diptych）
python patch_firmware.py <path/to/BASE.BIN>
```

### 3. `om-emu` 自动化验证（Node.js 22+）

内置 [`emulator/om-emu/`](./emulator/om-emu/)（`88e6502` + 已预应用 `om-emu-e14p-e147port.patch`，自备固件资源至 `OM_FW_DIR`）：

```bash
# 启动模拟器（OM_EMU_MODEL 可选 E143 / E14P）
OM_FW_DIR=<fw-dir> OM_EMU_MODEL=E143 node emulator/om-emu/emu/bin/play.mjs \
  --port 8923 --main <patched-main.bin> --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram <nvram.json> --sec-ready

# CCWheel-5P 验证（冷重启前后两阶段）
python -u -I tests/verify_ccwheel_5p.py 8923 <token> --phase1
python -u -I tests/verify_ccwheel_5p.py 8923 <token> --phase2

# Crop Modes 验证（需 Pillow 与 numpy）
python -u -I tests/verify_crop_modes.py 8923 <token> --phase1 --shots-dir shots
python -u -I tests/verify_crop_modes.py --check-nvram <nvram.json>
python -u -I tests/verify_crop_modes.py 8923 <token> --phase2
python -u -I tests/verify_crop_modes.py 8923 <token> --evf          # 需以 --device evf 启动
python -u -I tests/verify_crop_modes.py 8923 <token> --live-switch  # 后背屏开机 -> XPan -> 切 EVF -> 摇杆
```

Linux / WSL / macOS 也可直接用 [`tests/wsl_play_5p.sh`](./tests/wsl_play_5p.sh)（通过 `OM_EMU_MODEL=E143|E14P` 切换）。

---

## 五、目录结构

```text
om1-color-profiles/
├── patch_firmware.py              # 纯 Python 一键入口（解扰 / 注入 / 封包 / 自检）
├── README.md / AGENTS.md / CLAUDE.md / LICENSE / .gitignore
├── mods/
│   ├── ccwheel-5p/                # 5 档独立 12 色区（.s / .ld / asm / build / pack / prebuilt*.json）
│   ├── crop-modes/                # 5:4 / XPan / 21:9 + 框线 + AF 修复（.s / .ld / asm / build / icons / prebuilt*.json）
│   ├── diptych/                   # 3:4×2 半格拼图 A53 v5.8（.s / .inc / .ld / asm / DIPTA53.DAT / prebuilt*.json）
│   └── maps/                      # 双血统 Picture Mode 映射（e143 / e146）
├── tests/                         # om-emu 自动化验证套件（verify_ccwheel_5p / verify_crop_modes / wsl_play_5p.sh）
├── docs/                          # CCWHEEL_5P_SUMMARY.md、CROP_MODES_PITFALLS.md
└── emulator/                      # om-emu（88e6502 + E14P 补丁，不含官方固件）
```

## 致谢与上游参考

- 模拟器：[flatpanda/om-emu](https://github.com/flatpanda/om-emu)
- 相机固件研究参考：`caduceus-om3`、`caduceus-om5`、`om-firmware-atlas`
