<!-- Shared file. Canonical copy: qualitative-analysis/survey-open-end-coder/references/validation.md -->
# Validation: agreement, the pilot, and disclosure

Validation turns Claude's output into findings a researcher can defend. Run these checks on every study, not only the first.

## The checklist

| Check | How | Pass mark |
| :--- | :--- | :--- |
| Pilot | Run the skill on a study already coded by hand; compare themes and codes | Same main themes; differences explained |
| Agreement | Second coder on a blind sample; run `agreement.py` | Mean kappa 0.80+ strong; 0.60 to 0.79 substantial |
| Misses and misfires | Read `disagreements.csv` code by code | No code with a pattern of misses left unfixed |
| Quotes | `verify_quotes.py` on every quote, then read each in context | All FOUND; none contradicts its theme |
| Disconfirming cases | List cases that cut against each theme | Listed for every theme |
| Audit trail | Codebook versions, change log, decisions file, prompts | Every change dated with a reason |
| Disclosure | State the model, what it did, and how it was checked | In the methods section or readout |

## The second coder

- Sample size: 30 units or 10%, whichever is larger, for surveys and feedback; 20 to 30% of segments for interviews and grounded theory. Draw it with `sample.py holdout`, which spreads the sample across sources and records the seed.
- Blind: the second coder gets the unit text and the codebook, nothing else. A coder who can see the first labels agrees with them.
- Stronger still: a different model, or a person, for the second pass.
- Same units: agreement is only meaningful on the same unit of analysis. The holdout file carries the first coder's unit IDs and locations.

## Running agreement.py

```
python3 scripts/agreement.py analysis/coded/ analysis/coded_second.csv --codebook analysis/codebook/codebook_v2.csv --out analysis/agreement/ --text-from analysis/holdout.csv
```

The first file is the reference: the person in a pilot, or the first coder in a reliability check. The script reports, per code, how often each coder applied it, percent agreement, and Cohen's kappa; then the mean kappa across codes, Krippendorff's alpha (nominal, pooled over every unit-by-code decision), misses, misfires, and a band.

| Band | Mean kappa |
| :--- | :--- |
| strong | 0.80 and up |
| substantial | 0.60 to 0.79 |
| moderate | 0.40 to 0.59: refine the codebook |
| weak | under 0.40 |

Gates the skills enforce:

- No counts are reported until mean kappa reaches 0.70, unless the researcher accepts a lower figure in writing (recorded in `decisions.md`; `code_counts.py counts --accept-low "<reason>"`).
- Any code under 0.60 gets a tighter definition or exclusion rule and a re-run on a fresh sample.
- Kappa is undefined for a code neither coder varied on in the sample (n/a). Draw a larger sample if that code matters.

Percent agreement alone flatters rare codes: two coders who never apply a code agree 100% of the time. That is why kappa is the figure to report.

## Misses and misfires

A miss is a code the reference applied and the other coder didn't. A misfire is a code the other coder applied that the reference didn't. A code with many misses usually has a definition that's too narrow; one with many misfires has an exclusion rule that's too weak. Read `disagreements.csv` sorted by code, decide which, and put the fix in a proposals file or a new codebook version.

## The pilot

Take a finished study with its codebook and coded data. Give the skill the same data and codebook, and run `agreement.py` with the original coding as the reference. Compare the themes side by side and write down where Claude found something the team missed, and where it missed something they found. One study the team knows well says more about a skill than any benchmark.

## When not to measure agreement

Some traditions (reflexive thematic analysis, some grounded theory) treat inter-coder agreement as a poor fit, because coding is interpretive and the researcher's subjectivity is a resource. Ask before running it. When the study skips it, say so in the methods and rely on the audit trail, the quote checks, and the researcher's review of every code.

## Disclosure

The methods section or readout states the model, what it did, and how its work was checked. A typical sentence:

> Claude (Anthropic; model and version) produced first-pass codes and draft memos; the first author reviewed every code, and a blind second coding pass on 25% of segments gave a mean Cohen's kappa of 0.78.

Replace the numbers with the study's own, and add the reflexivity statement. The researcher writes the reflexivity; Claude doesn't draft it.
