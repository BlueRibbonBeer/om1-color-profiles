# CCWheel-B 技术总结

**CCWheel-B** 在 OM-1（同时支持 OM-1 II 移植版 `E146->E143` / `E14P` 血统与原厂 OM-1 v1.9 `E143` 血统，均包含同源衍生改版自动重定位）原厂 **Color Creator（`111 = 21`）** 页面上实现 **12 色区独立饱和度编辑** 与 **原生 C3D 12 色区 OpenVG 多边形色轮**，同时向 Live View / 静态成片输出真实的多色区 `node 11` 参数。

核心源码位于 [`stage3-tools/ccwheel-b/`](../stage3-tools/ccwheel-b/)：
- [`ccwheel_b.s`](../stage3-tools/ccwheel-b/ccwheel_b.s) — MN10300 汇编 Hook 与代码洞（支持 `.ifdef TARGET_E143` 双目标；`E14P` 默认 `0x6030f05b`、`E143` 默认 `0x602f505b`）
- [`ccwheel_b.ld`](../stage3-tools/ccwheel-b/ccwheel_b.ld) / [`ccwheel_b_e143.ld`](../stage3-tools/ccwheel-b/ccwheel_b_e143.ld) — 双目标链接脚本（11 个 Hook 段 + `.text`）
- [`asm_ccwheel_b.sh`](../stage3-tools/ccwheel-b/asm_ccwheel_b.sh) — 使用 binutils 2.43 支持 `[e14p|e143|all]` 汇编并输出 `prebuilt.json` / `prebuilt_e143.json`
- [`build_ccwheel_b.py`](../stage3-tools/ccwheel-b/build_ccwheel_b.py) — 自动检测血统并在空闲洞中动态重定位注入
- [`pack_ccwheel_b.py`](../stage3-tools/ccwheel-b/pack_ccwheel_b.py) — 按 `OE` 加扰并计算 checksum，输出可刷机 `.BIN` 与 `to-card-ccwheel-b/DCOLYMP/E1439999.BIN`
- [`verify_ccwheel_b.py`](../stage3-tools/ccwheel-b/verify_ccwheel_b.py) — `om-emu` 自动化验证套件

---

## 12 个 Hook 点与代码洞

| Hook 符号 | 原固件地址 | 作用 |
| --- | --- | --- |
| `hookC3DAllow` | `0x61048dc5` | 放行 `cc2`（C3D 模式 9）加载色轮实例 |
| `hookVDPack` | `0x60b129df` | C3D `VARIOUS_DRAW` 打包分支 1：填充 13 个色区顶点状态并记录 `cm_node11` |
| `hookVDPack2` | `0x60cc23fe` | C3D `VARIOUS_DRAW` 打包分支 2：与 `cave_vdpack` 共享 `vd_fill_13`，消除拍完照后的色轮彩块闪烁 |
| `hookStrokePaint` | `0x61046648` | 将当前色轮激活描边色覆盖为灰色 `(0.60f, 0.60f, 0.60f, 0.85f)` |
| `hookP` | `0x60540c39` | `node 11` 打包入口（`cave_pack` -> `cc2_fill`），写入 12 色区饱和度并同步色轮显示状态 |
| `hookM` | `0x60ba9c4f` | `node 11` 实时预览入口（`cave_mod` -> `cc2_fill`） |
| `hookS` | `0x6006356f` | `PSET` 写入保护（`cave_set`）：将外部/开机残留写入的 `node 9` 自动提升为 `node 11` 并做范围钳位 |
| `hookG` | `0x60063401` | `PGET` 读取映射（`cave_get` / `cave_get_spoof`）：对 Color Creator 界面层返回兼容 30 格色相，对其他读取方返回真实 `node 11`（含冷启动水合 `hydrate_from_63210`） |
| `hookWDec` | `0x611a4a6f` | 色相拨轮逆时针步进 1 个色区（12 色区每次一格，而非原厂 30 格导致连拨卡顿） |
| `hookWInc` | `0x611a4ae6` | 色相拨轮顺时针步进 1 个色区 |
| `hookLVZones` | `0x6045f8ab` | Live View 色区更新同步至 `cc2_fill` |
| `hookReset` | `0x611a91b2` | Color Creator 长按 OK 重置（`cave_reset`）：将 `909..920`、`63210[0..11]` 与 `cm_zones[0..11]` 全部 12 色区归零 |

> `0x60463765`（LV ISP 节点句柄读取函数）有意保留原厂实现，确保 Live View 接收到真实的 `node 11`。

---

## 关键数据补丁（`build_ccwheel_b.py`）

1. **C3D Slot 2 图集与中心对齐偏移**：
   - `0x612cb204` (`slot2_atlas_ptr`)、`0x612cb0fc` (`slot2_id_ptr` -> `slot2_id_tab`)
   - `wheel_x/y` (`12.0f, 12.0f`)、`tick_x/y` (`-8.0f, -8.0f`)、`dot_x/y` (`-16.0f, -16.0f`)
   - `0x60e65578`：`VARIOUS_DRAW` type 0 -> api 5 (`0x60bb9623 -> 0x60bb962b`)
   - `0x612ca1d8`：为 CC2 C3D 堆分配 21MB (`0x61045a3d -> 0x610459ff`)
   - `0x604a53b5`：清除 ISP `node 11` 处理中的 bit 19 约束 (`c818 -> cbcb`)
2. **UI 透明度与约 1.5× 缩放**：
   - `0x61046690`：色轮中心多边形填充透明度从 `0.50f` 降至 `0.20f`
   - `0x612cb874` (`m0` LCD)：`256×256 @ (432, 112)` -> `384×384 @ (368, 112)`
   - `0x612cb8d4` (`m4` EVF) / `0x612cb8ec` (`m5` EVF)：`368×368 @ (608, 163)` -> `568×568 @ (946, 248)`
   - `0x612cb904` (`m6` EVF)：`410×410 @ (563, 179)` -> `640×640 @ (908, 280)`
3. **12 色区顶部“Color + 色块”映射表统一**：
   - 将色轮页 (`0x615026b0`)、拍摄条 (`0x61519120`) 与 Live Info (`0x61602898`) 三个色块表统一从原厂映射改为 `[2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7]`，与 12 色区一一对应。
4. **NVRAM 与冷启动行为**：
   - 保留开机在 `111 == 21` 下的冷启动恢复路径：通过 `cave_set` 自动将 `node 9` 提升为 `node 11` 并从 `0x63210...` 持久化区域水合，确保开机即按 12 色区实际数值生效。

---

## 色轮渲染原理与 OM-3 的区别

本补丁的 12 色区色轮之所以在视觉风格上接近 OM-1 原厂单色 Color Creator、而不同于 OM-3（`E147`）新版 Color Profile 色轮，是因为它并没有也无法直接搬运 OM-3 未编译进 OM-1 的新界面（类型键 `5440–5443`），而是组合了 OM-1 固件内部的两套原生机制：

- **UI 外壳与贴图来自原厂 `CC1`（单色 Color Creator）**：保留 Color Creator 页面外壳（`E14P` 控件 `5028` / `E143` 控件 `5027`），并将 `slot2_id_tab` 所需的色环底图、顶点圆点与彩色光标点全部映射复用自原厂 `CC1` 同一张 `atlas 0` 图集。
- **12 顶点矢量多边形来自唤醒的 PEN-F 血统 `CC2`（C3D 模式 `9`）**：OM-1 / OM-1 II 的 C3D OpenVG 矢量引擎仍内置旧代 12 色区多边形渲染代码（`VARIOUS_DRAW` api 5），原厂只是通过 `hookC3DAllow` 白名单、type `0` 分发表、堆大小与空的 Slot 2 指针屏蔽了它。上述第 1～2 节数据补丁与 `hookVDPack` / `hookVDPack2` 即用于重新唤醒并驱动该原生硬件加速多边形引擎。
