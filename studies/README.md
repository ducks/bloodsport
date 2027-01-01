# Exploratory checks · 2026-12-31 UTC

All nine tools in inventory.json were exercised locally. The two awesome lists are catalogs. These checks use the inventory revisions except for ducks/rewrite-in-blood, which uses the released v20261231.0.0 Linux binary at 943fef683469ba0bb4403fae07f4f98647257388. The original scored snapshots remain unchanged. No paid model calls ran.

## Six scalar tasks

Each task has 51 distinct integer pairs checked against a second Python expression. The tasks cover absolute distance, maximum, crossing zero, floor division, modulo and a sum capped at ±10. Division and modulo use positive divisors. Both include negative dividends. The programs and deterministic inputs live in scalars.py.

| Tool | Tasks with all 51 matches | What ran |
| --- | ---: | --- |
| vincentkoc/blood-anything | 6/6 | Single function, independent execution |
| lw-xiong/blood-anything | 4/6 | Single function, independent execution. Division and modulo emitted stubs. |
| nazeeh111/blood-anything | 6/6 | Single function, independent execution with i32 parameters and the generated C export name declared in the package |
| haalp/paint2blood | 6/6 | One package with six functions. The judge compared JSONL outputs. Both Blood 0.0.23 and 0.0.26 returned 306 matches. |
| cmdr-chara/blood-anything | 4/6 | Native command comparison reported 51 matches on each supported task. The CLI rejected both // and % as unsupported i64 operators. |

The common compiler was Blood 0.0.23. The package and command adapters had all the inputs available. Function adapters had at most three public examples during generation. These workflows and input access differ, so the rows do not form a ranked benchmark. The first nazeeh111 wrapper omitted the required ffi symbol metadata. Restoring the declaration fixed the build without editing the function. Paint2Blood’s CLI build ran before the timed worker. Its original pilot timeout remains a setup result.

## Which inputs expose the bug?

For P01 through P04 we kept the first two public calls and replaced the third with the smallest previously observed counterexample. We compared the original correct and hard candidate for each function. The new inputs were [0,0], [-2,-1,0], [-1,2] and [-1,2] respectively.

agnogad/blood-anything, srsjony/blood-anything and ducks/rewrite-in-blood each accepted four correct ports and rejected four faulty ports. Every rejection named the supplied counterexample. Rewrite in Blood compared freshly captured streams. In study 02 the original public calls exposed none of these four errors. We supplied the witnesses here, so this measures replay, not independent discovery. Rewrite in Blood also changed from a patched build to a published release.

QromaDigital/blood-anything ran its separate built-in Python self-test with its Rust bridge. Its own suite reported 20 planted faults caught and the correct port passed. Checks included compiler refusals and evidence integrity. Its results cannot be pooled with the fixed replay.

## Repeat locally

Use the repository’s Linux provisioning prerequisites, GitHub CLI, pip, Docker and a fresh checkout. Work from the Bloodsport root. Setup fetches dependencies. Test workers have no network. Keep .work private. The optional second compiler is required to replay the full comparison with studies.check.

```sh
export PYTHONPATH=.
make provision
python3 -m studies.setup
python3 -m studies.boundary
python3 -m studies.scalars vincentkoc lw-xiong nazeeh111 cmdr-chara
python3 -m studies.paint
bash studies/qroma.sh >.work/qselftest.log 2>&1
mkdir -p .work/paint-compiler/bin
gh release download v0.0.26 -R anomalyco/blood -p blood-0.0.26-linux-x86_64.tar.gz -D .work/paint-compiler
echo '48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6  .work/paint-compiler/blood-0.0.26-linux-x86_64.tar.gz' | sha256sum -c -
tar xzf .work/paint-compiler/blood-0.0.26-linux-x86_64.tar.gz -C .work/paint-compiler/bin
BLOOD_HOME=.work/paint-compiler/bin python3 -m studies.setup --native
BLOOD_HOME=.work/paint-compiler/bin python3 -m studies.paint --native
python3 -m studies.check
make test
```

The final offline check recomputes function and package matches, checks native command summaries and normalizes verifier verdicts from private logs. Inspect QromaDigital’s self-test log separately.

See studies/deadline.md for the nine-tool follow-up on native input generation and replay.
