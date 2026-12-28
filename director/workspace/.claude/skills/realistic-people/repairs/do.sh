# do.sh MACHINE SCENE stills TIMES : performs afresh, polishes, films stills
gpu run $1 "rm -rf /tmp/w/people/* /tmp/w/film/*; bash work/r2.sh perform $2" 2>&1 | tail -1 | cut -c1-200; python3 work/polish.py $2; sleep 2; gpu run $1 "bash work/r2.sh film $2 stills $3" 2>&1 | tail -1 | cut -c1-300
