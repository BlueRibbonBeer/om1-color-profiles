import sys, re
data = open('E1439999.blk0.bin', 'rb').read()
# 从已知锚点(0xe0ae02 的 colorTone 标签)扫到表尾,收集 COLORTONE_ 名字
seg = data[0xe0ae00:0xe0c800]
names = []
for m in re.finditer(rb'[\x20-\x7e]{4,}', seg):
    t = m.group().decode('ascii', 'replace').strip()
    if t.startswith('COLORTONE_'):
        names.append(t)
    elif names and not t.startswith('COLORTONE'):
        break  # 表结束
out = []
for idx, n in enumerate(names):
    out.append('%3d  %s' % (idx, n))
sys.stdout.write('\n'.join(out) + '\n')
sys.stdout.write('total: %d\n' % len(names))
