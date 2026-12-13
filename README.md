# OM-1 Color Mod & Firmware Research Workspace

基于 **OM-1（同时支持 OM-1 II 移植版 `E146->E143` / `E14P` 血统与原厂 OM-1 v1.9 `E143` 血统）** 的 **CCWheel-5P**（5 套独立 12 色区色彩配置）、**CCWheel-B**（单档 12 色区色轮）纯 Python 固件注入工具及配套 `om-emu` 仿真环境。

> **⚠️ 版权与固件说明**  
> 本仓库 **不包含任何官方或修改后的相机固件二进制文件**（`.BIN` / `.bin` / NAND 解包镜像等已在 `.gitignore` 中排除）。  
> 请自行准备合规的基线固件镜像后再使用本仓库工具生成刷机包或运行仿真验证。

> **⚠️ 固件兼容性矩阵（自动识别血统 + 纯 Python 动态重定位）**  
> [patch_firmware.py](./patch_firmware.py) 与底层构建器内置双血统映射表及纯 Python ELF 重定位引擎，可自动识别并在同一入口处理以下 **4 类 OM-1 固件**：
> 1. **OM-1 II 移植版官方基线（`e14p`）**：`OM1-2-PORT-VERSION.BIN`（Block 0 主块 `33,554,368` 字节，SHA-256 前缀 `9c43cf0ff5ef7a97`，`END1=0x6030d000`）
> 2. **基于 `e14p` 移植版的兼容衍生改版固件**：任何在同一 `E146 -> E143` 移植版上继续修改、且未占用本套 Hook 点位的固件（如第三方 `E1439999.BIN`）
> 3. **原厂 OM-1 v1.9 官方基线（`e143`）**：`OLY_E_143_1900_0000_0000.BIN`（Block 0 主块 `33,554,368` 字节，SHA-256 前缀 `7f791611580925f3`，`END1=0x602f5000`、`END2=0x60715000`）
> 4. **基于原厂 `e143` v1.9 的兼容衍生改版固件**：任何在原厂 OM-1 v1.9 上继续修改（菜单/功能/文字等）、且未占用本套 Hook 点位的固件（如 `OLY_E_143_1900_0000_0000_EDIT.BIN`）
>
> - **自动处理机制**：自动检测血统（`e14p` / `e143`），在 Section 1/2 中搜索连续空闲 `0xFF` ROM 区域（避开衍生固件已占用的地址），结合 `prebuilt.json`（`e14p`）或 `prebuilt_e143.json`（`e143`）中的 ELF 重定位元数据**以纯 Python 动态重定位 `.text` 代码洞与 `DATA_CAVE`**，并自动扫描与同步衍生 `PM_PAGE` 描述符及 Section 边界字，完整保留衍生固件的既有修改（含 Block 0 之后的其他区块）。
> - **安全拦截**：原厂 OM-1 II（`E146`，头不是 `OE\x14\x30`）、非 v1.9 固件、已注入色轮补丁或存在 Hook 地址冲突的镜像仍会被严格拦截并报错中止。

> **💡 色轮 UI 原理说明（为何外观与 OM-3 不同）**  
> 本项目的色轮既非外挂图片、也不是从 OM-3（`E147`）移植的新界面（OM-3 的 `5440–5443` Color Profile 编辑器代码并未编译进 OM-1 / OM-1 II 固件），而是将**固件内部原有的两部分原生能力拼合**：
> 1. **交互外壳与贴图来自原厂 Color Creator（`CC1` 单色色轮）**：沿用 OM-1 原厂 Color Creator 页面外壳（`E14P` 控件 `5028` / `E143` 控件 `5027`），并将 12 色区色环底图、12 个顶点圆点与 12 个彩色光标点全部映射到原厂 `CC1` 图集（`slot2_id_tab`），因此色环与圆点视觉与原厂色彩创造一脉相承。
> 2. **12 边形矢量渲染来自被屏蔽的 PEN-F 血统 `CC2`（C3D 模式 9）OpenVG 引擎**：OM-1 / OM-1 II 的 C3D 矢量引擎中始终保留着早期 PEN-F 遗留的 12 色区多边形渲染代码（`VARIOUS_DRAW` api 5），但默认被开关屏蔽。补丁通过 `hookC3DAllow` 放行模式 `9`、将 `VARIOUS_DRAW` type `0` 重定向至 api `5`、补足 21 MB C3D 堆内存并回填空的 Slot 2 贴图指针，同时补上 1.5× 缩放、灰色描边（`hookStrokePaint`）与 `0.20f` 中心半透明填充。详见 [`CCWHEEL_5P_SUMMARY.md`](./docs/CCWHEEL_5P_SUMMARY.md) 与 [`CCWHEEL_B_SUMMARY.md`](./docs/CCWHEEL_B_SUMMARY.md)。

---

## 一、一键制作刷机固件（纯 Python，无需 WSL / 无需交叉编译器）

终端用户及自动化 Agent 只需 **Python 3.8+（仅标准库，Windows / macOS / Linux 原生直接运行，零第三方依赖、不需要 WSL、不需要安装交叉编译器）**。

仓库内已随附预编译的纯文本双血统 Hook 机器码清单（[`mods/ccwheel-5p/prebuilt.json`](./mods/ccwheel-5p/prebuilt.json)、[`mods/ccwheel-5p/prebuilt_e143.json`](./mods/ccwheel-5p/prebuilt_e143.json) 以及 [`mods/ccwheel-b/prebuilt.json`](./mods/ccwheel-b/prebuilt.json)、[`mods/ccwheel-b/prebuilt_e143.json`](./mods/ccwheel-b/prebuilt_e143.json)，仅含原创 Hook 字节码与重定位表，不含任何官方固件内容）。

### 1. 构建 CCWheel-5P（推荐：5 套独立 12 色区色彩配置）
```bash
# 支持任意 E14P / E143 官方基线或衍生改版 .BIN，程序会自动识别血统并注入
python patch_firmware.py <path/to/OM1-2-PORT-VERSION_or_E143_or_MOD.BIN>
```
可选参数：
- `--variant ccwheel-b`：改为构建单档原位版 **CCWheel-B**
- `--out-dir <dir>`：指定输出目录（默认写入 `./out-fs1`）
- `--extract-only`：仅解扰并校验 Block 0，导出 `<lineage>-base-main.bin`（供开发或 `om-emu` 使用）
- `--keep-base`：构建完成后在输出目录保留 `<lineage>-base-main.bin`

### 2. 输出文件与标准参考哈希
运行成功后将在 `<out-dir>`（默认 `out-fs1/`）生成完全确定性的刷机镜像（衍生改版固件同样会自动重定位并验证 Block 0 自洽性后直接打包）：

| 血统 | 变体 (`--variant`) | 输出刷机文件 / SD 卡目录文件 | 官方基线输出 SHA-256 |
| --- | --- | --- | --- |
| `e14p`（OM-1 II 移植版） | `ccwheel-5p`（默认） | `E1431900-fs1-ccwheel-5p.BIN`<br>`to-card-ccwheel-5p/DCOLYMP/E1439999.BIN` | `d6f1c33ca1c5c192553d42f0d89985389802c60cb01a7fde4628753e1a721e58` |
| `e14p`（OM-1 II 移植版） | `ccwheel-b` | `E1431900-fs1-ccwheel-b.BIN`<br>`to-card-ccwheel-b/DCOLYMP/E1439999.BIN` | `6204ef3070056bb42a521f78ccdd4d3f96a44eff7b4e907e1191f88a30267b12` |
| `e143`（原厂 OM-1 v1.9） | `ccwheel-5p`（默认） | `E1431900-e143-ccwheel-5p.BIN`<br>`to-card-ccwheel-5p/DCOLYMP/E1439999.BIN` | `4b5d1cf3cf1b1495880a6d0a935ae51beb45baf1e4d27b96d429710a44659139` |
| `e143`（原厂 OM-1 v1.9） | `ccwheel-b` | `E1431900-e143-ccwheel-b.BIN`<br>`to-card-ccwheel-b/DCOLYMP/E1439999.BIN` | `978c3c820f2fb5308384aee0b9d5ad9b4da1286be51f733372de0c029a27e4cc` |

将生成的 `DCOLYMP/` 文件夹复制到格式化后的 SD 卡根目录即可按常规方式刷机。

> **🛑 普通用户 & AI Agent 停止提示（必读）**  
> 运行完 `python patch_firmware.py <firmware.BIN>` 并看到 `[done] Build & static self-checks passed` **即已完成全部流程**，程序已自动校验过固件头、校验和、血统锚点、Hook 字节与洞界/重定位一致性。  
> **不需要、也禁止默认启动 `emulator/om-emu/` 或运行 `verify_ccwheel_*.py` 做二次“仿真验证”**（除非用户明确要求跑模拟器，或你手动改动了 `.s` / `.ld` 汇编源码），以免白白消耗大量时间与 Token。详见 [`AGENTS.md`](./AGENTS.md)。

---

## 二、开发者：修改汇编源码与 `om-emu` 仿真验证

只有在你需要修改 `.s` 汇编源码（`ccwheel_5p.s` / `ccwheel_b.s`）或使用模拟器调试时，才需要 MN10300 交叉工具链或 Node.js。

### 1. 工具链与环境准备
- **MN10300/AM33 交叉汇编器**（仅改 `.s` 时需要）：Linux / macOS / WSL / MSYS2 下载 GNU Binutils 2.43，使用 `--target=am33_2.0-linux-gnu` 编译 `gas`、`ld`、`binutils`：
  ```bash
  ./configure --target=am33_2.0-linux-gnu --disable-nls --disable-werror
  make -j"$(nproc)" all-gas all-ld all-binutils
  ```
  将编译器目录放到 `PATH`，或设置环境变量 `MN10300_BINUTILS=<binutils-build-dir>`。
- **解出基线主块 `out-fs1/e14p-base-main.bin`**：
  ```bash
  python patch_firmware.py <path/to/OM1-2-PORT-VERSION.BIN> --extract-only
  ```

### 2. 重新汇编、注入与封包（CCWheel-5P / 双目标 `e14p | e143 | all`）
```bash
# 1) 重新汇编 ccwheel_5p.s -> build/*.bin + symbols.txt，并自动同步 prebuilt.json 与 prebuilt_e143.json
bash mods/ccwheel-5p/asm_ccwheel_5p.sh all   # 也支持单独传入 e14p 或 e143

# 2) 构建主镜像（自动检测血统或通过 --target e14p|e143 指定）
python mods/ccwheel-5p/build_ccwheel_5p.py --target auto --base <base-main.bin> --out <patched-main.bin>

# 3) 打包刷机镜像与 SD 卡目录
python mods/ccwheel-5p/pack_ccwheel_5p.py --template <path/to/BASE.BIN> --main <patched-main.bin>
```
（构建 **CCWheel-B** 只需将上述路径中的 `ccwheel-5p` / `ccwheel_5p` 替换为 `ccwheel-b` / `ccwheel_b`；`asm_ccwheel_b.sh` 同样支持 `[e14p|e143|all]`。）

### 3. `om-emu` 自动化验证（仅限高阶玩家 / 开发者；Linux / WSL / macOS + Node.js 22+）
> ⚠️ **常规构建请勿自动执行本节**：此章节仅供修改了 `.s`/`.ld` 源码的高阶玩家或需要交互式真机仿真的开发者手工调用；AI Agent 不得为普通 `patch_firmware.py` 产物主动运行。（上游 `om-emu` 使用 POSIX URL 路径解析，Windows 下请在 WSL 中运行。）

仓库内置的 [`emulator/om-emu/`](./emulator/om-emu/) 已是完整可运行的 `88e6502` 源码且 **预先应用了 `om-emu-e14p-e147port.patch`**（`E143` 与 `E14P` 开箱即用，需 Node.js 22+ 并自备合规解包固件资源至 `OM_FW_DIR`）：
```bash
# 查看可用机型列表（应同时包含 E143 与 E14P）
node emulator/om-emu/emu/bin/play.mjs --model list

# 启动模拟器（E143 原厂请传 OM_EMU_MODEL=E143；E14P 移植版传 E14P）
OM_FW_DIR=<fw-dir> OM_EMU_MODEL=E143 node emulator/om-emu/emu/bin/play.mjs \
  --port 8923 --main <patched-main.bin> --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram <nvram.json> --sec-ready

# 运行两阶段自动化验证（verify_ccwheel_5p.py 会自动侦测 E14P / E143 与重定位偏移）：
python -u -I tests/verify_ccwheel_5p.py 8923 <token> --phase1
# 断电保存 NVRAM 并用同一 NVRAM 文件冷重启后：
python -u -I tests/verify_ccwheel_5p.py 8923 <token> --phase2
```
（Linux / WSL / macOS 也可直接用 [`tests/wsl_play_5p.sh`](./tests/wsl_play_5p.sh)，通过 `OM_EMU_MODEL=E143` 或 `E14P` 切换目标。）

---

## 目录结构

```text
om1-color-profiles/
├── patch_firmware.py              # 用户纯 Python 一键入口
├── README.md / AGENTS.md / CLAUDE.md / LICENSE / .gitignore
├── mods/                          # 核心固件补丁
│   ├── ccwheel-5p/                #   5 档独立 12 色区（.s / .ld / asm / build / pack / prebuilt*.json）
│   ├── ccwheel-b/                 #   单档 12 色区（.s / .ld / asm / build / pack / prebuilt*.json）
│   └── maps/                      #   e143_pmode_map.py、e146_pmode_map.py
├── tests/                         # 模拟器自动化验证（仅限高阶玩家 / 开发者）
│   ├── lib/                       #   om.py、omdbg.py、verify_a.py
│   ├── verify_ccwheel_5p.py
│   ├── verify_ccwheel_b.py
│   └── wsl_play_5p.sh
├── docs/                          # 技术原理解析（CCWHEEL_5P_SUMMARY.md、CCWHEEL_B_SUMMARY.md）
└── emulator/                      # 完整 om-emu 模拟器（88e6502 + E14P 补丁，不含官方固件）
    ├── om-emu/
    └── patches/
```

| 目录 | 说明 |
| --- | --- |
| `patch_firmware.py` | **纯 Python 一键入口**：解扰校验基线 `.BIN`、注入补丁并封包导出 `DCOLYMP/E1439999.BIN` |
| `AGENTS.md` / `CLAUDE.md` | Agent 执行守则（声明常规构建禁止擅自启动 `om-emu` 浪费 Token） |
| `mods/ccwheel-5p/` | **核心成果：CCWheel-5P**（5 套独立 12 色区色彩配置：`21`、`54..56`、`57`，含 `prebuilt*.json`、汇编/链接源码与构建打包脚本） |
| `mods/ccwheel-b/` | 单档原位增强版 **CCWheel-B**（含 `prebuilt*.json`、汇编/链接源码与构建打包脚本） |
| `mods/maps/` | 双血统 Picture Mode 参数表映射（`e143_pmode_map.py`、`e146_pmode_map.py`） |
| `tests/` | 模拟器自动化验证套件与辅助库（`verify_ccwheel_5p.py`、`verify_ccwheel_b.py`、`wsl_play_5p.sh`、`lib/`） |
| `docs/` | 技术原理总结：[`CCWHEEL_5P_SUMMARY.md`](./docs/CCWHEEL_5P_SUMMARY.md)、[`CCWHEEL_B_SUMMARY.md`](./docs/CCWHEEL_B_SUMMARY.md) |
| `emulator/om-emu/` | 上游 `flatpanda/om-emu` 完整可运行源码（commit `88e6502` + 已预打 `E14P` 支持补丁，不含官方固件目录） |
| `emulator/patches/` | `om-emu-e14p-e147port.patch`（针对 `88e6502` 生成的参考 diff，已在 `emulator/om-emu/` 预应用） |

---

## 致谢与上游参考

- 模拟器：[flatpanda/om-emu](https://github.com/flatpanda/om-emu)
- 相机固件研究参考：`caduceus-om3`、`caduceus-om5`、`om-firmware-atlas`
