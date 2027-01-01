# All nine · native discovery

Use the eight inventory builds from the deadline experiment plus ducks/rewrite-in-blood v20270101.0.0. Keep the same compiler assignments. Run every native generator on the Python predicate and four authored Blood candidates in studies/band.py. Request 128 probes with each of three new seeds. Supply the same three passing examples where supported. Give Rewrite in Blood only the ranges −16 through 16. No hints from the fault predicates or external samplers.

Count seeds with a concrete, independently validated mismatch per fault. Record out-of-range witnesses separately. Rejecting the correct control is a false alarm. Report setup failures or missing evidence separately. Do not pool trials into a ranking because generators differ in domains, example access and actual comparison counts.

## Results · 2027-01-01 UTC

We maintain Rewrite in Blood. Every tool generated its own probes for `0 <= t <= limit`. Seeds were 23, 101 and 733. Cells count the seeds with a reported counterexample in [−16,16]². The lower fault rejects zero, the upper fault rejects equality and the interior fault changes only (4,11). All 27 correct controls passed.

| Tool | Lower | Upper | Interior |
| --- | ---: | ---: | ---: |
| agnogad | 0/3 | 0/3 | 0/3 |
| cmdr-chara | 0/3 | 0/3 | 0/3 |
| ducks/rewrite-in-blood v20270101.0.0 | 3/3 | 3/3 | 0/3 |
| haalp/paint2blood | 3/3 | 3/3 | 0/3 |
| lw-xiong | 3/3 | 3/3 | 0/3 |
| nazeeh111 | 3/3 | 3/3 | 0/3 |
| QromaDigital | 3/3 | 3/3 | 0/3 |
| srsjony | 0/3 | 0/3 | 0/3 |
| vincentkoc | 2/3 | 2/3 | 0/3 |

The separate exhaustive check compared Python and compiled Blood 0.0.23 over all 1,089 pairs per candidate. It confirmed zero differences on the control, 17 for each boundary fault and one for the interior fault. Both boundary faults can be exposed by (0,0).

Vincentkoc reported two additional first witnesses outside the range, (0,100) on lower seed 733 and (2147483647,2147483647) on upper seed 23. Those trials may have had further witnesses. The published observations in studies/band.json preserve one reported input per detection and null where none was reported.

The command fuzzers can spend probes on malformed stdin. Other tools use typed calls, examine literals, add boundary cases or stop early. Vincentkoc ran 259 comparisons per trial and lw-xiong ran 155. Rewrite in Blood used 128 distinct in-range pairs per seed. The same seed number does not imply identical inputs.

## Reproduce

Start from the provisioning steps in studies/deadline.md and studies/versions.md, including the second and third compiler and the new release binary. Use a fresh .work/extra/band directory. Run from the Bloodsport root.

```sh
export PYTHONPATH=.
mkdir -p .work/extra/band
python3 -m studies.band_run ducks agnogad srsjony cmdr-chara haalp
BLOOD_HOME=.work/paint-compiler/bin python3 -m studies.band_run lw-xiong nazeeh111
BLOOD_HOME=.work/compiler25/bin python3 -m studies.band_run vincentkoc
bash studies/qroma.sh band > .work/extra/band/qroma.out
python3 -m studies.qsearch parse band
python3 -m studies.band_grid
python3 -m studies.band_results
cmp studies/band.json .work/extra/band/summary.json
make test
```
