#!/bin/bash
# Use the original audited release tree, with just the reviewed compiler policy change.
set -euo pipefail
root=$PWD
dir=.work/bs02/.work/ducks
test ! -e "$dir/src" || { echo "Use a clean bs02 build directory." >&2; exit 1; }
mkdir -p "$dir"
cp -R .work/ducks/src "$dir/"
(cd "$dir/src"; patch -p1 --fuzz=0 --batch --no-backup-if-mismatch -i "$root/verification/compiler.patch")
test -f "$dir/src/src/compiler-images.toml"
grep -q capture_compiler "$dir/src/src/evidence.rs"
cd .work/bs02
CARGO_NET_OFFLINE=true bash "$root/scripts/provision.sh" ducks
