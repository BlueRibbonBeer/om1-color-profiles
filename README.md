# OM-1 固件增强套件（`om1-color-profiles`）

面向 **OM-1 双血统（OM-1 II 移植版 `E14P` 与原厂 OM-1 v1.9 `E143`，含兼容衍生改版）** 的纯 Python 固件注入工具及配套 `om-emu` 仿真环境。默认一次构建同时集成三大模块：

- **CCWheel-5P**：5 套独立 12 色区色彩配置（`21`、`54..56`、`57`）
- **Crop Modes**：新增 `5:4`、`XPan (65:24)`、`21:9` 画幅、实时取景框线与 AF 联动
- **Half-Frame Diptych（`3:4×2`，A53 v5.8）**：两次快门自动合成 `5184×3456` Q94 双联画、双半屏取景预览、高清自动回看与触控对焦

> **⚠️ 版权与免责声明**  
> 本仓库 **不包含任何官方或修改后的相机固件二进制文件**（`.BIN` / `.bin` / NAND 解包镜像等已在 `.gitignore` 中排除）。请自行准备合规基线镜像，并自行评估刷机风险。

---

## 一、功能介绍与验证状态

### 1.1 CCWheel-5P（5 档独立 12 色区色轮）

提供 **5 套完全独立** 的 12 色区色彩配置档位（Picture Mode `21` Color Creator、`54..56` Color Profile 1..3、`57` Myset4），每档拥有独立的 12 色区饱和度、锐度（`7`）、对比度（`8`）、长按 OK 单档 12 色归零与断电 NVRAM 持久化能力。

由于 OM-1 / OM-1 II 未编入 OM-3（`E147`）的新版色轮编辑器，本模块拼合了两部分原生能力：外壳与贴图复用原厂单色 Color Creator（`CC1`），12 边形矢量色轮则唤醒被原厂屏蔽的 PEN-F 血统 `CC2`（C3D 模式 9）。完整槽位、15 个 Hook 与渲染细节见 [`docs/CCWHEEL_5P_SUMMARY.md`](./docs/CCWHEEL_5P_SUMMARY.md)。

### 1.2 Crop Modes（扩展裁切画幅与框线）

在原厂 Image Aspect（设定 `269`）中新增 **`5:4`、`XPan (65:24)`、`21:9`** 三种画幅（复用隐藏值 `5/6/7`，不新增设定编号），与原厂 `4:3 / 16:9 / 3:2 / 1:1 / 3:4` 并列：

- **实时取景框线与网格**：覆盖后背 LCD 与 EVF，三分法 / 6×4 / 黄金分割网格自动压缩至裁切条带内。
- **AF 目标选框联动**：后背屏与 EVF 均已打通，修复了此前 `XPan` / `21:9` 下后背屏摇杆死机问题。
- **全链路与保存保护**：联动放大对焦区域、实时直方图裁剪、回放边框/标签与尺寸记录；关机保存前通过 Save Guard 临时写回基础比例并记录恢复标记，确保 NVRAM 校验和有效且开机自动恢复。

真机崩溃排查、第三方钩子共存与避坑记录见 [`docs/CROP_MODES_PITFALLS.md`](./docs/CROP_MODES_PITFALLS.md)。

### 1.3 Half-Frame Diptych（`3:4×2` 半格拼图，A53 v5.8）

在 Image Aspect（设定 `269`）中新增 **`3:4×2`**（值 `8`，定制 `[ ] [ ]` 双框图标；原版菜单扩展为 6 项，叠加 Crop Modes 为 9 项）：

- **两次快门全尺寸合成**：A53 双核自动合成 **`5184×3456` Q94 JPEG**（96 px 纯白边框与中缝、智能横竖屏裁切/旋转、DCF 2.0 Exif + `160×120` 缩略图、PlayDB 增量注册直接进相册查看），原始两张照片完整保留。
- **双半屏定格预览与高清自动回看**：第 1 张左实时取景 / 右哑光灰面板；拍完第 1 张后左半 `448×600` 定格预览（4×4 盒式滤波）/ 右半实时取景；第 2 张合成完在 `IMG2` 叠加层展示 `768×512` 自动回看约 2.5 s（屏蔽单张原厂 RecView，按回放键可进相册看原图）。
- **预热进度条与完整 Touch-AF**：进入 `3:4×2` 自动触发 `WARM A53` 预热与非破坏性 `IMG2` 进度条，热机合成端到端约 `1.8 s`；已修复触控对焦、OK 进超级菜单、横条花屏及切换画幅时右侧 UI 残留。

> **部署提示**：启用拼图模块时，必须将 **`DCOLYMP/E1439999.BIN`** 与 **`DIPTYCH/DIPTA53.DAT`** 一并复制到 SD 卡根目录。双血统架构、12 个 Hook 与 `DIPTLOG.TXT` 解码见 [`docs/DIPTYCH_SUMMARY.md`](./docs/DIPTYCH_SUMMARY.md)。

### 1.4 验证状态总览

| 模块 | 真机已验证 | `om-emu` 模拟器已验证 | 待真机确认 |
| --- | --- | --- | --- |
| **CCWheel-5P** | `E14P`（合集构建中）启动、色轮交互与切换 | `E14P`、`E143` 及重定位衍生版全部通过 `--phase1` 与冷启动 `--phase2` | 原厂 `E143 v1.9` 真机长期实拍 |
| **Crop Modes** | `E14P` 启动、取景框线、后背屏摇杆 / AF 选框正常移动不死机 | `E14P` / `E143` 启动与 `--sec-ready`、字符串/图标、LCD & EVF 框线与网格、AF 选框、Save Guard 与冷启动恢复、Q-LUT 钩子链共存 | 拍照/实际取景裁切、直方图、回放、放大对焦及菜单细节；`E143 v1.9` 真机验证 |
| **Half-Frame Diptych** | `E14P` v5.7 核心引擎全通（双半屏预览、A53 合成、自动回看、Touch-AF、OK→SCP、切画幅即时退出、无横条花屏） | `E14P` / `E143` 原版单模块与 v5.8 三合一合版均通过 `--sec-ready` + OK→SCP、静态 `0/0` 栈帧审计与 20/20 CPU 单测 | 原厂 `E143 v1.9` 与 v5.8 三合一合版真机实刷验证 |

---

## 二、快速开始（构建与刷机）

仅需 **Python 3.8+**（标准库即可，Windows / macOS / Linux 原生运行，**无需 WSL / 交叉编译器 / Node.js**）。仓库已随附三套模块的双血统预编译清单（`mods/*/prebuilt*.json`）。

### 1. 一键构建

```bash
# 默认同时注入 CCWheel-5P + Crop Modes + Half-Frame Diptych（自动识别 E14P / E143 原版或衍生改版）
python patch_firmware.py <path/to/OM1-2-PORT-VERSION_or_E143_or_MOD.BIN>
```

| 参数 | 说明 |
| --- | --- |
| `--no-diptych` | 关闭半格拼图（仅注入 CCWheel-5P + Crop Modes，保持旧版输出名且不生成 `DIPTYCH/`） |
| `--no-crop` | 关闭 Crop Modes |
| `--no-ccwheel` | 关闭 CCWheel-5P |
| `--out-dir <dir>` | 指定输出目录（默认 `./out-fs1`） |
| `--extract-only` | 仅解扰并校验 Block 0，导出 `<lineage>-base-main.bin` |
| `--keep-base` | 构建后保留 `<lineage>-base-main.bin` |
| `--prebuilt` | 强制使用 `mods/ccwheel-5p/prebuilt*.json` 而非 `build/*.bin` |

### 2. 输出文件与刷机步骤

| 血统 | 默认写入 `out-fs1/` 的产物 |
| --- | --- |
| `e14p`（OM-1 II 移植版） | `E1431900-fs1-ccwheel-5p-crop-diptych.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DCOLYMP/E1439999.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DIPTYCH/DIPTA53.DAT` |
| `e143`（原厂 OM-1 v1.9） | `E1431900-e143-ccwheel-5p-crop-diptych.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DCOLYMP/E1439999.BIN`<br>`to-card-ccwheel-5p-crop-diptych/DIPTYCH/DIPTA53.DAT` |

1. 准备已格式化的 SD 卡（保留个人重要文件前请先备份）。
2. 将 `out-fs1/to-card-<variant>/` 下的 `DCOLYMP/` **和 `DIPTYCH/`**（若使用 `--no-diptych` 则仅需 `DCOLYMP/`）一并复制到 SD 卡根目录。
3. 按常规机身升级方式执行刷机。  
   > **提示**：两个血统共用同一卡路径 `DCOLYMP/E1439999.BIN`，连续构建不同基线时后者会覆盖前者，请最后构建要刷入的基线。

> **🛑 普通用户 & AI Agent 停止提示**  
> 看到 `[done] Build & static self-checks passed` 即已完成构建与全部静态自检（容器头、校验和、血统锚点、Hook 字节、洞区边界/重定位及 `DIPTA53.DAT` SHA-256 校验）。  
> **除非用户明确要求跑模拟器或修改了 `.s` / `.inc` / `.ld` 源码，否则不需要也不应启动 `emulator/om-emu/` 或运行 `tests/verify_*.py`。** 详见 [`AGENTS.md`](./AGENTS.md)。

---

## 三、固件兼容性与安全拦截

[`patch_firmware.py`](./patch_firmware.py) 会自动识别血统、在空闲 `0xFF` ROM 区域动态分配并重定位代码/数据洞（Section 1 / 2 / 6），同时同步 `PM_PAGE` 描述符与边界字：

| 类型 | 说明 | 识别特征 |
| --- | --- | --- |
| `e14p` 原版基线 | OM-1 II 移植版 `OM1-2-PORT-VERSION.BIN` | Block 0 `33,554,368 B`，SHA-256 前缀 `9c43cf0ff5ef7a97`，`END1=0x6030d000` |
| `e14p` 衍生改版 | 基于上述移植版继续修改且未冲突的固件（如 `E1439999.BIN`） | 自动避开已占用区域并链式衔接既有钩子 |
| `e143` 原版基线 | 原厂 OM-1 v1.9 `OLY_E_143_1900_0000_0000.BIN` | Block 0 `33,554,368 B`，SHA-256 前缀 `7f791611580925f3`，`END1=0x602f5000` |
| `e143` 衍生改版 | 基于原厂 OM-1 v1.9 继续修改且未冲突的固件 | 完整保留既有修改与后续区块 |

**安全拦截**：原厂 OM-1 II（`E146`，头非 `OE\x14\x30`）、非 v1.9 固件、已注入相同补丁或存在 Hook 字节冲突的镜像会直接报错中止。

---

## 四、文档导航

| 文档 | 内容 |
| --- | --- |
| [`docs/CCWHEEL_5P_SUMMARY.md`](./docs/CCWHEEL_5P_SUMMARY.md) | CCWheel-5P 5 档槽位表、15 个 Hook 地址、C3D/CC2 渲染原理 |
| [`docs/CROP_MODES_PITFALLS.md`](./docs/CROP_MODES_PITFALLS.md) | Crop Modes 真机崩溃排查、第三方钩子共存（Q-LUT）、自定义 ID 段与工具链备忘 |
| [`docs/DIPTYCH_SUMMARY.md`](./docs/DIPTYCH_SUMMARY.md) | Half-Frame Diptych 双血统 ABI 差异、12 个 Hook、栈帧审计规范与 `DIPTLOG.TXT` 解码 |
| [`AGENTS.md`](./AGENTS.md) | 编码 Agent 操作守则（常规构建禁启模拟器、报告规范） |
| [`emulator/patches/README.md`](./emulator/patches/README.md) | 内置 `om-emu` 版本与 `E14P` 补丁说明 |

---

## 五、开发者指南（修改汇编源码与 `om-emu` 验证）

仅在修改 `.s` / `.inc` / `.ld` 源码或使用模拟器调试时需要。

### 1. 工具链与解包

准备 MN10300/AM33 交叉汇编器（GNU Binutils 2.43，`--target=am33_2.0-linux-gnu`）：

```bash
./configure --target=am33_2.0-linux-gnu --disable-nls --disable-werror
make -j"$(nproc)" all-gas all-ld all-binutils
```

加入 `PATH` 或设置 `MN10300_BINUTILS=<binutils-build-dir>`。提取基线主块：

```bash
python patch_firmware.py <path/to/BASE.BIN> --extract-only
```

### 2. 重新汇编与构建

```bash
# 重新汇编并同步 prebuilt.json / prebuilt_e143.json（支持 e14p | e143 | all）
bash mods/ccwheel-5p/asm_ccwheel_5p.sh all
bash mods/crop-modes/asm_crop_modes.sh all   # Windows 下建议在 WSL 中运行
bash mods/diptych/asm_diptych.sh all         # 内置 exreg1 检查与 MN10300 栈帧 0/0 审计

# 统一构建与封包（执行顺序：CCWheel-5P -> Crop Modes -> Half-Frame Diptych）
python patch_firmware.py <path/to/BASE.BIN>
```

### 3. `om-emu` 自动化验证（Node.js 22+）

内置 [`emulator/om-emu/`](./emulator/om-emu/)（上游 `88e6502` + 已预应用 `om-emu-e14p-e147port.patch`，需自备固件资源至 `OM_FW_DIR`）：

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

Linux / WSL / macOS 也可使用 [`tests/wsl_play_5p.sh`](./tests/wsl_play_5p.sh)（通过 `OM_EMU_MODEL=E143|E14P` 切换）。

---

## 六、目录结构与致谢

```text
om1-color-profiles/
├── patch_firmware.py              # 纯 Python 一键入口（解扰 / 注入 / 封包 / 自检）
├── README.md / AGENTS.md / CLAUDE.md / LICENSE / .gitignore
├── mods/
│   ├── ccwheel-5p/                # 5 档独立 12 色区（.s / .ld / asm / build / pack / prebuilt*.json）
│   ├── crop-modes/                # 5:4 / XPan / 21:9 + 框线 + AF 修复（.s / .ld / asm / build / icons / prebuilt*.json）
│   ├── diptych/                   # 3:4×2 半格拼图 A53 v5.8（.s / .inc / .ld / asm / DIPTA53.DAT / icons / prebuilt*.json）
│   └── maps/                      # 双血统 Picture Mode 映射（e143 / e146）
├── tests/                         # om-emu 自动化验证套件（verify_ccwheel_5p / verify_crop_modes / wsl_play_5p.sh）
├── docs/                          # CCWHEEL_5P_SUMMARY / CROP_MODES_PITFALLS / DIPTYCH_SUMMARY
└── emulator/                      # om-emu（88e6502 + E14P 补丁，不含官方固件）
```

- 模拟器：[flatpanda/om-emu](https://github.com/flatpanda/om-emu)
- 固件研究参考：[androidfanman/caduceus-om3](https://github.com/androidfanman/caduceus-om3)、[xulfr/caduceus-om5](https://github.com/xulfr/caduceus-om5)、[xulfr/om-firmware-atlas](https://github.com/xulfr/om-firmware-atlas)、[SengokuCola/Nostalgia-OM](https://github.com/SengokuCola/Nostalgia-OM)
