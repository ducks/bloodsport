# Bloodsport

Can an unattended tool port a Python function to Blood and preserve its behavior on new inputs?

We maintain ducks/rewrite-in-blood. We have no affiliation with Anomaly. Read docs/protocol-v1.md for the experimental rules and dist/bloodsport/bs01-20261231/report.md for the first study. This pilot measures behavior on a bounded sample. The runs were locally frozen and have not been independently reproduced.

## Start offline

Use GNU Make and CPython 3.14 on Linux. On NixOS copy only flake.nix and flake.lock into a clean temporary directory and run `nix develop path:/absolute/path/to/that-directory` with flakes enabled and the locked nixpkgs input provisioned first. Keep private run directories outside the Nix source. The judge, generators and exports use only the Python standard library. No contestant, Docker, model, network, npm or Blood installation is needed for these commands.

```sh
make inventory
make fixtures-check
make test
make verify
make replay RUN=bs01-20261231
make case RUN=bs01-20261231 CASE=control-P01-hard
make case RUN=bs01-20261231 CASE=A-P03-lw-xiong
make release
```

With private runs present, replay derives the export again from the journal, original outputs and emitted files and compares every checksum. With only the distributed snapshot, it rechecks the two Python oracles, scores the sanitized call observations, checks the identities and totals, and regenerates the article in memory. Tool-native classifications require the private logs for full replay. Public observations are canonical typed values. Neither mode executes a contestant. A checksum detects drift and cannot authenticate an author or an external timestamp.

The release target packages the validated evidence in dist/bloodsport-bs01-20261231.tar.gz. Keep runs/ and .work/ private. The public bundle includes all seeds and exact cases, public Python functions and authored Blood controls. It excludes entrant code, binaries, arbitrary logs and the site fonts.

## Native run on the pilot host

The tested profile is Manjaro x86_64 with Arch paths, Docker 29, Bubblewrap, util-linux prlimit, user namespaces, Bash, Git, GNU tar, Python 3.14, Node 26, npm, stable Rust with Cargo, GCC and Clang 23. An ordinary Linux distribution with different loader, binary and library locations needs a separately reviewed worker profile. The Nix shell covers offline work. Do not mount the Nix store or home directory wholesale to make workers run.

The trusted compiler directory defaults to ../bloodwork/.tools. BLOOD_HOME can point to a dedicated unpacked Blood 0.0.23 Linux x86_64 release. The archive used in the identity check has SHA-256 22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a. Confirm build 304e45c1 and store ce5d0f30. The local Docker image ID is in worker.py. Its Ubuntu repository digest is sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09.

For a clean checkout, review inventory.json, scripts/setup.py, scripts/provision.sh and the pinned dependencies first. The following explicit provisioning commands use the network. They check out archived commits without Git hooks from those projects, disable npm install scripts and build vendored Cargo dependencies in disposable offline workers.

```sh
docker pull ubuntu@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
make provision
```

Scoring never pulls an image or fetches dependencies. The pinned Ubuntu root is combined with read-only host tool directories. The image alone cannot reproduce those host dependencies. The sandbox relies on the Docker daemon and the Linux kernel. Use a dedicated disposable Linux VM if local policy or host contents require stronger separation.

```sh
make doctor
make smoke
make pilot RUN=bs01-20261231
make report RUN=bs01-20261231
make recheck CASE=control-P01-hard
make recheck CASE=A-P03-vincentkoc INDEX=3
```

The default run ID is reserved for the completed study. On this machine make pilot replays it. For a fresh blind trial choose a new ID, for example `make pilot RUN=bs02-local`. A clean checkout must use a new ID. After interruption, repeat that command with unchanged inputs. Attempt starts and completions stay in runs/RUN/attempts.jsonl. Completed rows are reused. An interrupted row is attempted again. A changed identity stops resume. The compiler and tool binaries are bound by digest. Check the host runtime versions from doctor as well. An isolated worker failure is a missing result. Never substitute an unsandboxed invocation.

The smoke function adds two. `python3 smoke.py --reserve` also probes the paint2blood build when provisioned. Native recheck recompiles a single eligible saved artifact, selects the smallest failing observation or the first public observation by default, and checks one result. INDEX is zero based. Supplied control sources are public. Competitor rechecks require the original private artifact.

## Bloodsport website

```sh
make site RUN=bs01-20261231
make site-test
make preview PORT=8765
```

Open http://127.0.0.1:8765/ . The site is independent of the research archive. Set FONTS to the directory containing the three licensed WOFF2 files listed in site/fonts.sha256. The local default is ../jakegoldsborough.com/static/fonts. For an alternate asset directory set ASSET_BASE=/static/. Browser tests use the sibling Playwright installation and /usr/bin/chromium. Override PLAYWRIGHT with an absolute module path and CHROMIUM with a browser binary. The test server uses port 18765. Screenshots are written under .work/.

With both snapshots absent, make site renders a prelaunch preview with public examples only. To preview another validated translation snapshot use make site RUN=your-run-id. The verification replay is tied to its original snapshot. A failed build preserves the preceding output. The production target requires both studies.

Read CONTRIBUTING.md before changing a cohort or submitting a finding.

## Study 02 · verification replay

The release archive and the Nix installation have different executable hashes. Changing only the ELF interpreter on a disposable copy of the release reproduced the Nix binary byte for byte. The local fix in ../rewrite-in-blood recognizes the two exact labels for schema 1 evidence. It still rejects unknown builds and a change between supported labels on a sealed run.

Campaign bs02-20261231 repeats fixed replay with agnogad and srsjony at their original pins, adding a patched copy of ducks/rewrite-in-blood at 4f1797611dd7b4d86277231b78021c162f2f9b68. It also repeats srsjony discovery. The original snapshot is required and unchanged. The patch in verification/compiler.patch contains only the runtime changes applied to the release. The upstream checkout additionally contains documentation and regression tests. The later upstream fix is separate from the tested build.

```sh
make replay RUN=bs02-20261231
make case RUN=bs02-20261231 CASE=fixed-P01-easy-ducks
make site-test RUN=bs02-20261231
make release RUN=bs02-20261231
```

The local preview includes /runs/bs02-20261231/ . On a clean, provisioned pilot host use `bash scripts/build-verifier.sh` with GNU patch, then `python3 -m verification.replay_adapter` and `make pilot RUN=bs02-20261231` to repeat execution. Existing private completions are reused. Preserve the distributed snapshot separately when reproducing on a second machine. Offline verification without private logs checks identities, all normalized rows, summaries and the report. It cannot verify raw tool output independently.

## License and redistribution

The code, original fixtures, reports and evidence are available under the MIT license in LICENSE. The included compiler patch is based on MIT-licensed ducks/rewrite-in-blood by the same copyright holder. Other projects retain their own licenses. The evidence contains measurements, revision identifiers and short diagnostic categories. It excludes third-party source trees, compiled submissions, credentials and arbitrary worker output.

The supplied artwork, fonts and marks remain subject to their respective rights. The repository and evidence archives contain no font binaries. See docs/audit.md for publication edits and their hashes.

## Deployment

The project home is https://bloodsport.getmoist.dev/ . Edit site/config.toml to change canonical and editorial links. The editorial record remains at https://research.getmoist.dev/research/bloodsport/ .

`make pages` builds the site and dist/pages/project.json using CPython 3.14, GNU Make and the licensed fonts. Keep dist/pages out of Git. The manual Pages workflow checks VAULT_ALARM_WOFF2, ATKINSON_WOFF2 and BERKELEY_MONO_WOFF2 against site/fonts.sha256 and deploys only dist/pages. Configure the custom domain in GitHub Pages with HTTPS enforced.

The research archive keeps the original link map and evidence digests. Legacy HTML pages at https://research.getmoist.dev/bloodsport/ and its subpaths link and immediately redirect to the corresponding root paths here. Keep the original evidence files immutable so historical downloads remain valid.

## Studies 03 and 04 · exploratory discovery

All nine tools were exercised in follow-up experiments. See studies/README.md for scalar and replay checks, studies/deadline.md for native input generation and studies/versions.md for the two Rewrite in Blood releases. The last study includes every generated pair and compares the old and new replay commands against live discovery. These experiments leave the original scored snapshots unchanged.

## Study 05 · all nine native generators

See studies/band.md for the original three-seed experiment and studies/expanded.md for the ten-seed extension, including the full reproduction procedure. The 630 trials cover six faults and one correct control for each tool.
