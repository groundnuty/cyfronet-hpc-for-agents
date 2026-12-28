# Research behind the skill

What we looked at, what it said, and how it led to the design. Start with
[`design-rationale.md`](design-rationale.md).

| File | What it holds |
|---|---|
| [`design-rationale.md`](design-rationale.md) | Each design decision, its reason, its evidence, what was rejected, and what is still open |
| [`papers.md`](papers.md) | The 44 papers cited, what we took from each, and which decision it guided |
| [`reports/`](reports) | The full reports, listed below |
| [`trail/`](trail) | What was asked, searched and opened, and how each citation was checked |

| Report | Question |
|---|---|
| [`cluster-checks-2026-12-28.md`](reports/cluster-checks-2026-12-28.md) | What do Athena, Ares and Helios offer an agent? |
| [`guidance-and-specs.md`](reports/guidance-and-specs.md) | What do the skill format and the vendors recommend? |
| [`skills-in-the-wild.md`](reports/skills-in-the-wild.md) | How are real skills built, including those of other HPC centres? |
| [`evaluating-skills.md`](reports/evaluating-skills.md) | What is known about testing skills? |
| [`waiting-for-long-jobs.md`](reports/waiting-for-long-jobs.md) | How can an agent learn that a job ended without checking all the time? |
| [`harness-and-model-differences.md`](reports/harness-and-model-differences.md) | How do agent tools and models differ? |

## How it was done

- **When:** all sources were opened on 2026-12-28. This field moves fast, so
  check dates before relying on tool details.
- **Who:** five research agents running Claude Opus 5.6, one per question, each
  with its own written brief ([`trail/briefs.md`](trail/briefs.md)). A sixth
  session combined their results and did the cluster checks. A person set the
  questions and the direction.
- **Cluster checks:** read-only commands on the login nodes, and a few small test jobs
  on Ares and Helios.
- **Searches:** 40 web searches, all in [`trail/searches.tsv`](trail/searches.tsv).
  Most sources were opened directly.
- **Real skills:** 18 repositories measured in full and 16 more opened for
  specific questions.

## How the citations were checked

The reports cite 324 distinct web addresses.
[`trail/citations.tsv`](trail/citations.tsv) lists every one, with what the
agents' activity logs show:

| Evidence | Sources |
|---|---|
| A command names the exact address | 75 |
| A command names its identifying part, such as an arXiv number inside a loop | 238 |
| Traced by hand: fetched in a loop, through a redirect, or read in a cloned repository | 11 |

This shows that a source was fetched, not that it was understood correctly. All
44 papers were also looked up on arXiv, and their titles and authors match.
[`trail/opened.tsv`](trail/opened.tsv) lists the addresses named in full in a
command, including those that were not cited.

## Limits

- Nearly all papers are preprints, and some were read only as abstracts.
- What the agent tools do was read from documentation and source code. It has
  not been tried yet.
- Quotes and counts in the reports are the agents' own. The main sources behind
  `design-rationale.md` were opened a second time when it was written, and the
  figures and quotes used there were found in them.
- Local file paths, exact cluster versions and passages that do not concern this skill
  were removed from the reports. Where a report and `design-rationale.md` differ, as
  on where tests should live, the rationale holds.
- Usage data from our own agents informed some choices but is private and is not
  included.
