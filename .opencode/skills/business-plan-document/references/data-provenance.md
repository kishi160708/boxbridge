# Data provenance in an investor document

Every claim in an investor-facing document is either measured, derived, or a target.
The document must say which, on the page where the claim appears. This is not
politeness — a claim that collapses in diligence takes the rest of the plan with it.

## The three labels

| Label | Means | Presentation |
|---|---|---|
| Measured | Read from an API, a repository, a bill, a database | Cite the endpoint and the access date |
| Derived | Computed from measured values | Give the formula in a footnote |
| Target / estimate | Set by the team, not observed | Label it in the sentence. Never in a chart title alone |
| UNAVAILABLE | Does not exist upstream | Print as UNAVAILABLE with the reason. Never estimate it |

Printing UNAVAILABLE reads as rigour. Printing a plausible invented number reads as
rigour until someone checks, and then it reads as fraud.

## Repository facts

Read the numbers, never recall them. Headline metrics that belong on the page: commit
total, contributor split, tags, latest version, stars/forks/issues, repository size,
language percentages, releases carrying binaries, release-asset download count.

**Commit total** — `Link` header, last page number:

```bash
gh api "repos/<o>/<r>/commits?per_page=1" -i | grep -i '^link:'
```

**Contributors** — from git author metadata, not `/contributors`. The contributor
graph merges display names by email and hides agents; publishing that split produces a
wrong attribution for a real person. Page the commit list and count:

```python
for f in glob('commits_p*.json'):
    for c in json.load(open(f)):
        authors[c['commit']['author']['name']] += 1
assert sum(authors.values()) == commit_total
```

Publish the GitHub handle, the real name, the commit email, the commit count, the
share, and the role. If one identity is an autonomous agent, name it as one — the
reader will find it anyway, and finding it undeclared is worse than finding it
declared.

**Tagged versions without binaries.** A source tag is not a release. If the repo has
18 tags and 2 releases with attached builds, say both: "18 tagged versions; two carry
binaries". A reader who downloads the wrong tag and gets a source archive is a lost
customer.

## The download reconciliation

This is the most common and most damaging discrepancy in an early-stage plan. A team
reports cumulative installs; GitHub reports far fewer. Both are true and they measure
different things.

| Figure | What it measures |
|---|---|
| Management report | Installs across every channel: direct link, mirror, shared file, store |
| Release-asset counter | Downloads of the binary attached to one GitHub release; resets per release |

Never silently pick the flattering one, and never silently drop it. Publish both in a
reconciliation table, state which is verifiable, and take an explicit position: the
plan does not use either as a growth input, and the forward install target is set
independently. Then make sure the revenue model genuinely does not depend on it.

## Claim limits, stated next to the claim

A market-size citation is a publisher's forecast, not a fact about the company. Say so
in the source note. The same applies to:

- performance benchmarks measured by the project's own harness (name the harness)
- any metric that exists for a comparison product but not for yours ("no published
  benchmark for the incumbent" is a legitimate cell in a comparison table)
- market share implied by the plan (compute it: `final_year_units / serviceable_population`
  and print the percentage — usually small, and small is the argument)

## Premise check before pitching

The user's description of their own product can contradict the repository. Verify the
capabilities against the code and the docs before presenting them as fact, and label
forward-looking statements as vision or target. If the repo has no mobile client and no
hosted sync, the document says "funded milestone", not "included".

## Disclosure appendix

Always include one, unprompted, and make it a table:

- numbers that disagree with another number, with the explanation
- everything not measured (revenue, users, retention, audit, signing, entity, trademark)
- a sources table: claim, source, access date

A plan with an honest gaps appendix is priced higher than one without, because the
reader stops looking for the thing you hid.
