# Six ways to fail · 2027-01-01 UTC

We maintain ducks/rewrite-in-blood. This extends the three-seed study in studies/band.md. All nine tools used native generation. The reference accepts a quantity when `0 <= t <= limit`. All candidates agree on the three examples (2, 6), (8, 3) and (−2, 5). Each faulty candidate rejects a subset of valid inputs.

We froze the extension in commit 7581755. The original 108 trials remain in studies/band.json. The 522 additional trials cover three new faults at the original seeds (23, 101, 733) and all seven candidates at seven new seeds (37, 59, 149, 263, 419, 617, 887). Each tool contributes 70 trials to studies/expanded.json. This is one predicate with six mutations. The seeds measure variation across samples of the same fault.

## Which inputs expose the mistakes?

The independent grid check ran Python and each compiled Blood candidate on all 1,089 pairs from −16 through 16. It verified every disagreement against a separate predicate for the fault. The check ran outside scoring and supplied no inputs to the generators.

| Column | Candidate rejects | Disagreements on the grid |
| --- | --- | ---: |
| Control | No additional inputs | 0 |
| Lower | Zero quantity | 17 |
| Upper | Quantity equal to the limit | 17 |
| Single pair | (4, 11) | 1 |
| One | Quantity of one | 16 |
| Limit of 8 | All valid quantities when the limit is eight | 9 |
| Range | Quantities from three through the limit when the limit is at most seven | 15 |

For example, (4, 11) is valid because 0 ≤ 4 ≤ 11. The correct port returns true. The single-pair mutant returns false. A detection means the tool found this disagreement.

## Results

All 90 correct controls passed. Rewrite in Blood and nazeeh111 were the only tools to report the single-pair fault, on seeds 149 and 617 respectively. Both missed it on the other nine seeds. The first three seeds had produced no detections for this fault across any tool.

| Tool | Lower | Upper | Single pair | One | Limit of 8 | Range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| agnogad | 0/10 | 0/10 | 0/10 | 0/10 | 2/10 | 0/10 |
| cmdr-chara | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 |
| ducks/rewrite-in-blood | 10/10 | 10/10 | 1/10 | 9/10 | 8/10 | 10/10 |
| haalp/paint2blood | 10/10 | 10/10 | 0/10 | 9/10 | 6/10 | 10/10 |
| lw-xiong | 10/10 | 10/10 | 0/10 | 10/10 | 0/10 | 0/10 |
| nazeeh111 | 10/10 | 10/10 | 1/10 | 10/10 | 6/10 | 9/10 |
| QromaDigital | 10/10 | 10/10 | 0/10 | 10/10 | 10/10 | 9/10 |
| srsjony | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 |
| vincentkoc | 4/10 | 8/10 | 0/10 | 7/10 | 10/10 | 10/10 |

## Interpretation

Each score counts seeds with a concrete, validated witness inside the shared range. A row stores one reported witness, preferring an in-range pair when multiple pairs are available. Null means no disagreement reported. An out-of-range pair remains in the data and earns no in-range detection. Some tools report only the first failure. The absence of an in-range witness cannot establish that no other valid input was tested.

The tools use the original inventory revisions, apart from Rewrite in Blood v20270101.0.0. We kept the compiler assignments in studies/deadline.md. We requested 128 probes per seed. Actual counts and information available differ. Some tools stop early, generate additional boundary examples, use constants from the program or mutate stdin bytes that the drivers reject. Rewrite in Blood receives integer bounds and launches the reviewed adapters directly. The common seed labels do not ensure identical samples. These counts are descriptive and should not be used as a ranking.

## Reproduce

Provision as in studies/band.md, including the compiler images and released verifier. Keep the committed studies/band.json. Use a fresh .work/extra/expanded directory for new measurements. The runner skips reports already present to support resuming an interrupted job. Keep raw outputs private.

```sh
export PYTHONPATH=.
mkdir -p .work/extra/expanded
python3 -m studies.expand_run ducks agnogad cmdr-chara srsjony haalp
BLOOD_HOME=.work/paint-compiler/bin python3 -m studies.expand_run nazeeh111 lw-xiong
BLOOD_HOME=.work/compiler25/bin python3 -m studies.expand_run vincentkoc
bash studies/qroma.sh expanded > .work/extra/expanded/qroma.out
python3 -m studies.qsearch parse expanded
python3 -c 'from studies import band_grid, expanded; band_grid.run(expanded)'
python3 -m studies.expand_results
cmp studies/expanded.json .work/extra/expanded/summary.json
make test
```
