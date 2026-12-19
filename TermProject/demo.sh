#!/bin/sh

set -eu

D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT

python3 pysh.py --image "$D/disk.img" <<'EOF'
fsstat
sleep 20 &
jobs
memstat
submit echo scheduled
policy fcfs
schedule
submit echo alpha
submit echo beta
submit echo gamma
pipeline
alias hi=echo hello
hi
fsls /logs
fscat /logs/job2
fscat /etc/aliases
history
fsstat
kill 1
exit
EOF

echo "===== RESTARTING PYSHELL ====="

python3 pysh.py --image "$D/disk.img" <<'EOF'
history
hi
fscat /logs/job2
fsstat
exit
EOF
