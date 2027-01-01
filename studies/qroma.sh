#!/bin/bash
# Prepare the Python bridge dependencies outside the offline QromaDigital test.
set -euo pipefail
d="$PWD/.work/extra/qroma"
mkdir -p "$d/src"
touch "$d/src/lib.rs"
cat > "$d/Cargo.toml" <<'TOML'
[package]
name = "bridge-deps"
version = "0.1.0"
edition = "2024"
[dependencies]
pyo3 = { version = "0.30", features = ["extension-module", "abi3-py39"] }
serde_json = { version = "1", features = ["preserve_order", "float_roundtrip", "unbounded_depth"] }
mimalloc = { version = "0.1", features = ["local_dynamic_tls"] }
libloading = "0.9"
[workspace]
TOML
if [ "${1:-}" = band ] || [ "${1:-}" = expanded ]; then
  python3 -m studies.qsearch prepare "$1"
  task=( -v "$d/$1:/probe:ro" -e DISCOVERY=true )
elif [ "${1:-}" = discovery ]; then
  python3 -m studies.qsearch prepare
  task=( -v "$d/probe:/probe:ro" -e DISCOVERY=true )
else
  (cd "$d"; cargo vendor vendor > config.toml)
  task=()
fi
timeout 600 docker run "${task[@]}" --rm --pull never --user 65534:65534 --read-only --network none --cap-drop ALL --security-opt=no-new-privileges --cpus 4 --memory 5g --pids-limit 200 --tmpfs /tmp:exec,size=4g -w /tmp -e HOME=/tmp -e PATH=/rust/bin:/blood:/usr/bin -e BLOOD_TOOLCHAIN=local -e BLOOD_OFFLINE=1 -e CARGO_NET_OFFLINE=true -e CARGO_BUILD_JOBS=3 -e CARGO_PROFILE_DEV_DEBUG=0 -v /usr:/usr:ro -v /usr/lib:/lib64:ro -v /usr/lib:/lib:ro -v "$(rustc --print sysroot):/rust:ro" -v "$d/vendor:/vendor:ro" -v "$d/config.toml:/tmpconfig:ro" -v "$PWD/.work/QromaDigital/tool:/tool:ro" -v "$(realpath "${BLOOD_HOME:-../bloodwork/.tools}"):/blood:ro" --entrypoint /usr/bin/bash sha256:6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969 -ec '
    mkdir -p .cargo/registry
    sed "s@directory = \"vendor\"@directory = \"/vendor\"@" /tmpconfig > .cargo/config.toml
    if [ "${DISCOVERY:-}" = true ]; then
        bash /probe/run.sh
    else
        /tool selftest --lang python
    fi
'
