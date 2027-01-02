# n4.sh LABEL TREE LAST [ENV...]: one copy of the FAX career from W78
L=$1 T=$2 W=$3; shift 3; D=/home/user/lab/n4; mkdir -p $D /tmp/n4; rm -f $D/c.sqlite*; cp /home/user/lab/fax/mfax.w78/runs/*/career.sqlite $D/c.sqlite
R=b0d74ff95389e585e6558548accf3a91; cd $T
env PYTHONPATH=$T/src:$T PYTHONHASHSEED=0 START=100000 SQUASH_GEN2_PROFILE=fast "$@" /home/user/lab/v312/bin/python -W ignore /home/user/squash-tour-beta/tools/gen2_phase2/player_season.py $D/c.sqlite run-$R branch-$R $W /tmp/n4/$L.jsonl > /tmp/n4/$L.out 2>&1; echo "$L rc $?" >> /tmp/n4/res; rm -f $D/c.sqlite*
