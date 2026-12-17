#!/bin/bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
leap=$(cd "$1" && pwd)
test "$(git -C "$leap" rev-parse HEAD)" = 13787f2bb5e4cf830e7ff05c189a81c295645022 || { echo "Wrong Leap revision"; exit 1; }
for f in policy.h multi.h prefetch.inc; do test ! -e "$leap/mm/$f"; done
git -C "$leap" apply --check "$here/leap.patch"
git -C "$repo" apply --check "$here/rdma.patch"
git -C "$leap" apply "$here/leap.patch"
cp "$here"/{policy.h,multi.h,prefetch.inc} "$leap/mm/"
git -C "$repo" apply "$here/rdma.patch"
echo "Sources prepared. No kernel installed or storage changed."
