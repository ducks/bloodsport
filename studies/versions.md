# Native discovery in Rewrite in Blood

We maintain both projects. On 2027-01-01 UTC we compared the Linux x86_64 executables from v20261231.0.0 and v20270101.0.0. The generator was frozen at ducks/rewrite-in-blood commit 09f8ebb before we wrote the four tasks in ducks/bloodsport commit 635305f. Two subsequent upstream commits only changed the test adapters for Nix and Ubuntu. The binary digest stayed identical. These tasks were new to the implementation. The same team designed and scored them, so this is an exploratory study.

| Release | Independent discovery | Replay on the new release's inputs | Correct rejected on replay |
| --- | --- | --- | --- |
| v20261231.0.0 | Unsupported | 9/12 | 0/12 |
| v20270101.0.0 | 9/12 | 9/12 | 0/12 |

We provided the inclusive ranges of two integer arguments. The new CLI chose 128 distinct pairs at each seed (17, 42, 912) and ran Python and compiled Blood 0.0.23. Each correct and faulty port received identical inputs for its task and seed. We repeated the executions to capture streams, checked the live mismatch list, and ran both releases' import and verify commands on those same captures. Both agreed on every one of 3,072 comparisons, including 56 mismatches and no false positives. The previous release had no discover command. Giving it the generated inputs measures its ability to recognize differences once exposed.

| Fault | Domain per argument | Faulty trials detected | Example |
| --- | --- | --- | --- |
| Stock rejects a total of 50 | 0 to 80 | 3/3 | [15,35] |
| Opposite signs includes zero products | −40 to 40 | 3/3 | [0,0] |
| Circle excludes its circumference | −12 to 12 | 3/3 | [−4,−3] |
| Booking rejects one valid ordered pair | 1 to 31 | 0/3 | [13,21] was missed |

The booking exception occupies just one of 961 pairs. More seeds or exhaustive enumeration could change the outcome. A repeated seed measures reproducibility. It adds no independent evidence.

## Previously seen deadline task

We ran the same procedure on the earlier public comparison and three known mutants over −16 to 16. Native discovery found 3/3 strict, 3/3 zero and 2/3 seven faults, with 0/3 correct rejections. Seed 912 missed the seven fault. Both replays agreed across 1,536 comparisons. Native discovery could reuse public inputs. The earlier external samplers excluded public examples and the directed policy explicitly included every tie. Keep these experiments separate.

## Reproduce

Start with the Linux prerequisites and provisioning in studies/README.md through studies.setup. From the repository root run

```sh
mkdir -p .work/new/src
file=rewrite-in-blood-20270101.0.0-x86_64-linux.tar.gz
gh release download v20270101.0.0 -R ducks/rewrite-in-blood -p "$file" -D .work/new
echo "339f9bfd0bc44ad54642784e7ec771c76c04ebf5c2bc8c7bf4add4dd02860620  .work/new/$file" | sha256sum -c -
tar xzf ".work/new/$file" -C .work/new/src --strip-components=1 --wildcards '*/rewrite-in-blood'
python3 -m studies.releases
python3 -m studies.revisit
python3 -m studies.audit_versions
cmp studies/versions.json .work/extra/versions/summary.json
cmp studies/revisit.json .work/extra/versions/deadline.json
make test
```

The raw captures stay private. The snapshots preserve all inputs, mismatches and the first reduced witness per run. The independent offline tests recompute the failure sets from the fault predicates. The detection counts exclude all extra calls for reduction, capture and replay.
