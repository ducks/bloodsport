#!/bin/bash
set -euo pipefail
for owner in "$@"; do
  d="$PWD/.work/$owner"
  (cd "$d/src"; cargo vendor --locked ../vendor > ../config.toml)
  options=()
  if [ "$owner" = QromaDigital ]; then
    options=(-e CARGO_PROFILE_DEV_DEBUG=0 -e CARGO_INCREMENTAL=0 -e CARGO_BUILD_JOBS=2)
  fi
  docker run "${options[@]}" --rm --pull never --user 65534:65534 --read-only --network none --cap-drop ALL --security-opt=no-new-privileges --cpus 4 --memory 4g --pids-limit 200 --tmpfs /tmp:exec,size=3g -w /tmp -e HOME=/tmp -e PATH=/rust/bin:/usr/bin -v /usr:/usr:ro -v /usr/lib:/lib64:ro -v /usr/lib:/lib:ro -v "$(rustc --print sysroot):/rust:ro" -v "$d/vendor:/vendor:ro" -v "$d/config.toml:/tmpconfig:ro" -v "$d/src:/src:ro" --entrypoint /usr/bin/bash sha256:6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969 -ec '
    mkdir -p .cargo/registry
    sed "s@../vendor@/vendor@g" /tmpconfig > .cargo/config.toml
    cargo build -j"${CARGO_BUILD_JOBS:-4}" --manifest-path /src/Cargo.toml --target-dir /tmp/target --offline --locked --bins
    if test -f target/debug/blood-anything; then cat target/debug/blood-anything; else cat target/debug/rewrite-in-blood; fi
  ' > "$d/tool"
  chmod 755 "$d/tool"
done
