# OM-1 Color Mod & Firmware Research Workspace

基于 **OM-1（移植版 OM-1 II `E146->E143` / `E14P` 基线）** 的固件逆向分析、**CCWheel-5P**（5 套独立 12 色区色彩配置）、**CCWheel-B**（单档 12 色区色轮）、色彩预设、对焦包围移植工具及 `om-emu` 模拟器工程集合。

> **⚠️ 版权与固件说明**  
> 本仓库 **不包含任何官方或修改后的相机固件二进制文件**（`.BIN` / `.bin` / NAND 解包镜像等已在 `.gitignore` 中排除）。  
> 请自行准备合规的基线固件镜像后再使用本仓库工具生成刷机包或运行仿真验证。

> **⚠️ 基线固件兼容性说明（必读）**  
> 本套补丁中的所有 **Hook 地址、Picture Mode 扩展表与 C3D/UI 偏移** 均绑定在 **OM-1 II 移植版（`E146 -> E143` / `E14P`）血统** 上：
> - **官方移植基线**：`OM1-2-PORT-VERSION.BIN`（Block 0 主块 `33,554,368` 字节，SHA-256 前缀 `9c43cf0ff5ef7a97`）
> - **同源衍生改版固件**：任何**基于同一 `E146 -> E143` 移植版继续修改**、且未占用相同 Hook 点位的 OM-1 固件（例如第三方已经改过菜单/功能的 `E1439999.BIN`）均可直接传入处理！
>   - 构建器会自动搜索 Section 1/2 中空闲的 `0xFF` ROM 区域，结合 [`prebuilt.json`](./stage3-tools/ccwheel-5p/prebuilt.json) 内的 ELF 重定位表**用纯 Python 动态重定位 `.text` 代码洞与 `DATA_CAVE`**（无需安装交叉编译器），并自动同步已重定位的 `PM_PAGE` 描述符与 Section 边界字，完整保留原衍生固件的其他全部修改（含 Block 0 之后的区块）。
>
> **原厂 OM-1 (`E143`)、原厂 OM-1 II (`E146`) 及存在 Hook 冲突的固件仍将被严格拦截！**  
> [patch_firmware.py](./patch_firmware.py) 会自动校验 `OE\x14\x30` 机型头、Block 0 校验和、Section 边界及 `E14P` 核心代码锚点，不匹配将立即中止以防止错刷变砖。

---

## 一、一键制作刷机固件（纯 Python，无需 WSL / 无需交叉编译器）

终端用户及自动化 Agent 只需 **Python 3.8+（仅标准库，Windows / macOS / Linux 原生直接运行，零第三方依赖、不需要 WSL、不需要安装交叉编译器）**。

仓库内已随附预编译的纯文本 Hook 机器码清单（[`stage3-tools/ccwheel-5p/prebuilt.json`](./stage3-tools/ccwheel-5p/prebuilt.json) 与 [`stage3-tools/ccwheel-b/prebuilt.json`](./stage3-tools/ccwheel-b/prebuilt.json)，仅含原创 Hook 字节码，不含任何官方固件内容）。

### 1. 构建 CCWheel-5P（推荐：5 套独立 12 色区色彩配置）
```bash
python patch_firmware.py <path/to/OM1-2-PORT-VERSION.BIN>
```
可选参数：
- `--variant ccwheel-b`：改为构建单档原位版 **CCWheel-B**
- `--out-dir <dir>`：指定输出目录（默认写入 `./out-fs1`）
- `--extract-only`：仅解扰并校验 Block 0，导出 `e14p-base-main.bin`（供开发或 `om-emu` 使用）
- `--keep-base`：构建完成后在输出目录保留 `e14p-base-main.bin`

### 2. 输出文件与标准参考哈希
运行成功后将在 `<out-dir>`（默认 `out-fs1/`）生成完全确定性的刷机镜像：

| 变体 (`--variant`) | 输出刷机文件 / SD 卡目录文件 | 标准 SHA-256 |
| --- | --- | --- |
| `ccwheel-5p`（默认） | `E1431900-fs1-ccwheel-5p.BIN`<br>`to-card-ccwheel-5p/DCOLYMP/E1439999.BIN` | `d6f1c33ca1c5c192553d42f0d89985389802c60cb01a7fde4628753e1a721e58` |
| `ccwheel-b` | `E1431900-fs1-ccwheel-b.BIN`<br>`to-card-ccwheel-b/DCOLYMP/E1439999.BIN` | `6204ef3070056bb42a521f78ccdd4d3f96a44eff7b4e907e1191f88a30267b12` |

将生成的 `DCOLYMP/` 文件夹复制到格式化后的 SD 卡根目录即可按常规方式刷机。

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

### 2. 重新汇编、注入与封包（CCWheel-5P）
```bash
# 1) 重新汇编 ccwheel_5p.s -> build/*.bin + symbols.txt，并自动同步 prebuilt.json
bash stage3-tools/ccwheel-5p/asm_ccwheel_5p.sh

# 2) 构建主镜像 out-fs1/e14p-ccwheel-5p-main.bin（也可单独用 build_ccwheel_5p.py）
python stage3-tools/ccwheel-5p/build_ccwheel_5p.py

# 3) 打包刷机镜像与 SD 卡目录
python stage3-tools/ccwheel-5p/pack_ccwheel_5p.py --template <path/to/OM1-2-PORT-VERSION.BIN>
```
（构建 **CCWheel-B** 只需将上述路径中的 `ccwheel-5p` / `ccwheel_5p` 替换为 `ccwheel-b` / `ccwheel_b`。）

### 3. `om-emu` 自动化验证（Node.js 原生即可，无需 WSL）
在 `emulator/om-emu/` 启动 `E14P` 模拟器加载 `out-fs1/e14p-ccwheel-5p-main.bin`（或参考 [`stage3-tools/ccwheel-5p/wsl_play_5p.sh`](./stage3-tools/ccwheel-5p/wsl_play_5p.sh)），运行两阶段自动化验证：
```bash
python -u -I stage3-tools/ccwheel-5p/verify_ccwheel_5p.py <port> <token> --phase1
# 断电保存 NVRAM 并用同一 NVRAM 文件冷重启后：
python -u -I stage3-tools/ccwheel-5p/verify_ccwheel_5p.py <port> <token> --phase2
```

---

## 目录结构

| 目录 | 说明 |
| --- | --- |
| `patch_firmware.py` | **纯 Python 一键入口**：解扰校验基线 `.BIN`、注入补丁并封包导出 `DCOLYMP/E1439999.BIN` |
| `stage3-tools/ccwheel-5p/` | **核心成果：CCWheel-5P**（5 个独立 12 色区色彩配置模式：`21`、`54..56`、`57`，含 `prebuilt.json`、汇编源码与两阶段验证脚本） |
| `stage3-tools/ccwheel-b/` | 单档原位增强版 **CCWheel-B**（含 `prebuilt.json`、汇编源码、构建与验证脚本） |
| `docs/` | 设计规划、踩坑指南（`PITFALLS.md`）、[`CCWHEEL_5P_SUMMARY.md`](./docs/CCWHEEL_5P_SUMMARY.md)、[`CCWHEEL_B_SUMMARY.md`](./docs/CCWHEEL_B_SUMMARY.md) 及移植报告 |
| `stage0-tools/` | 阶段 0：函数扫描、交叉引用、`names-e146.tsv`、调试客户端 `omdbg.py`、工具链冒烟测试 |
| `stage1-tools/` | 阶段 1：Hook 注入框架、通用校验脚本 `verify_a.py` 与构建基础 `build.py` |
| `stage2-tools/` | 阶段 2：12 色区参数表 / 打包器 / Live View node 11 早期实验脚本 |
| `stage3-tools/` | 阶段 3：CC2 原型（`cc2/`）、色轮诊断脚本、`ccwheel-b/` 及多配置版 `ccwheel-5p/` |
| `cp2-tools/` | 通用 HTTP 调试客户端 `om.py`、按键/菜单驱动与仿真辅助脚本 |
| `tools/` | 通用工具：`disasm/`（反汇编与表查找）、`color-profile/`（`e146_pmode_map.py` 等）、`focus-stacking/`、`e147-port/` |
| `emulator/om-emu/` | 上游 `flatpanda/om-emu`（commit `88e6502`，已移除 `fw/`、`unpacked/` 等固件目录） |
| `emulator/patches/` | 本地模拟器扩展补丁（`om-emu-e14p-e147port.patch`，用于 `E14P` 与 `E147` 移植模型仿真） |

> 注：`cp2-tools/` 与 `stage0-tools/` ~ `stage3-tools/` 保持与原工作区一致的一级目录命名，确保脚本内部相对导入（`../stage0-tools`、`../stage1-tools`、`../cp2-tools`、`tools/color-profile`）可直接生效。

---

## 致谢与上游参考

- 模拟器：[flatpanda/om-emu](https://github.com/flatpanda/om-emu)
- 相机固件研究参考：`caduceus-om3`、`caduceus-om5`、`om-firmware-atlas`
