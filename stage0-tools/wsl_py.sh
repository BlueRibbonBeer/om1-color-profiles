#!/bin/bash
# which python / numpy does WSL have; how big are the dumps
python3 --version; python3 -I -c "import numpy; print('wsl numpy', numpy.__version__)" 2>&1 | tail -1
ls -la /root/s0/
head -c 600 /root/s0/dis-e146.txt
