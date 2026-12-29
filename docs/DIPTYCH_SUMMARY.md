# Half-Frame Diptych 技术总结（A53 v5.8）

[← 返回 README](../README.md)

**Half-Frame Diptych（`3:4×2`）** 在 OM-1（同时支持 OM-1 II 移植版 `E14P` 与原厂 OM-1 v1.9 `E143` 双血统及兼容衍生改版）上实现两次普通快门自动合成真全尺寸 **`5184×3456` Q94 双联画 JPEG**，配备双半屏定格预览、高清 `IMG2` 自动回看、`WARM A53` 预热进度条、PlayDB/DCF 增量注册与完整 Touch-AF。

---

## 一、功能架构与拍摄流程

1. **菜单入口与图标**：复用原厂 Image Aspect（设定 `269`）的值 `8`，紧凑标签 **`3:4×2`**（字符串 `0x7f80`）与定制 `[ ] [ ]` 双框 OSD type-11 图标（`0x7fd0..0x7fd2`）。原版菜单从 5 项扩为 6 项，叠加 Crop Modes 时从 8 项扩为 9 项。
2. **`WARM A53` 预热**：进入 `val=8` 后自动触发 `--warm` 预热 Cortex-A53（零 DDR 池）并在 `IMG2` 叠加层显示非破坏性进度条，消除首次合成的冷启动开销。
3. **第 1 张拍摄与分屏预览**：左半实时取景、右半哑光灰面板；拍下第 1 张后原图正常写入 `DCIM/` 并由 A53 后台预解码（`DIPP → DIP2`），同时生成 `448×600`（4×4 盒式滤波，TFT 1:1 零缩放）定格预览。
4. **第 2 张拍摄与全尺寸合成**：左半定格第 1 张高清预览、右半实时取景；拍下第 2 张后通过 Direct-DMA 读取原图并调用 A53 双核引擎完成拼接：
   - 输出 **`5184×3456` Q94 JPEG**（96 px 纯白边框与中缝、DCF 2.0 Exif + `160×120` 内嵌缩略图）；
   - 横握（`ori=1/3`）居中裁切精确 `3:4` 竖条，竖握（`ori=6/8`）满画幅 `4:3` 自动旋转 90° CW/CCW；
   - 两张原图完整保留，合成成片经 PlayDB/DCF 增量注册，可直接进相册查看。
5. **自动回看**：拼图模式下 `hook_dp_rv` 临时屏蔽单张原厂 RecView（同时锁存用户原始设定至 `dp_recview_cfg`）。第 2 张合成完后，在 `IMG2` 叠加层直接展示 `768×512` 预览约 2.5 s（按回放键 `▶` 可进相册查看全尺寸原图）。
6. **A53 运行载荷**：[`mods/diptych/DIPTA53.DAT`](../mods/diptych/DIPTA53.DAT)（`44,581 B`），由 `patch_firmware.py` 自动拷贝到 `to-card-*/DIPTYCH/DIPTA53.DAT` 并做 SHA-256 读回校验。

---

## 二、双血统内存布局与 ABI 差异（`E14P` vs `E143 v1.9`）

构建器 [`mods/diptych/build_diptych_mod.py`](../mods/diptych/build_diptych_mod.py) 分别加载 `prebuilt.json`（`E14P`）与 `prebuilt_e143.json`（`E143`），采用**两段独立动态重定位**（剥离 `0x40000000` 非缓存别名位后按 `'boot' | 'ext' | 'fixed'` 分类，共 `714` 条重定位）：

- **Section 1（`.dp_boot`）**：冷启动安全蹦床与链式钩子，`1,436 B`
- **Section 2**：菜单表与定制双框图标
- **Section 6（`.dp_ext`）**：后台任务、PlayDB/DCF、Direct-DMA、A53 IPC 与 `IMG2` 渲染，`972,800 B`（`prebuilt*.json` 已剥离尾部零初始化 BSS，仅含 `149,040 B` init 载荷）

| 项目 / 符号 | `E14P`（OM-1 II 移植版） | `E143`（原厂 OM-1 v1.9） | 差异说明 |
| --- | --- | --- | --- |
| `END1` 洞区 | `0x6030d000..0x6034d000`（指针 `0x60045f05`） | `0x602f5000..0x6034d000`（指针 `0x60045e3a`） | Section 1 动态分配 |
| `END2` 洞区 | `0x606f7000..0x60710000`（指针 `0x60045f0d`） | `0x60714eb4..0x60750800`（指针 `0x60045e42`） | Section 2 动态分配 |
| `END6` 洞区 | `0x60f3d000..0x61035000`（指针 `0x60045f1d`） | `0x60f29000..0x6102b000`（指针 `0x60045e52`） | Section 6 动态分配（约 1 MB 可用） |
| `GUI_STATE` | `0x603679e4` | `0x60368ba0` | 两者 Live View 均为大端 `0x0108` |
| `TH_PERMIT` | `0xa32db38c` | `0xa32db3a8` | `bit0=TFT(ch=2)`，`bit1=EVF(ch=1)` |
| `s2_dma_copy` | `0x604a2415`（**64-bit**，`[d2,a2],64`） | `0x604afe59`（**32-bit**，`[d2,d3,a2,a3],56`） | 汇编层统一经 `dp_dma_xfer`（帧 `32`）封装 |
| `s2_pool_free` | `0x6054a21c`（帧 **`36`**） | `0x6056c108`（帧 **`32`**） | 按 `.ifdef TARGET_E143` 切换 |
| `dp_th_dump` | `0x601ee02f`（`[d2,a2,a3],16`） | `0x601e9124`（`[a2,a3],12`） | 外层 TH 函数帧两者均为 `76` |
| `split9` 表 | 2 张（`0x606c56a0`, `0x606c56c4`） | 3 张（`0x606e07c4`, `0x606e07e8`, `0x606e08cc`） | E143 多 1 张副本 |
| `extra_gc269_sites[0]` | `0x611c3cee` | `0x611b4bf8`（`SetRec36`，prefix `3d51`） | 其余 6 处结构与 E14P 对称 |
| `gv_sites` | 12 处 | 11 处 | 拍摄 GUI `8 → 1` 重映射 |

---

## 三、12 个 Hook 与链式共存设计

| Hook 符号 | `E14P` 地址 | `E143` 地址 | 链式目标 / 原版回退 | 作用 |
| --- | --- | --- | --- | --- |
| `hook_ic` | `0x610e9069`（6 B） | `0x610dc004`（6 B） | `dp_ic_next`（`0` 时回退原版） | 注入定制 `[ ] [ ]` 双框图标 `0x7fd0..0x7fd2` |
| `hook_str` | `0x610e90fe`（6 B） | `0x610dc099`（6 B） | `dp_str_next` | 注入紧凑画幅名 `3:4×2`（`0x7f80`）；兼容 Q-LUT 的 `7d32e9ffffff` 变体 |
| `hook_crg` | `0x611bb3eb`（6 B） | `0x611ac7c5`（6 B） | `dp_crg_next` | AF 规格映射 `8 → 1`（`4:3`） |
| `hook_crs` | `0x60061204`（8 B） | `0x600605fd`（8 B） | `dp_crs_next`（`0` 时 `cr_ef` + `cr_sin_back`） | Store M 保存保护，避免非法画幅写入 NVRAM |
| `hook_crb` | `0x6006128f`（6 B） | `0x60060688`（6 B） | `dp_crb_next` | 开机恢复标记处理 |
| `hook_clock` | `0x610f0ab8`（5 B） | `0x610e3a53`（5 B） | — | 启动后台监听任务，并在退出 `val=8` 时即时清理叠加层 |
| `hook_dp_img2` | `0x60209455`（8 B） | `0x602032da`（8 B） | — | VSC 提交拦截：Live View 且原厂 `IMG2` 为空时保留状态条/分屏预览/自动回看 |
| `hook_dp_lvl` | `0x602094e9`（5 B） | `0x6020336e`（5 B） | — | VSC `IMG2PLANC` 透明度覆写（仅自身活动时设为 `128`） |
| `hook_dp_th` | `0x601e9d88`（8 B） | `0x601e4f6d`（8 B） | — | TH Live View 入口，实现双半屏视口切换 |
| `hook_dp_rv` | `0x60c0b624`（7 B） | `0x60bfbf25`（7 B） | — | 锁存用户 RecView 开关并返回 OFF，屏蔽单张未拼接回放 |
| `hook_cz1` | `0x60c0439e`（5 B） | `0x60bf4dab`（5 B） | `dp_cz1_next` | `CapThr_ThroughImage` `8 → 1`，修复 Touch-AF `getMovableArea` / `startTouchAF` |
| `hook_cz2` | `0x60c02eac`（5 B） | `0x60bf38d4`（5 B） | `dp_cz2_next` | 取景放大画幅查表 `8 → 1` |

除上述 12 个 Hook 外，构建器还会同步处理：
- `gc269_sites`（基线 7 处 + 额外 7 处 AF/Touch-AF `dp_gc269` 包装）
- `frame_site`（`dp_gvf`：非分屏下 `8 → 9` 居中 `3:4` 框线，分屏下 `8 → 1` 隐藏框线）与 `label_sites`（3 处 `dp_gvl`）
- `jt_touch_scale`（补齐触控缩放跳转表第 8 项，同 `4:3`）
- 第 8 行 `7:5 → 4:3` 尺寸提升、零值画幅区域表自动扫描填充，以及菜单动态扩项

---

## 四、自绘 UI：非破坏性硬件 `IMG2` 叠加层（`dp_osd.inc`）

进度条、状态胶囊、右半边哑光灰板、左半边定格预览与合成后自动回看**都不修改原厂菜单控件或 OSD 字体层**，而是直接借用显示控制器 **VSC** 的第二个视频合成图层 **`IMG2`**（`IMG1` 为实时取景画面，`IMG2` 为额外图像叠加层）：

1. **软件绘制 YUV422 像素缓冲**：在 `.dp_ext` 中维护双缓冲 **`256×36` YUV422** 状态条（`512 B` 行距，每帧 `18,432 B`），由 CPU 逐像素写入底色胶囊（`YUV_BG`）、边框（`YUV_BORDER`）、内置点阵文字（`WARM A53`、`HALF 1/2`、`STITCH`、`DONE` 等）及按百分比填充的进度条（轨道 `YUV_TRACK`，状态色为 `YUV_AMBER` / `YUV_CYAN` / `YUV_LIME` / `YUV_EMERALD` / `YUV_RED`）。
2. **1:1 硬件合成**：`dp_ov_publish` 将缓冲地址、尺寸、位置与行距写入当前活动显示通道（TFT `0x9bb90000` 或 EVF `0x9bb88000`）的 VSC 寄存器，打开 `DMAEN` 的 `bit 4`，保持 **1:1 无缩放（`RSZ1=0`）** 输出。
3. **双 Hook 防冲刷**：
   - `hook_dp_img2`：在 Live View 拼图模式下且原厂 `IMG2` 槽位空闲时保留我们的 `IMG2` 层（`d1 |= 0x10`）。
   - `hook_dp_lvl`：仅在确认当前显示的是自有缓冲区时，将 `IMG2PLANC` 透明度覆写为 `128`。
4. **无痕还原与复用**：进菜单、切画幅或切换缓冲前调用 `dp_ov_release` 关掉 `IMG2` 并恢复备份的 13 个原厂寄存器（含 `SPOS` / `AREA3`）。右半灰板、左半 `448×600`（`896 B` stride）定格预览与 `768×512`（`1536 B` stride）自动回看均复用同一套机制。

---

## 五、关键避坑与静态审计规范

1. **Touch-AF 钩子长度与寄存器契约**：`hook_cz1` / `hook_cz2` 均为 **5 字节** `dc rel32` 跳转桩，**严禁**附加尾部 `0xcb`。`hook_cz1` 前已装载浮点常量 `d3 = 0x43870000`，跳板只能动用 `d0, d1, a0` 并严格保持 `d2, d3, a2, a3, sp` 不变。
2. **`dp_gc269` 12 字节栈帧尾跳**：`CR_A1 != 8` 时必须通过 `jmp (a2)` 直接尾跳到 `dp_gc269_next`，禁止额外叠加 `call` 栈帧。
3. **MN10300 `call target,[regs],F` 栈帧重叠红线**：`call` 保存的 `N` 个寄存器位于 `[F - 4*N .. F - 4]`，而嵌套 `call` 会覆盖 `(0,sp)`、局部变量从 `(4,sp)` 起写，必须满足 **`F - 4*N >= max_local_end`**。历史上 v5.6 曾因 `dp_ov_release` 帧重叠导致 OK 进超级菜单卡死重启；现已由 [`mods/diptych/asm_diptych.sh`](../mods/diptych/asm_diptych.sh) 自动强制审计（当前 **`0/0`，182 函数 / 237 调用，零 `exreg1`**）。
4. **花屏消除与切画幅即时退出**：在向 `REV`（`768×512`）或 `PREV` 写入前先调用 `dp_ov_release` 消隐 `IMG2`，并在释放池 / 写日志之前先发布自动回看（RecView OFF 时跳过 `REV` DMA）；`dp_th_tramp`、`dp_commit_image`、`dp_ov_sync`、`dp_clock_hook` 四层同步拦截 `CR_A1 != 8` 并中止预热，防止切换画幅后右侧 UI 残留。

---

## 六、日志诊断（`DIPTLOG.TXT`）与验证状态

运行期会在 SD 卡写入 `DIPTLOG.TXT`（示例字段）：

```text
LOAD_L: 28.5ms DEC_R: 973.0ms ENC_Q94: 451.4ms TOTAL=1453.3ms
PROF_US=<T_RD> <T_RPC> <T_WR> <T_PRE>   (hex microseconds, USCLK = 1 MHz)
```

- `D0=00000009`、`D8=4a504731`（`"JPG1"`）、`D10=00000003`：成功写入 `DCIM/` 并注册 PlayDB
- `D4=00000002`：命中 `DIP2` 预解码快速路径（`00000001` 为 `DIP1` 回退）
- `D5=00000000`：A53 已预热，零冷启动开销
- `PROF_US`：依次为第 2 张 SD 读取、CPU1 RPC + A53 合成、写卡 + PlayDB 注册、第 1 张后台预解码（十六进制微秒）

**验证状态**：
- **`E14P` 真机已验证**：v5.7 核心引擎在实机上完整验证通过（双半屏预览、A53 合成、自动回看、Touch-AF、OK→超级菜单、无横条花屏、`WARM A53` 期间切画幅即时退出）。
- **`om-emu` 与单测已验证**：v5.8 双血统构建（原版 `E14P`、原版 `E143` 及三合一合版）均通过 `asm_diptych.sh all`（`0/0` 静态栈帧审计）、20/20 MN10300 CPU 单测、8 组合构建矩阵以及 `om-emu --sec-ready` + OK→SCP。
- **待真机确认**：原厂 `E143 v1.9` 与 v5.8 三合一合版的实机刷写与实拍验证。
