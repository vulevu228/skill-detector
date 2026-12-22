# Labelling rules (M4)

100 ads, labelled by hand, are the answer key: the word list and the local LLM are both scored
against them. The workbook is built by `python -m skill_detector.labels` and lives **outside** this
repository, because it holds real ad texts. The same rules are on its Rules tab.

## The ads

Drawn at random (fixed seed) from ads first seen after the first collection day, German places
only, each job once. Every block of ten has the same mix: 4 BA IT/data ads, 4 other BA office ads,
2 from Arbeitnow or career pages. IT ads are over-represented on purpose, so overall scores must be
reported per group or weighted (`stratum_ads` = ads the group was drawn from).

## The marks

| Mark | Meaning |
|---|---|
| 1 | The job asks for the skill or uses it: requirement, nice-to-have or task |
| 2 | Only mentioned: company, products, customers, benefits |
| empty | Not in the ad |

- Mark only what is written; never guess. If both 1 and 2 fit, use 1.
- SAP does not count as "ERP system" unless ERP is written too.
- "MS Office (Word, Excel)" = MS Office and Excel. "Excel" alone = only Excel.
- AI (general): KI, AI, künstliche Intelligenz in any form. ChatGPT alone = only ChatGPT.
- Statistics: 1 for statistical methods or knowledge; keeping office statistics = 2.
- English / German (stated): 1 if the ad says the language is needed. The language the ad is
  written in does not count.
- Skills missing from the list go into "Other skills".
- Do not look at the word-list results before all ads are done.

## Second round

A week later 20 of the ads are labelled again on an empty sheet (`--second-round`, always the same
20). The agreement between both rounds shows how reliable the labels are (pre-mortem R4.4).

## What 100 ads can and cannot show

Good enough for one overall precision and recall per group of ads. Too few for single rare skills.
