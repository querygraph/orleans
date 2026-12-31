#!/bin/bash
# tools/trial/disk.sh FILE.zst DIR: a disk as fast as the Arena's, with FILE on it, at DIR. A runner's own gives 0.4 GB a
# second, the Arena's 1.85, and with a slow disk Orleans would wait for the file and not for memory. This one lies in
# memory, compressed, and each request is answered a millisecond late, by a thread of Linux's, as a disk would.
set -euo pipefail
sudo modprobe zram && sudo modprobe dm-delay
# A device of its own: some runners use the first one already.
z=zram$(sudo cat /sys/class/zram-control/hot_add)
# COMP=zstd makes it a quarter as fast: then four threads wait for the disk most of the time. COMP=lzo-rle is between the two,
# as the Arena is, where eight threads could take the file twice as fast as it comes.
echo "${COMP:-lz4}" | sudo tee /sys/block/$z/comp_algorithm > /dev/null
echo "the disk packs by: $(sudo cat /sys/block/$z/comp_algorithm)"
echo 7G | sudo tee /sys/block/$z/disksize > /dev/null
sudo dmsetup create slow --table "0 $(sudo blockdev --getsz /dev/$z) delay /dev/$z 0 1"
sudo mkfs.ext4 -q -m 0 -T largefile4 -E nodiscard /dev/mapper/slow
sudo mkdir -p "$2" && sudo mount -o noatime /dev/mapper/slow "$2" && sudo chown "$(id -u)" "$2"
zstd -dc "$1" > "$2/mathlib.ndjson"
sync
ls -l "$2/mathlib.ndjson"; df -h "$2" | tail -1
awk '{printf "in memory it takes %.0f MB for %.0f MB\n", $3 / 1e6, $1 / 1e6}' /sys/block/$z/mm_stat
# How much Linux asks of the disk at a time for whoever reads on without asking ahead: 128 KB unless AHEAD_KB says more.
# At a millisecond a request that is 128 MB a second for each reader, where a disk like the Arena's gives ten times that.
dm=$(basename "$(readlink -f /dev/mapper/slow)")
echo "${AHEAD_KB:-128}" | sudo tee /sys/block/$dm/queue/read_ahead_kb > /dev/null
echo "asked ahead: $(cat /sys/block/$dm/queue/read_ahead_kb) KB"
