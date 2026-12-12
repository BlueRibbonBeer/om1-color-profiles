# 奥林巴斯固件修改完整手册(E146 实战版)+ 踩坑记录

> 一次完整实战的沉淀:在 OM-1 Mark II (E146) v1.3 固件上移植 focus stacking 镜头解锁
> (caduceus-om3 PR #79 的 fs1)。本文覆盖**从官方固件到刷机的全流程**、逆向工具箱、
> 踩坑清单和环境运维手册。项目分析细节另见 `FOCUS_STACKING_E146.md`。
> 环境:Windows 11 + WSL2 Ubuntu 24.04(mirrored 网络)。

---

# 第一部分:固件修改全流程

## 0. 流程总览

```
官方 .BIN ─→ ① 解包/解码 ─→ ② 校验(SHA-256) ─→ ③ 逆向定位补丁点
                                                      │
刷机 ←─ ⑦ 重打包+验证 ←─ ⑥ 修改字节(2B) ←─ ④⑤ 设计补丁+交叉验证
                                                      │
            真机测试清单 ←─ ⑧ 模拟器判定测试(原版 vs 补丁对照)
```

核心原则(社区验证过的):**最小侵入**——只 NOP 掉一个条件分支,保留其余全部逻辑,
带原始字节断言防刷错固件。OM-3/E-M1 II/E146 三个机型的同类补丁都只有 2 字节。

## 1. 获取固件

- 官方渠道下载(OM System 官网支持页)或用 om-emu 的下载器:
  `node emu/bin/fetch-fw.mjs --model E146`(从厂商更新 API 拉)。
- **版本锚定**:改哪版就锚哪版。E146 v1.3 = `OLY_E_146_1300_0000_0000.BIN`,
  om-emu 的 `emu/src/fw/models.mjs` 里钉了它的 SHA-256,拿来做完整性验证最方便。

## 2. 解析/解包容器

工具:`om-emu/tools/olyfw.py`(独立 Python,无依赖)。容器格式(社区 oly_fw_manip):

```
文件 = 若干块顺序拼接,每块 <head:32><body:len><tail:32>
head/tail(LE): 0x00 'OE'/'OM' 签名 | 0x04 加载地址 | 0x0C body 长度
               0x10 版本(BCD) | 0x14 flags | 0x1C 校验和
flags: 0x0000 明文代码 | 0x0100 加扰代码 | 0x01xx 资源
加扰: 每 16 字节按 PERM 换位再 XOR 0xFF
校验: sum32(所有 u32 LE, head + 解扰 body + tail) == 0
```

```bash
python om-emu/tools/olyfw.py OLY_E_146_1300_0000_0000.BIN --dump
# 输出每块的解码体: *.blk<偏移>.<签名>.<flags>.bin
# E146 v1.3 共 6 块;主代码块 = blk00000000(load 0x50000000,32MB,flags 0x0100)
```

验证:主块 SHA-256 必须与 models.mjs 的 `rom_sha256` 一致
(E146 v1.3 = `125c9ff8f43396f4...`,任何不符立即停)。

## 3. 地址映射(关键!)

```
运行时地址 = 块内文件偏移 + 0x60021020     ← E146/E147/E125 通用(见 models.mjs image_base)
```

- 固件加电后在 0x50000000 原地跑复位头,复制自己到 0x60000000 段再跳转
  (复位头里 `fc dc c5100260` = mov 0x600210c5, a0 就是跳转目标)。
- **自检方法**:找一个已知字符串的文件偏移 X,算 0x60021020+X,再在代码里搜
  `fc dc <该地址 LE>` 引用——能对上说明基点没算错(别猜,一定要交叉验证)。

## 4. 逆向定位(以 focus stacking 为例)

**方法论:诊断字符串 → 引用点 → 例程 → 结构比对 → 确认补丁点。**

```python
# ① 搜诊断字符串(奥林巴斯固件自带函数名诊断串,跨机型共享)
needle = b'fcs_check_focus_stacking_enable'
# E146 命中于文件偏移 0xa13fc4 → 运行时 0x60a34fe4

# ② 搜引用:mov imm32,an 的编码是 fc dc <imm32 LE>
import struct
data.find(struct.pack('<I', 0x60021020 + 0xa13fc4))
# 命中于 0x8dc3e2(fc dc 在 0x8dc3de... 按实际对齐)

# ③ 反汇编周边,找例程边界(上一个 ret 之后 = 新函数入口)
# ④ 全固件扫描 call 目标,确认调用关系(dd=call32, cd=call16 ±32KB!)
```

E146 v1.3 的完整定位结果(备查):

| 对象 | 地址 | 说明 |
|---|---|---|
| 例程入口 | `0x608fd3dc` | `fcs_check_focus_stacking_enable` |
| 调用 thunk | `0x608fc39e` | `call16 例程; extbu d0; ret`(导出封装) |
| 查询 1 | `0x602e1db1` | 一般排除检查(→0x60148c9a,7 个调用者),**保留** |
| 查询 2 | `0x602ec3a8` | 镜头记录 +119091 能力字节(唯一调用者=本例程) |
| **补丁点** | **`0x608fd3f2`** | `c9 04`(bne 拒绝)→ `cb cb`(nop nop) |
| 诊断开关 | `0xa340c7fc` bit9 | btst 512(测试时清零防打印阻塞) |
| 文件偏移 | `0x8dc3d2` | 0x608fd3f2 − 0x60021020 |

例程结构(三个机型同构,连镜头记录偏移 119091 都相同):

```
clr  d2                     ; 决策=0
call 查询1 → cmp → bne 汇合点    ; 第一道排除:保留不动
call 查询2 → cmp 1 → bne 汇合点  ; 能力检查:← 补丁点(NOP 掉这个 bne)
mov  1, d2                  ; 启用
<诊断打印(带函数名字符串)>       ; 靠这个字符串定位整个例程
mov  d2,d0; extbu; ret
```

## 5. 反汇编工具箱

**(a) 在线 ISA 权威** = om-emu 源码:`emu/src/core/cpu.mjs` 的 `insnLength()` +
`emu/src/core/interp.mjs` 的 decode 分支。写最小反汇编器(`mn103dis.py`,已在本目录)就是照抄这两个表。

**(b) GNU objdump(权威交叉验证)**,WSL 里编译一次:

```bash
apt install build-essential
curl -O https://mirrors.aliyun.com/gnu/binutils/binutils-2.43.tar.xz   # 或 tuna 镜像
tar xf binutils-2.43.tar.xz && cd binutils-2.43
./configure --target=mn10300-elf --disable-nls --disable-werror
make -j$(nproc) all-binutils
cp binutils/objdump /root/mn10300-objdump
# 用法:dump 一段出来反汇编,--adjust-vma = 块偏移 + 0x60021020
dd if=主块.bin bs=1 skip=$((0x8dc390)) count=144 of=/tmp/w.bin
/root/mn10300-objdump -D -b binary -m mn10300 --adjust-vma=0x608fd390 /tmp/w.bin
```

**(c) MN103/AM33 编码速查**(本流程用到的):

| 字节 | 指令 | 备注 |
|---|---|---|
| `cb` | nop | 1 字节 |
| `c9 xx` | bne disp8 | **目标 = 指令地址 + disp8**(不是 next+d) |
| `c8 xx` | beq disp8 | 条件码:8=EQ,9=NE |
| `80\|(s<<2)\|d imm8` | mov imm8, dn | 2 字节,如 `8a 01`=mov 1,d2 |
| `fc dc imm32` | mov imm32, an | 6 字节,搜字符串引用就搜它 |
| `dd rel32 mask val` | call | 7 字节,目标=地址+rel32;mask 是保存寄存器位图,val 是栈分配 |
| `cd rel16 mask val` | call16 | 5 字节,±32KB——**扫描调用者时别漏了它** |
| `df mask val` | ret | 3 字节,mask 恢复寄存器,val 弹栈 |
| `dc rel32` | jmp | 5 字节 |
| `a0 imm8` / `a8` | cmp imm,d0 / cmp d2,d0 | 置标志位给 bne 用 |

## 6. 修改 + 重打包(`patch_fs1_e146.py`,可直接改机型复用)

```python
# 断言三连,防刷错固件:
assert sha256(主块) == 官方锚定值          # 固件版本对
assert 主块[补丁偏移:补丁偏移+2] == c904   # 原始字节对(地址对)
主块[0x8dc3d2:0x8dc3d4] = cbcb            # 2 字节修改

# 版本号 9999(BCD),确保 1.3 的相机接受"升级"(社区惯例 E1479999/E1259999)
struct.pack_into('<H', head, 0x10, 0x9999)

# 重算尾校验和:cks = -(sum32(head) + sum32(新解扰body) + sum32(cks置0的tail))
# 重加扰 body(olyfw.scramble),拼接:head + 加扰body + 新tail + 其余块原样

# 回读验证:重新 walk 输出文件 → 全部块 cksum_ok;补丁点字节 = cbcb;
#          解扰主块与原版逐字节 diff = 恰好 2 字节
```

输出 `out-fs1/OLY_E_146_9999_0000_0000.BIN`。

## 7. 模拟器判定测试(刷机前的逻辑验证)

把 OM-3 的 `focus_stacking.mjs` 配方移植过来(`focus_stacking_e146.mjs`):
在 om-emu 里启动完整会话,把两个硬件查询函数换成 5 字节桩(`80 val df 00 04`
= mov val,d0; ret),单步执行**真实例程**,四个用例:

| 用例 | 原版期望 | 补丁版期望 |
|---|---|---|
| 未列表 AF 镜头(排除=0,能力=0) | 0 | **1** ← 补丁效果 |
| 列表镜头(能力=1) | 1 | 1(不变) |
| 被排除(排除=1)×2 种 | 0 | 0(排除逻辑保留) |

同时校验:正常返回 + d2/d3/a2/a3/SP 哨兵值完好。
**原版必须返回 0、补丁版返回 1**——两边都测才证明测试有效。
桩入口写法:`dd <rel32到例程> 80 08 cb`(call,mask=80 存 d2,栈 8——与真实 thunk 一致);
测试时清零诊断开关字(`0xa340c7fc`)防打印阻塞,finally 里恢复。

```bash
# WSL,~/om-emu 下(EME 参数是 emu/ 子目录!)
OM_FW_DIR=/root/fw OM_EMU_MODEL=E146 node focus_stacking_e146.mjs \
  /root/om-emu/emu /root/fw/main-stock.bin   /root/fw/card.omsd /tmp/stock.json
OM_FW_DIR=/root/fw OM_EMU_MODEL=E146 node focus_stacking_e146.mjs \
  /root/om-emu/emu /root/fw/main-patched.bin /root/fw/card.omsd /tmp/patched.json
```

另:播放器加载 `--main 补丁块` 时会自动做 patch audit(输出改动字节数 +
"补丁字节都在启动加载的代码里"),是免费的正确性检查。

## 8. 刷机与真机验证

- 刷机:补丁 BIN 复制到 SD 卡 `DCOLYMP/` 根目录 → 相机持 OK 键开机 → 确认版本(显示 9.9.99)→ 执行。
- **回滚**:官方 1.3 也改名成 `OLY_E_146_9999_0000_0000.BIN` 刷(直接刷 1.3 会被版本检查拒降级)。
- 满电、备好恢复文件;完整真机测试清单见 `FOCUS_STACKING_E146.md`(含"菜单可选≠通过,
  必须完成合成输出"等验收标准)。

## 9. 移植到其他机型的最短路径

1. 拿固件 → olyfw.py 解包 → 对 models.mjs 锚 SHA-256(没锚就自己记一份);
2. 搜 `fcs_check_focus_stacking_enable` 字符串 → 偏移 + **该机型的 image_base**(查 models.mjs,
   务必用字符串引用交叉验证基点)→ 搜 `fc dc <addr LE>` 引用;
3. 反汇编定位例程(找 ret 边界),确认同构:两道查询 + bne + `mov 1,d2`,查询 2 读镜头记录 +119091;
4. 扫调用者确认调用关系(**记得扫 call16 `cd`**,E146 的例程就只有 call16 调用者);
5. 补丁 `c904→cbcb` + 全套断言 + 重打包(第 6 节脚本改两个常量即可);
6. 移植判定测试(改 4 个地址:例程/查询 1/查询 2/诊断开关字——开关字从例程里
   `mov (abs),dn + btst` 指令读出来);
7. 模拟器对照测试 → 真机清单。

---

# 第二部分:环境运维与踩坑清单

## 环境拓扑(现状)

```
Windows 浏览器
   │ http://127.0.0.1:18901/?t=stock8901   ← 原版 E146
   │ http://127.0.0.1:18902/?t=fs8902      ← 补丁 E146
   │ http://127.0.0.1:18903/?t=e14p8903    ← E14P(E143 移植固件,补丁版)
   ▼ (WSL mirrored 网络的回环共享)
WSL Ubuntu (/root)
   ├─ relay2.mjs                 18901→8901,18902→8902,18903→8903(HTTP 头改写)
   ├─ om-emu(~/om-emu,ext4!)  play.mjs × 3(必须 Node 26!)
   │    8901=E146原版 8902=E146补丁(--main) 8903=E14P(OM_EMU_MODEL=E14P)
   ├─ /root/node-v26.11.1-linux-x64/bin/node   ← 唯一可用的 node
   └─ /root/fw/  (固件 BIN、main-stock/main-patched.bin、card.omsd)
```

## 踩坑清单(按现象索引)

| # | 现象 | 根因 | 解法 |
|---|------|------|------|
| 1 | 页面能开、按钮都在,**屏幕全黑**;状态栏却显示 running/shooting | WSL apt 装的 **Node 18 缺 `zlib.crc32`**(Node 20.15+ 才有),`/api/frame` 的 PNG 编码每次抛错,服务器直接掐断连接 | 装 Node 26 官方 tarball(阿里云/清华镜像),所有 node 命令都用它 |
| 2 | `/api/frame` 直连返回 `code=000`,服务器日志却无报错 | 同上:请求处理函数抛错走 `failed()` → `res.destroy()`,**空响应、不留日志** | 修 Node 版本;排查此类问题先给 `server.mjs` 的 `failed()` 加 `process.stderr.write(String(e&&e.stack\|\|e))` |
| 3 | om-emu 在 **Windows 原生 node** 上报 `ENOENT: C:\C:\...` | 它用 `new URL(...).pathname` 拼仓库根路径,Linux 专属写法 | 全部在 WSL 里跑,别在 Windows 侧跑 |
| 4 | 在 WSL 里跑 `/mnt/c/...` 上的 om-emu 报 `SyntaxError: ... already been declared`,但**文件 md5 与正常副本一致、确实只有一处 import** | **drvfs(9P) 上 node ESM 加载异常**:`readFileSync` 读到好内容,ESM loader 却读到幻影内容 | 永远把代码放 WSL 原生文件系统(ext4,如 `~/om-emu`)再跑;`/mnt/c` 只当搬运通道 |
| 5 | nohup 启动的 WSL 后台进程,**wsl 调用一结束就全没了** | 本机 WSL 的会话清理会杀掉随会话启动的子进程,nohup 保不住 | 把所有进程放进一个 `run_in_background` 的常驻任务(`... & sleep infinity`) |
| 6 | 一条命令里启动多个进程,第二个起的名字不对/行为怪 | **Bash `&` 优先级**:`cd X && A & B &` 解析为 `(cd X && A) &` + `B &`,B **不继承 cd** | `cd X; A & B & C &`(分号,不是 &&) |
| 7 | `pkill -f xxx` 后命令以 **exit 15** 结束、输出全丢 | 模式匹配到了**自己的 bash -c 命令行**(完整字符串里含同样的字面量) | 用不自匹配的写法如 `pkill -f 'port 890[2]'`,且同一命令里不再出现字面 `port 8902`;或拆成两次调用 |
| 8 | 穿过多层 shell(Git Bash→wsl→bash→python heredoc)写文件,JS 字符串里的 `\n` 变成**真实换行**导致语法错误 | 引号层级逐层吃反斜杠 | 彻底避免反斜杠:Python 用 `chr(10)`/`chr(92)`,JS 用 `String.fromCharCode(10)` |
| 9 | Windows 访问 WSL 服务:LAN IP(192.168.x.x)**不通**,127.0.0.1 反而通 | WSL2 **mirrored 网络模式**:回环在主机和 WSL 间共享,但 LAN IP 指向主机自身协议栈 | 直接用 `http://127.0.0.1:<port>` |
| 10 | WSL 里 curl 本地服务返回 502 | WSL 配了 HTTP 代理(`http_proxy=127.0.0.1:7897`),`no_proxy` 未覆盖所有场景 | 测试一律加 `--noproxy "*"` |
| 11 | **页面按钮点了没反应**,画面正常、状态也正常 | om-emu 的防 DNS-rebinding 校验:POST 的 `Origin` 头必须是真实端口(8901/8902),浏览器发的是中继端口(1890x) → **403**,而页面 `fetch().catch(() => {})` 把错误静默吞掉 | 中继必须**改写 HTTP 头**(Host/Origin 的端口 1890x→890x,见 `relay2.mjs`);`--x-mutant no-host-check` 只豁免 Host,**不豁免 Origin**,别依赖它 |
| 12 | 换中继的空窗期后,按钮**彻底**没反应(连 403 都没有了) | 页面把会话标记为 `stopped=true`,之后 `send()` 直接 return,静默丢弃(cseq 在涨但无请求) | **刷新页面**即可清除;判断方法:evaluate 读页面的 `stopped` 变量 |
| 13 | 用 curl 测输入接口**一切正常**,浏览器里却失败 | curl 不带 `Origin` 头,恰好绕过校验 | 复现浏览器行为要补:`-H "Origin: http://127.0.0.1:1890x" -H "Host: 127.0.0.1:1890x"` |
| 14 | 用 MouseEvent/`.click()` 模拟点击页面按钮,**不触发输入** | 页面按钮监听的是 **`pointerdown`/`pointerup`**(PointerEvent),不是 click/mousedown | 派发 `new PointerEvent('pointerdown', {bubbles:true, pointerId:N, ...})` + 对应 up |
| 15 | 页面真实发出的请求在 `performance.getEntriesByType('resource')` 里**看不到** | 失败/被掐断的 fetch 不一定生成 resource 条目 | 劫持 `window.fetch` 包一层 try/catch 记录 status/err,才能看到 403 这类被吞的错误 |
| 16 | git clone github.com 直连**被重置**,但 api.github.com/raw 正常 | 网络环境对 github 主站不友好 | 用 `https://api.github.com/repos/<owner>/<repo>/tarball` 下载仓库压缩包 |
| 17 | 下载大文件(几十 MB tarball)**被超时截断**,tar 报错 | 单次 curl 超时 | `--retry 3 --max-time 900` + 后台任务;下载后 `tar tzf` 验证完整性再解压 |
| 18 | **补丁固件真机刷不进去**(原文件能刷) | E143(OM-1)的更新器拒绝**被改动过的头部版本号**:head ver 0x1900→0x9999 被拒。真机三文件对照实验已证实(原文件✅ / +2字节+9999版本❌ / +2字节保持0x1900✅);裸代码体字节补丁 + 重算尾校验和可刷,与社区配方(om1_nd128.py "preserve the entire header"、ABel 历史模组)一致。离线辅助证据:其他块中不存在主块的 sha256/md5/sha1(无哈希清单) | **头部 32 字节一字不动**,只改代码体 + 重算尾校验;文件名版本不被校验(可随意命名) |
| 19 | 跨型号移植固件(E146 代码装 E143 包)**在模拟器里起不来** | om-emu 的机型不是"代码是什么"而是"钉死的事实表/端口映射":E143 是参考机型走恒等映射,混血固件必须注册成**新机型代码**(如 E14P:E146 的事实表 + E146 端口别名 + 自己的 bin 名/unpacked 目录),且 NAND 提取文件必须从**该固件自己的 .BIN** 生成(mknand 脚本),不能用别的机型的 | 见本目录 make_e143port_model.py / alias_ports_e143.py / mknand_e14p.mjs 三件套 |
| 20 | **所有 `wsl` 命令超时**(`Wsl/Service/0x8007274c`),但已经在跑的模拟器端口还能应答 | `.wslconfig` 把 WSL 内存硬限在 **4GB、无 swap**;每个 play 实例约 1.0–1.3GB,开到第 3 个(或再加一个实验会话)就把虚拟机撑爆 | **同时最多 2 个实例**(1 个原版对照 + 1 个被测)。多开的用
`curl -X POST -H "x-token: <token>" -H "Content-Type: application/json" -d "{}" http://127.0.0.1:<port>/api/quit`
停掉(在 Windows 侧直接发,不用进 WSL);跑实验会话前先腾内存 |
| 21 | 表扩了、计数改了,页面上新条目**仍是空白** | 页面从**另一张没找到的表**取名字/图标(直接页用的是描述符块 `0x61518d58` 指向的三张静态表) | 用调试 API 的读监视点,对比原版/补丁实例在同一操作下读了哪些地址,差集就是漏的表;别从"应该走这张表"推断 |
| 22 | 以为某列数据是"开机时填的",花很久找写入者 | 自己写的转储脚本把 12 字节行的结构解析错了(把 type 读成了 label) | 下结论前用原始字节复核解析;并且"监视点没有命中"时先怀疑解析,再怀疑机制 |
| 23 | 把旧表所在区域当空闲区复用,结果别处出错 | 有指针指向旧表**内部**(列偏移、末行哨兵);别的设置的表可能紧挨在旧表后面 | `cp2-tools/interior_refs.py` 列出指向一片区域内部的每一个 32 位字;`cp_build.py` 现在在写入前检查"没有任何字指向将被覆盖的旧表" |
| 24 | 选中新模式后,设置里存的是**另一个模式** | 新记录照抄了参照模式的记录。记录第 k 字 = 写入组内第 1+k 个设置的**原始值**(第 0 字 → 设置 111 的原始照片模式);界面值是拿 111 的原始值**反查首字相同的记录**得到的,重复就落到原版那行(2026-11-26 复核更正:早先写的"族/变体"说法是错的) | 记录用 `{值,0,0,0}` 能显示/选中正确,但 54–59 **不是引擎认识的原始模式**(图像不变);每个语义改动都要在界面上**真的选中**再读回设置值(`cp2-tools/settings.py`) |
| 25 | 拨盘一次拨多格,落点不对或没动 | 多格 detent 的输入被固件合并/丢弃 | 一格一个输入,等帧序号停稳再发下一个(`om.Client.steps()`) |
| 26 | 盲发按键落错页面(拍到的是别的界面) | 菜单记忆光标位置;SCP 会自动关闭;连续两次 MENU 第二次被吞;SCP 上按 MENU 进菜单而不是回拍摄屏 | **状态驱动**:每个输入后读 `/api/status` 里的 `state_after`,不对就停(`cp2-tools/drv.py`、`scp_cycle.py`) |
| 27 | play 实例上电后探针/监视点全没了(`probes: 0`) | 上电/重启 = 新会话,调试器重新挂载,断点、监视点、探针、trace 全清空 | 开机阶段在 play 实例上抓不到。要么用不带服务器的会话在 boot 前挂(`cp2-tools/playwatch.mjs`),要么改走静态分析 |
| 28 | 监视点挂上了却零命中,而内存明明有内容 | 固件经模拟器接管的 `memcpy` 等函数写入时不走 CPU 监视点;另外 `Debugger.watchLog()` 直接返回数组(不是 `{entries}`),命中地址在 `hit` 字段不是 `addr`(**2026-11-27 更正:零命中的真正原因多半是监视点范围写错了,见 #37**;实测条目形如 `{id, addr, size, dir, pc}`,访问地址在 `addr`) | 别把"没有命中"当成"没被写";用 `read` 直接读内存对比文件 |
| 29 | Git Bash 里 `wsl … bash -lc 'export PATH=…:$PATH'` 报 "not a valid identifier" | Windows 的 PATH 里有带空格的目录,被 word splitting 拆开 | `export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"`(加引号) |
| 30 | 给 `wsl` 传 `/mnt/c/...` 路径,变成了 `D:/1 Soft/Git/mnt/c/...` | Git Bash 的 MSYS 路径转换 | 命令前加 `MSYS_NO_PATHCONV=1`;含冒号/加号的参数(如 `key:menu+dial:-1`)也会被改写,用引号并换成其它分隔符 |
| 31 | `probe`/`hits` 给的 pc(如 `0x503c680c`)换算后反汇编出完全不相干的代码 | 那是 om-emu 的"反汇编记法" = **运行时地址 − 0x10021000**(不是 −0x10000000);`watch`/`watchLog` 给的才是运行时地址 | hits 的 pc 一律加 `0x10021000` 再去反汇编;用一次 exec trace 核对 |
| 32 | 只按 4 字节对齐去搜表,漏掉了设置组记录 | 组记录是 **34 字节一条、2 字节对齐**(E146 组 111 在 `0x605a50b6`,u16×17,以 3200 结尾) | 搜 u16 模式,允许任意偶数偏移;`cp2-tools/fw_grp.py` 已按此解码组与记录 |
| 33 | 想用字节模式(如 `mov imm8,d0` = `0x80`+reg)在全镜像里找"返回某枚举值的函数",结果被数据淹没(2700+ 个窗口) | 两个字节的模式在 33MB 镜像里到处都是 | 改用动态手段(对设置存储下 `watch`、exec trace 过滤)或从已知引用点顺藤摸瓜;字节模式只适合 ≥6 字节的独特序列 |
| 34 | 在 E147(OM-3)实例上用 `cp2-tools/keys.py goto:pm`,停在了超级控制面板 | 那个脚本按 E146 的状态名 `ID_ST_DIRECT_PICTUREMODE_ART` 写的;E147 的照片模式画面叫 **`SS_MENU_LV/ID_ST_MENU_DIRECT`**,从取景状态按 DOWN 进入,OK 会关闭画面 | 导航脚本要先按型号确认状态名;OM-3 项目有现成驾驭脚本 `caduceus-om3/tools/emulator/session_ed1.mjs` |
| 35 | 用后台任务执行 `wsl -u root -- bash -lc '...(含引号和 $PATH)...'` 报 `unexpected EOF while looking for matching '`;改用 `wsl -- bash /mnt/c/.../x.sh` 又报找不到文件(坑 #30) | 引号经过 Git Bash → wsl → bash 三层被拆坏;脚本路径被 MSYS 改写 | 把命令写进 `.sh` 脚本文件(去掉 CRLF),再 `MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/.../x.sh`;例:`cp2-tools/wsl_e147_start.sh` |
| 36 | 两个模拟器实例(和中继)没人在操作时"干净停止"了,日志末尾是 `play: stopped; session log …`;内核没有 OOM 记录 | 它们是作为某个 ZCode 会话的后台任务启动的;那个会话关闭或被打断(限额暂停)时后台任务被清理,WSL 里的进程随之结束(与坑 #5 是同一种机制)。发生过两次(2026-11-26 20:01、限额暂停之后),第二次时没有任何别的任务在跑 | **实例活不过会话**。新会话开始时按重启手册 0d 把 8903、8905 和中继各放进一个常驻后台任务;不要把只存在于实例里的状态当成交接内容 |
| 37 | 无服务器会话里用 `Debugger.watch()` 挂监视点,日志里却是十万条地址 0x0、0x1b4 之类的命中(或者零命中) | `Debugger.watch(list)` 的条目要写 **`lo` / `hi`**(或 `lo` + `len`);写成 `addr` / `len` 时 `lo` 取成 undefined → 0,**静默地变成监视地址 0…len**。`cp2-tools/playwatch.mjs` 就是这种写法,坑 #28 的旧解释多半是它造成的 | 条目写 `{id, lo, hi, kind, action}`;`stage0-tools/bootwatch.mjs` 是改好的版本。带服务器的实例走 `/api/debug` 的 `watch` 操作没这个问题(它接受 `addr`/`len`) |
| 38 | 把 om-emu 报的地址(sections 规则、`call` 应答里的 `fn`、探针 pc)加 `0x10021000` 或 `0x10021020` 换算,结果落进指令中间 | 两套记法并存:`call` 应答和 ports/facts 表里的 "disassembly notation" = **运行时地址 − `0x10021020`**(= 文件偏移 + `0x50000000`);坑 #31 说探针 / hits 的 pc 是 − `0x10021000`(本阶段没有复核) | 换算后先看反汇编是不是一个函数头,不对就试另一个偏移。例:E146 段加载器记法 `0x50024f36` → 运行时 `0x60045f56` |
| 39 | GNU as(mn10300)汇编 `call 0x602e1db1,[],4`,位移字段里出现的是绝对地址本身;objdump 显示成 `call c0bdf18e` | 字面量(和 `.set` 常量)不被当成需要重定位的符号,gas 直接把数值放进位移字段 | **call / jmp 的目标写成链接脚本里定义的符号**(`query1 = 0x602e1db1;`),由链接器重定位。数据访问(`mov (W),d1`、`mov S,a0`、`.word S`)用符号没问题。回归测试 `stage0-tools/tc_smoke3.sh`,应输出 `IDENTICAL` |
| 40 | 反汇编读出"另一个函数":在 `0x603e6402` 看到 `clr d0; clr d1; exthu d0 …` 以为是函数头;objdump 把 `f1 d5` 印成 `mov a1,d1` | 从指令中间开始反汇编(真正的函数头在 `0x603e63fb`)。F1 前缀的移动指令操作数被印反了(`mov aX,dY` 实际是 `dY = aX`);不加 `--insn-width=16` 时一条指令拆成多行 | 起点用调用目标或已知指令边界;方向以 `om-emu/docs/mn10300-isa-spec.md` 的表为准;objdump 一律加 `--insn-width=16` |
| 41 | 手工加 call 的位移,算出的目标与 objdump 差 7 字节 | 固件里 call 和分支的位移都相对**指令自身地址**(call32 也是 +0,不是 +7) | 相信 objdump 的目标地址;用 `0x608fd3dd: dd d4 49 9e ff → 0x602e1db1` 这个已知例子自检 |
| 42 | 按"设置号"扫代码(`mov 902,dX`、`(902,a0)` 之类),命中上千条噪声 | 885–1100 里很多数同时是结构体偏移、栈位移、普通常量;`FA 80–BF` 是栈相对 / 绝对地址 / 立即数形式,不是 An 的位移 | 精确办法:枚举 getter 的调用点、看它前面装入 d0 的号(`stage0-tools/reads.py`);或者动态(断点 + 读寄存器 / 读栈) |
| 43 | 自己写的工具一 import numpy 就报 `module 'dis' has no attribute 'COMPILER_FLAG_NAMES'` | 工具目录里有 `dis.py`、`tokenize.py`,把标准库同名模块遮住了 | 工具名加前缀(`fwdis.py`、`fwtokenize.py`) |
| 44 | 在 OM-3(E147)实例上找不到照片模式瓦片页;在 `ID_ST_MENU_DIRECT` 上拨副拨盘直接退回拍摄屏 | OM-3 开机停在菜单的 Picture Mode 行,**按一次 OK** 进瓦片页(`0x0418`,与 E146 同名)。照片模式拨盘只在创意拨盘当前族内循环(COLOR 族:54 → 55 → 56 → 64 → 54;`sub -1` 是 54 → 55) | 新实例直接 OK;换族用 `{"type":"switch","id":"creative_dial","value":N}`(0 MONO、1 COLOR、2 标准模式、3 ART、4 CRT) |
| 45 | 想知道"刷回原版固件后,NVRAM 里留着非原版值会怎样",而 `--nvram off` 的实例每次都是空白相机 | 测不了持久化 | `play.mjs --nvram FILE` 把设置存进指定文件:cp2 构建用它启动 → 在界面上选新模式 → 关机(固件自己保存);原版固件用**同一个文件**启动。脚本 `stage0-tools/q5_step1.py`、`q5_step2.py`。2026-11-27 的结论:原版读到 54 显示为 63(ART 16),拨盘一格即恢复 |
| 46 | `setting` 读到 54,以为存进去的就是 54;在 E146 上找 `903`、`989` | getter 返回的是**界面值**(经描述符的值表映射);OM-3 的 Color Profile 1 原始值是 11。设置号两个机体完全不同(E146 是 902 / 967 …) | 用固件自己的名字表对照(`stage0-tools/names-e146.tsv`、`names-e147.tsv`) |
| 47 | E14P 机型的实例上用 `call` 调固件函数,报 `call-site frames []: give frame [mask, size]` | 这个自定义机型没有算出调用帧 | 显式给 `frame=(mask, size)`,照固件自己的调用点写(getter 是 `(0,4)`) |
| 48 | 两个实例在跑时,又在 WSL 里跑整镜像 objdump / 生成指令表 | 内存一度只剩 70 MB。那一次实例停止更可能是 #36 造成的,但没有必要冒险 | 这类重负载任务在没有实例时跑。产物(WSL `/root/s0/*.tbl`)已经生成;`/tmp` 被清后用 `stage0-tools/s0_link.sh` 重新链接 |
| 49 | WSL 里的 `/tmp/s0pub/*.tbl`(给 Windows 侧工具用的指令表链接)不见了 | **WSL 的 `/tmp` 不持久**:虚拟机重启会清空,运行中也可能被清。工具于是报 `FileNotFoundError` | 链接改放到 `/srv/s0`(`stage0-tools/s0_link.sh` 两处都建),`fwidx.py` 指向 `wsl.localhost` 下的 `Ubuntu/srv/s0`。原始指令表在 `/root/s0/*.tbl` |
| 50 | 自己写无服务器会话报 `UI_IN record count: 0x5014cd1e starts with 1a, not mov imm8,d3` | 没设机型,会话按别的机型的地址表去读 | 设 `OM_EMU_MODEL=E14P`(和 `OM_FW_DIR`);headless 会话另占约 1 GB,最多再开一个实例 |
| 51 | 从代码钩子里写 `900`/`966`/`902`/`967` 之后,有效设置被重置、记账值落后一格(级联) | 这些设置的变化会**再通知“设置变化 → 刷新”**,刷新重入后与当前状态打架(推断,未完全查清) | 阶段 1 的构建 B 因此未完成(见计划 12.5)。要从钩子里写这类被监听的设置,先做“只写一个”的最小实验并用断点数刷新次数 |
| 52 | E147(OM-3)实例上拨副拨盘换不了照片模式族 | 照片模式拨盘只在创意拨盘当前族内循环(COLOR 族 54→55→56→64→54) | 换族用 `{"type":"switch","id":"creative_dial","value":N}`(0 MONO、1 COLOR、2 标准、3 ART、4 CRT) |
| 53 | 验证脚本把 `0x603f6931` 当成钩子的 call 地址 | 那是它前面的 `mov d2,d0`;call 在 `0x603f6932`(7 字节) | 从指令表取 call 指令自身的地址(`fwidx.py callers` 或反汇编) |
| 54 | 把照片模式记录的 `{值,0,0,0}` 改成 `{5,1,0,0}`(与原版 Monochrome 完全相同)后,界面上选那个瓦片**没反应**(界面值不变) | 页面按记录内容判定“已经是该模式”,不再触发刷新 | 要让新瓦片保留身份,记录必须与原版那一行的记录**有区别**;真正的身份要靠界面钩子(阶段 2) |
| 55 | 以为照片模式记录的后三个字是空闲格,拿它们放标记 | 组 111 是 `[111,111,1710,361,902,967,…]`,记录第 k 字写入 **id[k+1]**:`word1 → 1710 (MODE_FILTER)`、`word2 → 361 (MODE_ART_EFFECT_TYPE)`、`word3 → 902`——都会改图像或触发模式逻辑 | **记录只有第一个字(照片模式原始值)可以自由用**;需要额外标记就用 RAM 或另找设置,不要借这三格 |
| 56 | 选了把照片模式原始值设成 **12**(OM-3 的 Monochrome Creator)的模式后,相机**预览卡死**;按快门死机;重启也进不去系统 | 图像引擎收到它不认识的原始模式 12,**挂死**;这个值还会存进 NVRAM,于是重启也带着它 | **绝对不要**把引擎不认识的原始模式值写进 111(真机上 12 已证实会挂)。恢复办法(实测有效):刷**另一个机型**的原版固件(OM-1/E143)让设置复位,再刷回目标固件。任何新的原始模式值只能先在模拟器里确认引擎参数、并且只在与已知值同族的前提下试 |
| 57 | 原始值 5(E146 自己的 Monotone)能出黑白,但**没有颗粒、没有滤镜/着色** | `974`(颗粒)、`130/131`(单色滤镜/着色)只在 MONOCHROME_CREATOR 的色调路径里被用;Monotone 路径不用它们 | 要完整单色功能,需要引擎进 MONOCHROME_CREATOR 色调;这要靠“引擎认识的原始模式 → 色调类型”那条映射,先静态查清再用,不要再拿真机试原始值 |
| 58 | 把记账写成“值相同就不写”(幂等)之后,刷新仍然被重入 67 次以上,照片模式跑到 63 | 写 `900`/`966`(族记忆)会触发**模式变更**逻辑、它又改回 111,和钩子形成环;不是写入频率的问题 | **不要从刷新钩子里写 `896/900/902/966/967` 这一类“会被模式逻辑消费”的设置**。构建 B、E 因此放弃(见计划 §12.8),主块移到 `out-fs1/risky-not-to-flash/` |
| 59 | 单色 Profile 的颗粒(974)写进去、读回也对,但画面没有颗粒 | **E146 没有颗粒这个图像功能**:`974` 没有任何代码通过设置访问器去读(只在设置管理/调试代码里出现)。E146 只有 ART 里的 Grainy Film 滤镜,那是另一条路径 | 颗粒属于“机身能力边界”,不是接线问题。同类边界还有 MONOCHROME_CREATOR 色调路径(见 #57)|
| 60 | 在 `0x60b7c5fa` 这类地址上设 `break`,日志里一次都不停,但同一地址的 `probe` 每拨一格都命中 | 调试 API 的 `break` / `probe` 的 `pcs` 收的是 **om-emu 反汇编记法**(运行时 − `0x10021020`,与 `probe` 应答里的 `pc` 字段一致);直接给运行时地址会被静默接受、下在别处 | `break` 用 `hex(addr - 0x10021020)`;`probe` 用运行时地址(它会自己换)。应答里 `pcs[].runtime` 可用来核对 |
| 61 | `probe` 带 `stack` 条目,命中的 `stack` 却是空数组 | `stack` 的格式是 **`[[pc, words], ...]`**,且 `pc` 必须同时出现在 `pcs` 里;命中记录里的栈按 `rec.pc` 查表,而 `rec.pc` 是记法地址,所以常常查不到 | 要调用链就用 `break` + 命中后单独发 `{'op':'stack','words':N}`(stage0-tools/chain.py 的做法) |
| 62 | 往照片模式页的行列表里加一个"没被原版页面用过"的设置号(如 984 层次、909 色区),页面走到那一行时相机报 `NavError: UI_IN group 3: stopped at 0x00008940 … fault=3`,模拟器 phase=error | 行列表里的数字是**行类型键**,不是任意设置号;页面拿它去查行类型/处理函数表,查不到就跳垃圾地址 | 只用原版用过的行 item:`111, 7, 8, 59, 105, 130, 131, 211, 306, 661, 866, 5028`。要新行必须新增行类型(计划 §12.23) |
| 63 | 连 8903 报 403 `token`,但实例明明在跑 | 令牌是**启动时**的 `OM_EMU_PLAY_TOKEN`,不同会话/脚本起的实例不一样(`cp3g8903`、`cp8903`) | `tr " " "
" < /proc/<pid>/environ | grep TOKEN` 读出真实令牌;本项目的启动脚本 `stage0-tools/wsl_cp3g_start.sh` 固定用 `cp8903` |
| 64 | 想进照片模式页,按 MENU 再 OK,结果进了超级控制面板 | 用 `--start menu --tab 1,2,1` 起的实例,**开机后已经在菜单的 Picture Mode 行**;再按 MENU 是"关菜单" | 开机后直接按 OK(不要先按 MENU)。从别处回到该页:MENU 打开菜单(光标记忆通常还在这行)再 OK |
| 65 | 以为行的设置号来自访问桩或一张映射表,改了桩/表却没有效果 | 设置号在**进入行编辑函数 `0x60b7c5fa` 之前**就由页面按(行类型, 当前模式)解析好了(`d0`),桩只负责写;族号(127/128 等)也是这一步选出来的 | 要改写的目标就在 `0x60b7c5fa` 入口按 `902`/`967` 换 `d0`(计划 §12.23.5);不要在桩上做 |
| 66 | 手工把 objdump 印的十进制立即数换算成十六进制,算错了表基址(把 `1632631336` 当成 `0x614FF838`),据此 dump 出的"表"全是巧合 | 心算 32 位十六进制 | 表基址、函数地址一律让脚本换算并打印(`'%x' % v`),不要手算 |
| 67 | 以为 objdump 印的 `add 1632631336,a0` 是别的指令 | `fc d0–d3 imm32` 就是 **ADD imm32,An**(ISA 文档"ADD imm32,An"),不是取内存 | 以 `om-emu/docs/mn10300-isa-spec.md` 的操作码表为准 |
| 68 | 用 `break` 下断后循环 `cont`,一次都不返回 `stop: 'break'`,以为断点没命中 | 下断后第一次 `cont` 先返回 `stop: 'halt'`(空闲态的停),**必须 `resume` 后再继续 `cont`**;有的脚本只 `cont` 不 `resume` | 循环里:`stop != 'break'` 且 `state == 'halted'` → `resume`,再 `cont`(stage0-tools/chain.py 的写法) |
| 69 | 内存写监视点报的 pc 是一条 `beq`,而那条指令不写内存 | 这次写入来自被模拟器接管的辅助函数(memcpy 一类),pc 不可靠;CPU 的 store 指令(如 `0x611a2788`)报的 pc 是准的 | 监视点用来"有没有写、写了什么值";要知道谁写,改用执行跟踪或对候选指令下断 |
| 70 | 用调试 `call` 直接写 111 来切模式,然后读到"原版模式的有效值还停在 Profile 的值",以为还原逻辑坏了 | 直接写不驱动界面的刷新链,有效值是陈旧的 | 判断"离开 Profile 后是否还原"**必须用真实拨盘**切模式;一次刷新就会同步 |
| 71 | 给设置库的写后回调下钩子,第一次写成"没有属性记录就按原样跳过",结果对目标设置完全不起作用 | 目标设置(903–908、968–973、978–983)**根本没有属性记录**(a3 = 0),原版代码在这种情况下直接跳到后面 | 钩子要在 a3 = 0 的分支也接上自己的判断(`post_write` 的 `beq pw_check`) |
| 72 | 用 bash heredoc 生成含 `b'Ü'`、`'
'` 的 Python 源码,写出来的文件里出现 `b'Ü'`、字符串里直接换行,语法错误 | 三层引号把反斜杠吃掉 | 生成代码时用 `bytes([0xDC])`、`chr(10)`;或者用编辑工具直接改文件 |
| 73 | 为了找一条调用链,执行跟踪范围给到整个 GUI 段(19 MB 地址),单次按键的跟踪文件 290 MB、110 万行 | 范围越大,行数越多 | 先用页面模块的范围(`0x61180000–0x611e0000`,约 3000 行);必须大范围时用流式脚本逐行读,不要 `readlines()` |
| 74 | 给页面新加的行能编辑了,但拨盘方向和原版行相反 | 行控件按设置库给的"取值列表"一步步走;原版族号(118、117、126–129…)拿到的是允许值表**倒序**,其他设置号拿到**原序**。同一个拨盘方向、列表顺序相反,步进就相反 | 把这些设置号的允许值表**就地倒序**(纯数据;先断言这张表没有别的设置在用、描述符没有值表)。存取按原始值,不受影响(计划 §12.28) |
| 75 | 对比两条执行跟踪找"方向在哪决定的",两次对的根本不是同一行,白追了很久 | 照片模式页的光标是**循环**的,UP×8 不保证到顶;每次进页面光标位置也不一样 | 定位一行要看效果:拨一格,看**哪个设置号**被写(`rowmap.py`),不要数按键 |
| 76 | 对行记录 +108 指向的取值列表挂写监视点,想抓"谁写的、什么顺序",结果 35 次写入全是别的对象 | 那块缓冲区**每次行刷新都重新分配**,光标一动旧地址就被复用 | 要看列表内容,在行刷新(`0x611a2780`)刚跑完时立刻读;写入者改用别的办法找 |
| 77 | 以为 `0x603e8090`(131 条 × 34 B、首字是号的线性查找)是"属性记录表",准备往里加 18 条 | 它是另一种记录(键全是 0、里面混着指针和字符串),给任何设置号都返回 0 | **先用调试 `call` 拿已知设置号试一下**(`d.call(fn, d0=127, frame=(0xC,8))`),返回 0 就不要在它上面建东西 |
| 78 | 模拟器报 `stopped at 0x0202200e … fault=2`,日志尾巴里又有 `vsc ERROR PLANC_UNOBSERVED`,就写成"模拟器拒绝合成 c3d 图层" | `stopped at … fault=N` 是**CPU 自己出错**(跳到了非法地址);`vsc ERROR` 只是 stderr 的尾巴,不一定是停机原因。那个地址 `0x0202200e` 根本不是指针,是一个 UI 事件码 | 先看 fault 码和那个地址像不像代码;像事件码/小整数的,是"把事件码当返回地址弹出来了",去查栈 |
| 79 | 断点脚本跑完后再跑别的脚本,导航全乱:状态一直是 `PHASE debug None` | 脚本命中断点上限后直接退出,既没 `resume` 也没关调试会话,播放器阶段停在 `debug` | 每个断点脚本结尾:`break pcs=[]`、`resume`、`detach`(`wbp.py` / `wdump.py` / `wstep.py` 已经这样写) |
| 80 | 断点停点打印的 pc 和下断点的地址对不上 | `break` 收的是**记法地址**(运行地址 − 0x10021020),`cont` 返回的 `regs.pc` 已经是运行地址 | 下断点时减一次,打印时不要再加 |
| 81 | 固件跑飞后以为执行跟踪丢了 | 跟踪文件是**边跑边写**的,会话关了文件还在(WSL `/tmp/p0/exec.jsonl`) | 跑飞后直接 `wsl cat` 读回,看最后几条指令(`wtrace2.py`) |
| 82 | 用调试写入器改了模式再按键,以为页面会像"进页"那样重建 | 写入器不驱动界面刷新链;按键只触发行刷新 | 要看建页路径,先把断点挂好,再真的退出页面重新进(`wbp.py` / `wstep.py` 的 `enter` 动作) |
| 83 | 给 Color Profile 页塞了 15 行,模拟器里能开、能循环,就以为都显示出来了 | 页面**一页 5 行、只有两页**;第 11 项起光标在走、画面不变 | 行列表最多 10 项(含照片模式行)。判断方法:取模拟器画面按行文字带做签名(`framerows2.py`),同时读行对象的序号 |
| 84 | 全主块窗口的执行跟踪,一次按键就是几百万条 | 窗口开到整块 | 尽量只开 GUI 段;用完就删(`stage2-out/traceW*.jsonl` 每个几百 MB) |
| 85 | 后台又起了一个实例,以为换成功了 | 启动脚本发现端口有人应答就**直接退出**,旧实例还在 | 换构建前先 `TaskStop` 旧实例,再启动,并看启动日志第一行 |
| 86 | 想从栈偏移取调用者传进来的指针对象,推了半天调用约定 | `call f,[d2,d3,a2],N` 把调用者当时的寄存器当栈参数,`ret [..],N` 再弹回来;偏移随函数而变 | 在**调用桩**里取寄存器(那里 a0 / a2 就是画面、行对象),别算栈偏移 |
| 87 | 在 0x6246cf10 之类的地址上转储,想找"当前行对象",四次停点内容一模一样 | 那是堆上另一个对象;行对象要从画面取:`*(画面 + 72)`,序号在行对象 `+0x5e`(高半字),行数在 `+0x5c` | 先看选择器代码怎么取(`0x611b36a9`:`mov 72,a3; add d2,a3`),再顺着指针转储 |
| 88 | 新写的桩里 `mov a1,d2` 以为是把 d2 存进 a1,结果 `*(画面+72)` 读到哈希表里,`movhu (0x5e,a1)` 取飞(fault=3),连查四轮 | binutils 的 mn10300 汇编是 **“源,目的”**:`mov a1,d2` 是 a1 → d2。原版桩的 `mov d2,a0` 也是“a0 ← d2” | 写完汇编先对照反汇编清单逐条核对方向;要 a1 = d2 就写 `mov d2,a1` |
| 89 | `mov a1,(4,sp)` 被汇编成 `47 04`,运行时把 d3 写进了别的对象,栈槽里是垃圾 | 没有 `mov An,(d8,sp)` 这种指令,0x47 是 `mov d3,(d8,a1)`;`movm [d2,a1],(sp)` 这种列表 gas 也不收 | 地址寄存器先 `mov An,Dn`,再 `mov Dn,(d8,sp)` |
| 90 | 两行方案(同一个 item 用两次,靠光标序号区分设置)数值改对了,以为成了;看画面才发现两行显示的是**别的设置**的值 | 原版行控件显示的数字和底部滑条是**按 item** 取设置的,不认行;拨盘改值才走按行的解析桩。进页、画行时解析桩一次都不被调 | 同一个 item 只能用一次,除非另做显示钩子;**每次改完界面都截一张图看**(Read 能直接看 PNG) |
| 91 | “把色区值挂到某一行”选了 item 131,以为它是数字行 | item 131 是 Monochrome Color 的**命名字母滑条**(G/P/B/S/N);item 7 / 8 才是 “±n” 数字行 | 选行类型前先把那一行高亮时底部滑条截下来看 |
| 92 | 扫内存找某个设置号,范围一大就 “0 hits” | 起始地址没映射,`read` 返回错误字典,脚本第一块就 `break` 了 | 读失败就 `continue`,别停;先用一个一定存在的值(如 111 的当前值)验证扫描器 |
| 93 | 换构建时 `TaskStop` 旧实例后立刻启动新实例,新实例没起来(端口还被占) | 旧进程退出要几秒,启动脚本发现端口有人应答就直接退 | `TaskStop` 之后等 3–4 秒再启动,并看启动日志第一行是不是 “starting 8903” |
| 94 | 改完汇编只看构建脚本的审计(“字节只在空洞和立即数里”)就上模拟器,取飞了才回头读清单 | 审计只管改了哪些字节,不管新代码对不对 | 每次汇编后把 `.dis.txt` 的前十几条读一遍,核对寄存器方向和栈偏移 |
| 95 | 在 Profile 页上用原版入口启动 c3d 色轮(W9 类型 2、W10 类型 0),模拟器里启动序列完整、原版模式行行为与 H3 一致,就给了真机 | 模拟器不跑 c3d:启动命令发出去就返回;真机上**色轮图层由页面版面决定上不上屏**(Profile 页没这块,什么都不显示),而没有配对结束的启动会把绘制模块留在半启动状态(经典色轮页迟钝、花屏,按键被吞) | 涉及 c3d / GPU 的改动,模拟器“通过”只说明调用序列对,不说明画面和对其它页的影响;每个启动都要有配对的结束,并且先想清楚图层由谁上屏 |

## 重启手册(电脑/会话重启后)

> **内存上限**:WSL 只有 4GB(坑 #20),**同时最多 2 个实例**。下面 3 个实例别一起开:
> 做色轮移植时用"8903(新构建)+ 8904(原版对照)"这一对;要对照 OM-3 原版行为时改用"8903 + 8905(E147 参考)"并关掉 8904;做焦点合成时才用 8901 + 8902。

```bash
# 0) 进入 WSL(所有操作以 root)
wsl -u root

# 0b) 色轮移植这一对(2026-11-26 起的约定):8903 = 新构建,8904 = 原版对照,都停在菜单的 Picture Mode 行
#     浏览器: http://127.0.0.1:18903/?t=cp8903   /   http://127.0.0.1:18904/?t=base8904
cd /root/om-emu
export PATH="/root/node-v26.11.1-linux-x64/bin:$PATH"
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=cp8903 \
  node emu/bin/play.mjs --port 8903 --main /root/fw/e14p-cp2-main.bin --start menu --tab 1,2,1 \
  --debug-api --x-mutant no-host-check --nvram off > /tmp/play-cp2.log 2>&1 &
OM_FW_DIR=/root/fw OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=base8904 \
  node emu/bin/play.mjs --port 8904 --start menu --tab 1,2,1 --debug-api --x-mutant no-host-check \
  --nvram off > /tmp/play-base.log 2>&1 &
grep "play: http\|patch audit" /tmp/play-cp2.log /tmp/play-base.log

# 0c) OM-3(E147)活体参考实例(2026-11-26 起):端口 8905,调试令牌 e147,浏览器 http://127.0.0.1:18905/?t=e147
#     (中继 18905→8905 已常驻)。固件已解包在 /root/om-emu/unpacked/E147/。它与 8903 同开就到了 2 个实例的上限。
MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/cp2-tools/wsl_e147_start.sh &

# 0d) 实例和中继活不过会话(坑 #36)。新会话里把下面三样各放进一个常驻后台任务(run_in_background),一个任务一样:
#     8903(cp2 构建):      MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/wsl_cp2_start.sh
#     8905(OM-3 参考):     MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/cp2-tools/wsl_e147_start.sh
#     浏览器中继 18903/18905: MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/wsl_relay.sh
#     起来后 curl http://127.0.0.1:18903/?t=cp8903 应返回 200。指令表的链接(WSL 的 /tmp 被清后):
#     MSYS_NO_PATHCONV=1 wsl -u root -- bash /mnt/c/Users/Administrator/Desktop/OMS/stage0-tools/s0_link.sh

# 1) 常驻任务 A:E146 的两个实例(注意 cd 后用分号!)
cd /root/om-emu
export PATH=/root/node-v26.11.1-linux-x64/bin:$PATH
OM_FW_DIR=/root/fw OM_EMU_MODEL=E146 OM_EMU_PLAY_TOKEN=stock8901 \
  node emu/bin/play.mjs --port 8901 --debug-api --x-mutant no-host-check > /tmp/play-stock.log 2>&1 &
OM_FW_DIR=/root/fw OM_EMU_MODEL=E146 OM_EMU_PLAY_TOKEN=fs8902 \
  node emu/bin/play.mjs --port 8902 --main /root/fw/main-patched.bin --debug-api --x-mutant no-host-check > /tmp/play-patched.log 2>&1 &
sleep 15 && grep "play: http" /tmp/play-stock.log /tmp/play-patched.log

# 1b) 常驻任务 A2:E14P(E143 移植固件;models.mjs/ports.mjs 的机型改造已持久化在 ~/om-emu)
OM_FW_DIR=/root/fw2 OM_EMU_MODEL=E14P OM_EMU_PLAY_TOKEN=e14p8903 \
  node emu/bin/play.mjs --port 8903 --debug-api --x-mutant no-host-check > /tmp/play-e14p.log 2>&1 &
grep "play: http" /tmp/play-e14p.log

# 2) 常驻任务 B:HTTP 头改写中继(脚本在 Windows 侧 OMS 目录,直接跑)
node /mnt/c/Users/Administrator/Desktop/OMS/relay2.mjs > /tmp/relay.log 2>&1 &
cat /tmp/relay.log   # 应看到三条 "header rewrite"

# 3) 验证(Windows 侧浏览器)
#    http://127.0.0.1:18901/?t=stock8901   ← E146 原版
#    http://127.0.0.1:18902/?t=fs8902      ← E146 补丁版
#    http://127.0.0.1:18903/?t=e14p8903    ← E143 移植固件(补丁版)
```

注意:第 1、2 步必须各自放在**常驻后台任务**里(如 ZCode 的 run_in_background),
否则 wsl 调用结束时进程会被清理(坑 #5)。启动后**浏览器页面要刷新**。

## 服务器侧 API 速查(不开页面也能驱动相机)

所有请求带 `-H "X-Token: <token>"`(query 里的 `t` 只对 `/api/frame` 这个 GET 有效):

```bash
U=http://127.0.0.1:8901; T=stock8901        # 补丁实例则 8902 / fs8902
curl -H "X-Token: $T" $U/api/status?after=0     # phase/screen/frame_seq/last
curl -H "X-Token: $T" $U/api/controls           # 全部控件 id(s1/s2/menu/ok/up/...)
curl -H "X-Token: $T" $U/api/frame?after=0 -o f.png   # 当前屏幕 PNG(900×600)
curl -H "X-Token: $T" $U/api/log                # 已处理输入的记录(状态机迁移)
# 按键(注意 down 必须配 up,否则键被按住):
curl -H "X-Token: $T" -X POST -H "Content-Type: application/json" \
  -d '{"type":"key","id":"menu","action":"down"}' $U/api/input
```

- 开机:页面 Power 区 **ON** 按钮(或 POST `{"type":"control","op":"power","value":1}`)。
- 读设置值(需 `--debug-api`;这是数值核对,不用截图):
  `curl -X POST -H "X-Token: $T" -H "Content-Type: application/json" -d '{"op":"setting","setting":111}' $U/api/debug`
  → `{"ok":true,"setting":{"id":111,"value":1,...}}`。`cp2-tools/settings.py` 是它的封装。
- 停掉一个实例:`curl -X POST -H "X-Token: $T" -H "Content-Type: application/json" -d "{}" $U/api/quit`。
- 启动位置:`--start menu --tab <T>,<P>,<R>` 直接停在菜单的某一行(色轮这对比用 `1,2,1` = Picture Mode 行)。
- 键盘快捷键:`M`=MENU、方向键=十字、`Enter`=OK、`Space`=快门、`[`/`]`=主拨盘、
  `,`/`.`=副拨盘、`PgUp`/`PgDn`=模式转盘、`Shift+Enter`=十字键按下。
- 相机状态(S-NVRAM)保存在 `/root/.om-emu/nvram-E146*.json`,重启实例不丢;
  补丁版用自己 sha256 命名的文件,与原版互不污染。
- 空白 SD 卡镜像:`node emu/bin/card.mjs new /root/fw/card.omsd --model E146`。

## 上游 om-emu 特性确认(避免误判)

- README 说 node 26 是认真的:Node 18 下**只有屏幕帧路径**会崩(坑 #1),其余功能全正常,
  容易漏诊。症状签名:`/api/frame` 秒断 + 服务器日志无输出。
- 页面把所有 API 错误静默吞掉(`.catch(() => {})`),**任何服务器端 4xx 都表现为"没反应"**,
  唯一可靠诊断是劫持 fetch 或看服务器日志。
- `--main` / `--patch` 加载修改过的固件时自动做 patch audit,是免费的正确性检查。

## 文件索引

| 文件 | 用途 |
|---|---|
| `FOCUS_STACKING_E143.md` | E143 跨型号移植固件的解锁项目记录(含三文件对照实验) |
| `FOCUS_STACKING_E146.md` | E146 原生固件的解锁项目分析记录与真机测试清单 |
| `FOCUS_STACKING_E146_COLORWHEEL.md` | **色轮移植交接 v2**:根因、全部表、构建、验证记录、给用户的模拟器测试清单、P1/P2 未解问题 |
| `cp_build.py` / `cp_apply.py` / `cp_pack.py` / `e146_pmode_map.py` | 色轮补丁的生成器、应用器+深度校验、打包器、全部地址与代码位点 |
| `out-fs1/E1431900-fs1-cp2.BIN` | 色轮移植 v2 可刷容器(头部不动);旧 v1 生成器与编辑表在 `out-fs1/v1-blank-slots/`(v1 有悬空指针,勿刷) |
| `cp2-tools/` | 调试 API 驱动脚本(状态驱动导航、SCP 循环、读设置、拍照)与固件分析脚本(全表扫描、内部引用、反汇编筛选) |
| `patch_fs1_e143.py` / `patch_fs1_e146.py` | 补丁生成器(改机型只需换常量) |
| `make_e143port_model.py` / `alias_ports_e143.py` / `mknand_e14p.mjs` | E14P 混合机型三件套(跨型号固件进模拟器) |
| `mn103dis.py` | 最小 MN10300 反汇编器(基于 om-emu 解码表) |
| `focus_stacking_e146.mjs` | 判定逻辑自动化测试(原版/补丁对照,E143 移植固件同用) |
| `relay2.mjs` | HTTP 头改写中继(坑 #11 的解) |
| `E146_STAGE0_ADDRESSES.md` | **色轮移植阶段 0 的地址文档**:设置号对照、照片模式刷新机制、OM-3 的参考追踪、画面框架、真机加载范围与可用空洞、回滚模拟、工具链规则、各阶段可行性 |
| `stage0-tools/` | 阶段 0 的分析工具(反汇编 `fwdis.py`、函数索引与形状匹配 `fwidx.py`、断点追踪 `btrace.py`、调用链 `chain.py`、空洞 `caves.py`、启动/中继脚本等)和工具链冒烟测试;输出在 `stage0-out/` |
| `PITFALLS.md` | 本手册 |
| WSL `/root/om-emu` | om-emu 检出(含 unpacked/E146) |
| WSL `/root/fw` | 固件文件与解码块、SD 卡镜像 |
| WSL `/root/mn10300-objdump` | binutils 2.43 编译的 mn10300-elf objdump |
| WSL `/root/node-v26.11.1-linux-x64` | Node 26(模拟器唯一可用版本) |

## 参考实现

- [caduceus-om3 PR #79(fs1,OM-3)](https://github.com/androidfanman/caduceus-om3/pull/79)
  — 判定测试配方与文档结构的来源;
- [emudojo/caduceus E-M1 II focus_stacking](https://github.com/emudojo/caduceus/tree/omdem12-implement-colors-more/patches/omdem1mk2/focus_stacking)
  — E125 的同类补丁(0x60656a4a,c904→cbcb);
- [flatpanda/om-emu](https://github.com/flatpanda/om-emu) — 模拟器、固件锚定值、ISA 实现。

80. **调试 API 的 `break` 现在收运行地址**(2026-12-04,om-emu 12-02 更新之后):`{'op':'break','pcs':[...]}` 传
    运行地址(如 0x603f782f)才命中;老脚本的"记法地址 −0x10021020"不再触发(回显会把它显示成运行地址,更具迷惑性)。
    `probe`(不停断点)两种都记录正常。另外:经 `call`(调试 API 直接调函数)执行时**停止断点不命中**(保护调用不死锁),
    要抓写入路径必须用真实按键/拨盘输入驱动。

81. **同一 raw 的多条"照片模式记录"必须靠 word2 区分**(2026-12-04):行匹配(0x603f7787,type-6)逐行比较只认
    word2(→361);word3(→902)/word4(→967) 的记录写在选择路径上根本不发生(它们只在"套号"链里有意义)。
    原版自己就用 w2 区分 61/62(raw 123 两行)。症状:写 57/58 被折回同 raw 的最后一行(59)。

82. ** scramble 后的字节差数 ≠ 逻辑差数**(2026-12-04):容器体内 16 字节组内置换 + 异或,把一个数从记录的
    w3 挪到 w2 时,逻辑 72 字节在编码后只剩 18 个字节差,且块的 32 位和不变 → 尾校验字也"恰好"不变。
    判断容器差异必须解码后比(0x6053a9b0 那类链表节点同理:key 在 handler 指针后面 4 字节)。

83. **运行时状态绝不能放在 0x60xxxxxx(主块闪存镜像)里**(2026-12-04):模拟器把主块映射为可写 RAM,
    写进去一切正常;真机是 XIP 闪存,普通写被静默丢弃(读回镜像字节)。症状是"模拟器里功能正常、真机上
    永远不生效"而不崩。运行时可写状态必须放真 RAM(如 0xa32e9500;ioexp 调查过的 0xa32e94a0..0xa32ed0c0
    无引用带)。W9 的 0x60310bf4 门闩、Gemini 色轮的 0x6012237x 状态都栽在这里。

84. **不要动段结束字,除非把要加载的内容放在它以内**(2026-12-04):Gemini 把 0x60045f05/0x60045f0d 的
    结束字改小,恰好好让自己的图标落在加载范围外——模拟器默认整块镜像进内存发现不了,真机上那些字节是
    陈旧 RAM。0x60xxxxxx 是"开机从镜像拷贝的 RAM"(不是只读闪存——运行时写 0x6012237x 状态其实是可行的,
    此前 #83 的闪存判定过头了,搬家无害但非必需);段加载器只拷到结束字为止。启动审计
    ("no patched byte where the boot does not load")在第一版 fix3 上当场拦下了同样的错误。

85. **基座模板的段结束字 0x6030d000 / 0x606f7000 是官方值——更正 #84 的归因**(2026-12-07):
    `OM1-2-PORT-VERSION.BIN` = 官方 OM-1 II v1.3 + 160 字节(E147_TO_OM1_PORT_REPORT §1),官方主块
    0x6030d000 之后、0x606f7000 之后本来就是 0xFF;不是 Gemini 改小的。模拟器所称的 "stock"
    (sha d21d4b5c…,版本 1.3-port-fs1)是**另一个第三方移植版**,比官方多 257KB 代码(所以审计报
    13287 处"未加载补丁")。在官方基座上加代码必须扩结束字(fix3-9 真机已证可行:洞穴 0x6030f05b)。

86. **原厂 Color Creator 是双参数模型,不是 12 色区**(2026-12-07,基座实测):内容类型表
    0x61570184(121×56B:{u16 key,u16,u32 fn×13})第 107 项 key=5028 = 原厂 CC 内容,规格条目
    (0x61571f9c)只有**两个视图:615 MODE_COLOR_CREATOR_COLOR、616 MODE_COLOR_CREATOR_VIVID**;
    面板对象 +122 = 光标(0/1),+124/+128 = 两个视图。拨盘只改光标所在视图。
    12 色区 = **MODE_COLOR_CREATOR_2**(909-920 生效,921-956 三套,902 = CC2_SELECT):57 个规格条目里
    **没有任何类型绑定它们**——OM-1 II 固件里 CC2 没有编辑器,是休眠机制。
    推论:raw 9 下 909-920 不会被渲染(fix3/4 的"画面不变"由此解释);**fix6 的"色偏出现、调节跟随"
    是原厂 CC 自己的 615/616 在起作用,不是 12 区值上了画面——当时的"渲染管线打通"是误判**。
    E146 设置名表(块 2,0x0106):stage3-out/e146_names.txt(2226 个;names.mjs + run_names.sh 导出)。

87. **引擎的 CC2 参数块在"创意对象"里,不在设置号里**(2026-12-07):推送站 0x603ddb70 读对象
    +37689(族 raw):==6 → prop 40209;==11 → prop 63153;==12 → prop 63281;随后**逐个**发
    prop 63210:下标 0 = +37719(套号),下标 1..12 = +37694 起的 12 个 u16;raw 9 什么都不发。
    引擎请求打包器 0x60540bc0.. 把 12 区按字节放进请求块 +252..263(族 11)。只写设置号 909-920
    而不填这个对象,引擎拿到 raw 11 时参数块是空的——这是 fix5 冻结最可能的机制(未在真机证实)。

88. **工具坑**(2026-12-07):①按地址区间截反汇编时,地址里"e+纯数字"(如 6002e305)会被 awk 当
    科学计数法比较——先 `addr=a[1] ""` 强制字符串;②WSL 的 /tmp 会随回收丢失,大文件放 /root/dis;
    ③`wsl -- bash -c "…$VAR…"` 的 $ 展开会坏(且 Git Bash 会改写 /root 路径),一律写脚本文件再执行;
    ④模拟器的设置存储是 JS 侧 HLE(没有可在 RAM 监视的单元),观察写入要在写入函数入口
    (服务对象 +4 = 0x60b7c5fa)挂 pc 探针并带栈字取调用者。
