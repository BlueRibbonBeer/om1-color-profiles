import sys
sys.path.insert(0, '../stage0-tools')
import omdbg
d = omdbg.Dbg(int(sys.argv[1]), sys.argv[2], 'e146')
for sid in (615, 616, 902, 909, 910, 921):
    print(sid, 'value', d.setting(sid))
