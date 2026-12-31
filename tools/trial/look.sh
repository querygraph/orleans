#!/bin/bash
# What a runner is like: its processors, memory and disks, how fast those are read, and what Linux does about huge
# pages. For the choice of how to give Orleans the file at the speed that the Arena's disk has.
set -u
at() { echo; echo "== $*"; }
at machine; uname -r; lscpu | sed -n 1,40p
at memory; free -m; cat /proc/swaps; cat /proc/buddyinfo; grep -H . /sys/kernel/mm/transparent_hugepage/{enabled,defrag} /proc/sys/vm/{min_free_kbytes,watermark_scale_factor,compaction_proactiveness}
at disks; df -hT / /mnt; lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT,ROTA,SCHED; grep ' / \| /mnt ' /proc/mounts; grep -H . /sys/block/*/queue/{read_ahead_kb,max_sectors_kb} 2> /dev/null | grep -v loop
at modules; for m in zram brd null_blk squashfs erofs; do modinfo -n $m 2>&1 | head -1; done
sudo modprobe zram num_devices=1 && ls -l /dev/zram0 && cat /sys/block/zram0/comp_algorithm
forget() { python3 -c 'import os, sys; f = os.open(sys.argv[1], os.O_RDONLY); os.fsync(f); os.posix_fadvise(f, 0, 0, os.POSIX_FADV_DONTNEED)' "$1"; }
for dir in / /mnt; do
    mountpoint -q $dir || continue
    f=$dir/orleans-look
    [ $dir = / ] && f=$HOME/orleans-look
    at "speed of $dir, 4 GB, four at a time"
    sudo touch $f && sudo chown "$USER" $f
    dd if=/dev/urandom bs=1M count=512 of=/dev/shm/part status=none
    for k in 1 2 3 4 5 6 7 8; do cat /dev/shm/part; done > $f; rm /dev/shm/part; sync
    for flag in "iflag=direct" "" "" "iflag=direct"; do
        forget $f
        a=$(cut -d' ' -f1 /proc/uptime)
        for k in 0 1 2 3; do dd if=$f bs=1M skip=$((k * 1024)) count=1024 $flag of=/dev/null status=none & done; wait
        b=$(cut -d' ' -f1 /proc/uptime)
        echo "${flag:-through the page cache}: $(python3 -c "print('%.0f MB/s' % (4096 / ($b - $a)))")"
    done
    rm -f $f
done
at "a read far outside the caches, as a checker's report measures it in the Arena"
gcc -O2 -pthread -o /tmp/far tools/trial/far.c && for k in 1 2 3; do /tmp/far 2700 4; /tmp/far 2700 4 huge; done
grep -E "^thp_fault_alloc|^thp_fault_fallback " /proc/vmstat
