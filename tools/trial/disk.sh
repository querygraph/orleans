#!/bin/bash
# tools/trial/disk.sh FILE.zst DIR: a disk as fast as the Arena's, with FILE on it, at DIR. A runner's own gives 0.4 GB a
# second, the Arena's 1.85, and with a slow disk Orleans would wait for the file and not for memory. This one lies in
# memory, compressed, and each request is answered a millisecond late, by a thread of Linux's, as a disk would.
set -euo pipefail
sudo modprobe zram num_devices=1 && sudo modprobe dm-delay
echo lz4 | sudo tee /sys/block/zram0/comp_algorithm > /dev/null
echo 7G | sudo tee /sys/block/zram0/disksize > /dev/null
sudo dmsetup create slow --table "0 $(sudo blockdev --getsz /dev/zram0) delay /dev/zram0 0 1"
sudo mkfs.ext4 -q -m 0 -T largefile4 -E nodiscard /dev/mapper/slow
sudo mkdir -p "$2" && sudo mount -o noatime /dev/mapper/slow "$2" && sudo chown "$(id -u)" "$2"
zstd -dc "$1" > "$2/mathlib.ndjson"
sync
ls -l "$2/mathlib.ndjson"; df -h "$2" | tail -1
awk '{printf "in memory it takes %.0f MB for %.0f MB\n", $3 / 1e6, $1 / 1e6}' /sys/block/zram0/mm_stat
echo "asked ahead: $(cat /sys/block/$(basename "$(readlink -f /dev/mapper/slow)")/queue/read_ahead_kb) KB"
