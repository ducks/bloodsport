# Who finds the missed deadline?

On 2026-12-31 UTC we exercised all nine tools on the same Python predicate, `t <= limit`. A strict comparison fails whenever the arguments are equal. Two narrower faults each fail at just one pair, (0, 0) or (7, 7). None of these faults changes an answer on the original three public examples. Each candidate used the same expression with the tool's native function signature. We maintain ducks/rewrite-in-blood.

## Native generation

Each cell counts seeds that produced a concrete mismatch, out of 17, 42 and 912. All eight tools accepted the correct control on all three seeds. The columns represent different faults. Tools differ in generator, compiler, input type, use of source constants and number of actual comparisons. There is no overall ranking.

| Tool | Any tie fails | Only (0, 0) fails | Only (7, 7) fails | Blood |
| --- | ---: | ---: | ---: | --- |
| agnogad | 0 | 0 | 0 | 0.0.23 |
| cmdr-chara | 0 | 0 | 0 | 0.0.23 |
| ducks/rewrite-in-blood v20261231.0.0 | N/A | N/A | N/A | Replay only |
| haalp/paint2blood | 3 | 3 | 0 | 0.0.23 |
| lw-xiong | 3 | 3 | 0 | 0.0.26 |
| nazeeh111 | 3 | 3 | 1 | 0.0.26 |
| QromaDigital | 3 | 3 | 3 | 0.0.23 |
| srsjony | 0 | 0 | 0 | 0.0.23 |
| vincentkoc | 3 | 0 | 0 | 0.0.25 |

The 96 trials above used the inventory pins. We requested 128 probes per seed where supported. These are exploratory observations. In particular:

- QromaDigital received three recorded examples with automatic recording disabled. Its default recording had consumed the fresh pool for three candidates, leaving zero comparisons. Those preliminary attempts are excluded. On the seven-only candidate its fuzzer reported 138–143 comparisons including boundary probes. The literal seven was visible in the candidate. nazeeh111 reported (7, 7) on seed 912.
- vincentkoc used three recorded, 128 fresh and 128 nearby calls. Its first strict witness on seed 17 was (2147483647, 2147483647), outside the pilot range. Only two seeds supplied a documented strict witness within −16 through 16. The table counts native reports. lw-xiong's gate refused 0.0.23, then ran 155 tests per trial with 128 held-out additions on 0.0.26. Failures were matched back to generated assertions. Paint2Blood can stop on a mismatch.
- agnogad and cmdr-chara mutated stdin text. The drivers rejected malformed input. A separate trace on the correct candidate showed 22, 23 and 28 valid integer pairs for agnogad and 21, 21 and 13 for cmdr-chara, counting repetitions. After removing public examples, duplicates and out-of-domain pairs, only 0–2 new valid pairs remained per seed. These observations apply to these command adapters only. srsjony used its typed function fuzzer.

## What happens if we choose the inputs?

We compiled four Blood programs independently. We evaluated each on all 1,089 integer pairs in [−16, 16]² and recorded the Python and Blood outputs. The released Rewrite in Blood v20261231.0.0 imported and verified the streams in 36 batches of at most 128 cases. It matched the independent oracle exactly, with zero disagreements on the control, 33 on the strict candidate and one on each narrow fault.

We then supplied subsets of those captures to the same release. Each policy used 128 distinct nonpublic pairs per seed. Uniform sampling selected from the full remaining grid. The second policy included every tie and both adjacent diagonals, then filled the remaining budget uniformly. It uses the comparison contract and favors boundary bugs by design.

| External sampler | Strict | Zero | Seven | Correct rejected |
| --- | ---: | ---: | ---: | ---: |
| Uniform | 3/3 | 1/3 | 0/3 | 0/3 |
| Ties and neighbors | 3/3 | 3/3 | 3/3 | 0/3 |

Bloodsport chose the inputs. Rewrite in Blood checked the supplied captures. This demonstrates a possible input policy for integer comparisons. It gives no evidence that Rewrite in Blood generates those cases independently or that the same policy helps on unrelated tasks.

## Repeat the probes

Use the setup in studies/README.md including the second compiler and the QromaDigital dependency cache. Start from the repository root. Keep the raw outputs in .work private. The commands below replace local trial logs.

```sh
export PYTHONPATH=.
mkdir -p .work/compiler25/bin
gh release download v0.0.25 -R anomalyco/blood -p blood-0.0.25-linux-x86_64.tar.gz -D .work/compiler25
echo '0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84  .work/compiler25/blood-0.0.25-linux-x86_64.tar.gz' | sha256sum -c -
tar xzf .work/compiler25/blood-0.0.25-linux-x86_64.tar.gz -C .work/compiler25/bin
python3 -m studies.discovery
python3 -m studies.sampling
python3 -m studies.search srsjony agnogad haalp cmdr-chara
python3 -m studies.search --trace
BLOOD_HOME=.work/paint-compiler/bin python3 -m studies.search lw-xiong nazeeh111
BLOOD_HOME=.work/compiler25/bin python3 -m studies.search vincentkoc
bash studies/qroma.sh discovery > .work/extra/qroma.out
python3 -m studies.qsearch parse
python3 -m studies.results
cmp studies/deadline.json .work/extra/discovery/summary.json
make test
```

The normalized snapshot keeps a representative reported witness per trial, preferring an in-domain witness where available. A null witness means no mismatch reported on that trial. The observations do not establish equivalence. The source programs, public instructions and previously published pilot results remain separate from this follow-up.
