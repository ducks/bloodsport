# Bloodsport 02 — Could the verifier see the mistake?

We maintain ducks/rewrite-in-blood. This local build includes the attached compiler policy patch.

The same release archive produced two different compiler image IDs. Changing just the loader path on a copy reproduced the Nix executable byte for byte. The original release of rewrite-in-blood stopped at import. Its patched build accepts both reviewed labels and retains the original label in sealed evidence.

Each tool received twelve fixed candidates on four functions. Every candidate had three public calls. Hard mutants behave correctly on those calls. A rejection needs a concrete mismatch.

| Verifier | Good rejected | Easy rejected | Hard rejected | Errors or abstentions |
|---|---:|---:|---:|---:|
| agnogad/blood-anything | 0/4 | 4/4 | 0/4 | 0/12 |
| srsjony/blood-anything | 0/4 | 4/4 | 0/4 | 0/12 |
| ducks/rewrite-in-blood | 0/4 | 4/4 | 0/4 | 0/12 |

The strict deadline mutant returns false for [0, 0] where Python returns true. None of its three public calls tested equality. Fixed replay should agree there. This pilot measures replay behavior and cannot establish semantic equivalence.

The two original entrants performed native comparisons. Rewrite in Blood compared independently captured streams. It did not generate tests. Only srsjony ran the separate 32-draw deadline probe. In-domain results were easy no-witness, good no-witness, hard no-witness.

See results.jsonl for exact witnesses, source and candidate hashes, exit codes and elapsed milliseconds. Do not compare speeds across these workflows. The original campaign is unchanged. Run `make replay RUN=bs02-20261231` in the matching checkout.
