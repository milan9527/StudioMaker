# all corrections of both people in order, always from the originals
set -e
python3 work/fixcollar.py; python3 work/fixskin.py | grep -c tone; python3 work/evenskin.py; python3 work/neckfix.py
