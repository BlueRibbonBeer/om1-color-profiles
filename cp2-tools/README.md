# cp2-tools — 色轮移植 v2 的辅助脚本

Windows 侧 Python,直连 `http://127.0.0.1:890x`(mirrored 网络的回环共享,不需要中继)。
实例需要 `--debug-api`。脚本都从环境变量 `OMS_SHOTS`(缺省为本目录下的 `shots/`)存放截图和日志。

## 驱动模拟器(不看图,只读数值和状态)

```
python settings.py  8903 cp8903 111,902,967          # 读设置值
python st.py        8903 cp8903                     # 当前 phase / 最后一个输入后的 GUI 状态
python uilog.py     8903 cp8903 12                  # 最近 12 个输入各自引起的状态迁移
python drv.py       8903 cp8903 pm_steps -37         # 从任意界面走到 Picture Mode 页,再拨 37 格(+ 往 Vivid,- 往 ART 16)
python scp_cycle.py 8903 cp8903 -1,-1,1              # 打开超级控制面板,在照片模式格拨副拨盘,打印每步后的设置 111
python shoot.py     8903 cp8903                      # 半按 + 全按,报告会话状态
python waitup.py    8903:cp8903 8904:base8904        # 等实例起来
```

`drv.py` / `scp_cycle.py` 是**状态驱动**的:每个输入后读固件报告的 GUI 状态,不对就停,不会盲发按键(PITFALLS #26)。
拨盘一律一格一个输入(PITFALLS #25)。

## 分析固件

```
python find_all_tables2.py <主块.bin>              # 全镜像扫"按照片模式值排列"的表(任意步长、u8/u16/u32 键)
python interior_refs.py   <主块.bin>               # 指向各旧表区域内部的全部 32 位字(区分指针/字节巧合)
python diff_ranges.py     <a.bin> <b.bin>           # 两个主块的字节差异区间
bash dumpcode.sh                                     # (WSL)把 GUI 与设置引擎代码线性反汇编到 /tmp/p0/dis-*.txt
python triage40.py dis-gui.txt 40,39,41              # 在反汇编里筛出照片模式代码中的立即数 39/40/41
python dis_range.py 0x611b7c31 0x611b7e15            # 打印一段线性反汇编
```

`strings.mjs` / `strcheck.mjs` / `playwatch.mjs` 要在 WSL 的 ext4 里用 Node 26 跑(各文件头有命令)。
`playwatch.mjs` 起一个不带服务器的 play 会话并在 boot 前挂写监视点——注意它另占约 1GB 内存(PITFALLS #20),
而且经模拟器接管的 `memcpy` 写内存时监视点不会命中(PITFALLS #28)。

## 跨型号对照(E147 / OM-3 对 E146;2026-11-26 新增,方案见 `../COLORWHEEL_PORT_E146_PLAN.md`)

都只读固件文件,用 `python -I` 跑;地址是运行时地址,主块基址一律 `0x60021020`(E146、E147 相同)。

```
python -I fw_unpack.py  <容器.BIN> <输出目录>                       # 解包容器,逐块打印校验与 sha256 并写盘
python -I fw_scan.py    <主块> 0x60021020 111,7,8 [个数]            # 找含某 u32 序列的数组及其地址引用
python -I fw_words.py   <主块> 0x60021020 <起> <止> [列数]           # 按 u32 转储(标出字符串)
python -I fw_words.py   <主块> 0x60021020 ptr <地址,地址>           # 找指向这些地址的 32 位字(附前两个字节)
python -I fw_find.py    <主块> 0x60021020 <十六进制字节> [前] [后]   # 找原始字节模式,打印附近的 u16
python -I fw_grp.py     <主块> 0x60021020 <组地址> [值表地址 项数]    # 解码设置组(34 B 记录)、描述符、记录数组
python -I fw_editors.py <主块A> 0x60021020 <主块B> 0x60021020        # 找"键 + 一串函数指针"的编辑器类型记录
python -I fw_ffruns.py  <主块A> 0x60021020 <主块B> 0x60021020        # 0xFF 空闲区统计
python -I fw_strdiff.py <主块A> 0x60021020 <主块B> 0x60021020 <正则|hist> [上限] [最短] [起 止]   # 字符串差集
```

E147 已解包:`../e147/blk*.bin`(Windows)与 `/root/om-emu/unpacked/E147/`(om-emu 用)。
`wsl_e147_start.sh` 启动 8905 端口的 OM-3 参考实例(`MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/…/cp2-tools/wsl_e147_start.sh`)。
注意:`keys.py goto:pm` 只适用于 E146;E147 的照片模式画面是 `SS_MENU_LV/ID_ST_MENU_DIRECT`(PITFALLS #34)。
