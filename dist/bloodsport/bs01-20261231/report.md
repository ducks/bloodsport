# Bloodsport 01 — Can it port twelve Python functions?

We maintain ducks/rewrite-in-blood. No affiliation with Anomaly.

All 765 calls to completed ports matched. Coverage differed on these tasks.

P03 · bucket_index passed for vincentkoc/blood-anything. lw-xiong/blood-anything returned stub. Native recorder encountered an exception. Manual error handling required.

P04 · wrap_index passed for vincentkoc/blood-anything. lw-xiong/blood-anything returned stub. Native recorder encountered an exception. Manual error handling required.

P09 · stable_unique passed for lw-xiong/blood-anything. vincentkoc/blood-anything returned declined. Unsupported comparison types.

P03 and P04 require positive divisors. The native exception diagnostics do not identify the input that caused them.

The smallest deadline counterexample came from a deliberate control. At [0, 0], Python returned true and the strict comparator returned false. Run `make case RUN=bs01-20261231 CASE=control-P01-hard` to inspect it.

```python
def within_deadline(t: int, limit: int) -> bool:
    return t <= limit
```

Three public examples and 48 additional calls per task tested bounded behavior. We compared automatic draft commands. Neither entrant received a repair or a model call. The benchmark compiled their final files independently.

vincentkoc/blood-anything passed 8/12 end to end and 2/2 on P01 and P02. It generated 8 ports, compiled 8, passed public examples on 8 and lost 0 after public success. Missing workers affected 0 tasks.

lw-xiong/blood-anything passed 7/12 end to end and 2/2 on P01 and P02. It generated 7 ports, compiled 7, passed public examples on 7 and lost 0 after public success. Missing workers affected 0 tasks.

## Paired outcomes

The columns follow the tool order above.

| Set | Both | First alone | Second alone | Neither |
|---|---:|---:|---:|---:|
| full | 6 | 2 | 1 | 3 |
| overlap | 2 | 0 | 0 | 0 |

## Verification

For each verifier we submitted four correct ports, four obvious errors and four errors invisible on public calls. Agreement on a hard mutant is expected on fixed replay. Discovery ran on P01 alone. Only new in-domain counterexamples count. Raw discovery match counts can include out-of-domain calls.

- fixed · agnogad/blood-anything · easy · 4 rejected
- fixed · agnogad/blood-anything · good · 4 agreement
- fixed · agnogad/blood-anything · hard · 4 agreement
- fixed · srsjony/blood-anything · easy · 4 rejected
- fixed · srsjony/blood-anything · good · 4 agreement
- fixed · srsjony/blood-anything · hard · 4 agreement
- discovery · srsjony/blood-anything · easy · 1 no-witness
- discovery · srsjony/blood-anything · good · 1 no-witness
- discovery · srsjony/blood-anything · hard · 1 no-witness

Discovery on the easy candidate produced 32 reported mismatches, with 32 excluded from the witness count. Discovery on the good candidate produced 0 reported mismatches, with 0 excluded from the witness count. Discovery on the hard candidate produced 0 reported mismatches, with 0 excluded from the witness count. A bounded generator that exercises equality is the next experiment.

## Limits

The 28 controls include twelve references, twelve hard mutants and four easy mutants. All behaved as planned. Paint2blood exceeded the smoke build window. Our own verifier refused this compiler identity. The inventory records other exclusions. Agent trials are deferred. Timing includes process startup, so we make no performance or cost claim. A fresh blind sample, a different compiler cohort or complete native gates could change these results. This small pilot supports no general ranking.

## Single-call measurements

Milliseconds including process and sandbox startup. One warm-up followed by five measured calls to the first public example. Complete sample arrays and combined generation, build and verification durations appear in results.jsonl. Setup time and model costs are unavailable.

A-P01-vincentkoc · 25.77 ms median, 10.03–36.67 ms range, n = 5

A-P01-lw-xiong · 10.11 ms median, 10.00–23.01 ms range, n = 5

A-P02-vincentkoc · 38.82 ms median, 24.00–41.43 ms range, n = 5

A-P02-lw-xiong · 25.43 ms median, 25.05–40.57 ms range, n = 5

A-P05-vincentkoc · 13.60 ms median, 9.96–36.97 ms range, n = 5

A-P05-lw-xiong · 40.28 ms median, 19.15–53.94 ms range, n = 5

A-P06-vincentkoc · 9.63 ms median, 9.51–9.95 ms range, n = 5

A-P06-lw-xiong · 9.55 ms median, 9.50–9.69 ms range, n = 5

A-P07-vincentkoc · 9.54 ms median, 9.39–9.67 ms range, n = 5

A-P07-lw-xiong · 9.56 ms median, 9.45–9.76 ms range, n = 5

A-P08-vincentkoc · 9.68 ms median, 9.66–9.79 ms range, n = 5

A-P08-lw-xiong · 10.47 ms median, 9.78–11.07 ms range, n = 5
