# OM-1 Mark II (E146) 焦点合成镜头解锁 — fs1 移植

把 caduceus-om3 PR #79(OM-3 fs1)的方法移植到 **OM-1 Mark II (E146) 固件 v1.3**:
让"其他方面合格"的自动对焦镜头也能使用机内焦点合成(focus stacking)。
**仅修改 2 个字节**;焦点包围、合焦步进、拍摄与合成代码全部不变。

## 状态

- 静态分析:完成,GNU objdump (mn10300-elf, binutils 2.43) 交叉验证。
- 模拟器判定测试:通过(原版正确拒绝、补丁版正确放行,见下)。
- **真机测试:未做。** 刷机有变砖风险,请按文末清单进行。

## 逆向分析(全部地址为 E146 v1.3 主代码块运行时地址,基址 0x60021020)

固件 `OLY_E_146_1300_0000_0000.BIN`,主块 SHA-256 与 om-emu 锚定值一致:
`125c9ff8f43396f48f55b9b3a62279a9fea29623038e02cb4b397f6a76c7c95c`

诊断字符串 `fcs_check_focus_stacking_enable` 位于 `0x60a34fe4`(块内偏移 `0xa13fc4`),
其唯一引用在判定例程内,据此定位:

```
0x608fd3dc  clr  d2                       ; 决策 = 0(禁用)
0x608fd3dd  call 0x602e1db1, [], 4        ; 查询 1:一般排除(thunk → 0x60148c9a)
0x608fd3e4  extbu d0
0x608fd3e5  cmp  d2, d0                   ; 结果 != 0 →
0x608fd3e6  bne  0x608fd3f6               ;   拒绝【保留不动】
0x608fd3e8  call 0x602ec3a8, [], 4        ; 查询 2:镜头堆栈能力字节
0x608fd3ef  extbu d0
0x608fd3f0  cmp  1, d0                    ; 能力 != 1 →
0x608fd3f2  bne  0x608fd3f6               ;   拒绝【补丁点:c904 → cbcb】
0x608fd3f4  mov  1, d2                    ; 启用
0x608fd3f6  mov  (0xa340c7fc), d1         ; 诊断门(btst bit 9)
0x608fd400  beq  0x608fd411               ; 关闭时不打印
0x608fd402  mov  0x60a34fe4, a0           ; "fcs_check_focus_stacking_enable"
0x608fd40a  call 0x609d840e               ; 诊断打印
0x608fd411  mov  d2, d0
0x608fd412  extbu d0
0x608fd413  ret  [d2], 8                  ; 返回决策
```

查询 2(`0x602ec3a8`,全固件唯一调用者就是本例程)与 OM-3 的 `0x602fdc68` 逐点同构:

```
0x602ec3a9  call 0x602e4ba0               ; 取镜头记录指针
0x602ec3af  cmp  0, a0                    ; 空记录检查
0x602ec3b3  movbu d0, (119091, a1)        ; 镜头记录偏移 119091 的能力字节
                                        ; ← 与 OM-3 完全相同的偏移
```

调用链:`0x608fc39e`(thunk:`call16 0x608fd3dc; extbu d0; ret`)→ 本例程。

**唯一的修改**:块内偏移 `0x8dc3d2`(运行时 `0x608fd3f2`)
`c9 04`(bne 拒绝)→ `cb cb`(nop; nop),使合格镜头直接落到 `mov 1, d2`。
第一道排除检查(手动镜头/无镜头等)原样保留。无新增 hook、代码注入或白名单。

## 文件

| 文件 | 说明 |
|---|---|
| `patch_fs1_e146.py` | 补丁生成器:校验 SHA-256 与原始字节 → 修改 → 重加密 → 重算校验和 → 重打包 |
| `out-fs1/OLY_E_146_9999_0000_0000.BIN` | 补丁固件(240,517,120 字节,仅 2 字节不同,版本号 9999) |
| `out-fs1/main-patched.bin` | 解码后的补丁主块(模拟器用) |
| `focus_stacking_e146.mjs` | 模拟器判定测试(在 WSL 的 om-emu 中运行) |
| `mn103dis.py` | 分析用的最小 MN10300 反汇编器(参照 om-emu 解码表编写) |

重新生成补丁:`python patch_fs1_e146.py`(需要原版 .BIN 与 om-emu/tools/olyfw.py)。

输出文件名用 9999 版本号(与社区的 E1479999.BIN / E1259999.BIN 同一惯例),
确保 1.3 版相机接受刷入。想回官方固件时,把官方 1.3 文件也按 9999 命名刷回即可
(直接刷 1.3 会被版本检查拒绝降级)。

## 模拟器测试(focus_stacking_e146.mjs)

在 om-emu 中启动完整 E146 会话,把两个查询函数替换为受控桩(`mov value,d0; ret`),
然后单步执行**真实的**判定例程:

| 用例 | 原版 | 补丁版 |
|---|---|---|
| 未列表 AF 镜头(排除=0,能力=0) | 0 禁用 | **1 启用** |
| 列表镜头(排除=0,能力=1) | 1 启用 | 1 启用 |
| 被排除(排除=1,能力=0) | 0 禁用 | 0 禁用 |
| 被排除(排除=1,能力=1) | 0 禁用 | 0 禁用 |

两版全部:正常返回、d2/d3/a2/a3/SP 哨兵值完好。测试同时验证了补丁的
效果(未列表→启用)和无害性(其余用例不变)。

复现(WSL Ubuntu,om-emu 检出 + `unpacked/E146/` 就位):

```sh
cd ~/om-emu
OM_FW_DIR=~/fw OM_EMU_MODEL=E146 node focus_stacking_e146.mjs \
  ~/om-emu/emu ~/fw/main-stock.bin   ~/fw/card.omsd /tmp/stock.json
OM_FW_DIR=~/fw OM_EMU_MODEL=E146 node focus_stacking_e146.mjs \
  ~/om-emu/emu ~/fw/main-patched.bin ~/fw/card.omsd /tmp/patched.json
```

## 真机测试清单(未做,刷机前必读)

**风险**:刷写中断可能导致相机无法启动。满电、竖拍电池手柄断开、
备好官方恢复文件。只对 E146(OM-1 Mark II)且当前版本 1.3 的机身操作。

1. 把 `out-fs1/OLY_E_146_9999_0000_0000.BIN` 复制到 SD 卡 `DCOLYMP/` 目录。
2. 按住 OK 键开机进入固件更新,确认提示版本后执行。
3. 装上测试镜头(如 17mm f/1.8 II 等非官方列表 AF 镜头):
   - [ ] 正常启动、自动对焦、单张拍摄正常
   - [ ] 普通拍摄模式下 Focus BKT + Focus Stacking 菜单项可选
   - [ ] 三脚架上拍摄静态主体:逐帧合焦、保存源片、完成合成
   - [ ] 回放和电脑上检查合成结果(菜单可选 ≠ 通过)
   - [ ] 换不同帧数/焦距差/RAW+JPEG 再试;每次堆栈后相机仍响应
   - [ ] 焦点包围(不合成)、普通拍摄、视频正常
   - [ ] 换官方支持的 PRO/微距镜头,堆栈仍正常;无镜头/手动镜头时限制依旧
   - [ ] 记录固件标识、镜头型号/固件、设置与结果
4. 若冻结/不合焦/无合成:停止测试,用官方 1.3(按 9999 命名)恢复。

## 与既有实现的关系

- 方法与地址证据独立于两者,但思路同源:
  [caduceus-om3 fs1](https://github.com/androidfanman/caduceus-om3/pull/79)(OM-3 1.1,
  补丁点 0x6090199e)与 [emudojo 的 E-M1 II 补丁](https://github.com/emudojo/caduceus/tree/omdem12-implement-colors-more/patches/omdem1mk2/focus_stacking)
  (E125,补丁点 0x60656a4a)。三者的查询 2 都读镜头记录偏移 119091,
  补丁字节相同(c904 → cbcb),仅地址不同。
- om-emu(flatpanda)用于解码校验、反汇编参考与判定测试;其 E146 端口
  支持完整启动会话,使本测试成为可能。
