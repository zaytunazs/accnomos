# Provenance: what existed before the hackathon, and when everything else was made

Accnomos was started for an earlier hackathon whose building period began on Mon 26 Oct 2026 ("kickoff" below), and was
entered in the PayPal AI Hackathon, whose submission period runs from 1 Oct to 12 Nov 2026: every commit is inside it.
The hackathon rules ask that the repository holds only work done during the event, and that anything that pre-existed is
named. This page is the evidence for both. Every timestamp below was read from `git log` on a
full (unshallowed) clone and from `gh api repos/zaytunazs/accnomos` on 28 Oct 2026, and the commit counts were re-run on
4 Nov 2026; the commands are at the end so anyone can re-run them.

**In one line:** *"Before the hackathon I had only my own AI server with a local model runtime. Everything else was built
after kickoff."*

## Timeline (UTC; UK time was the same that week)

UK clocks went back on Sun 25 Oct, so London was on GMT (UTC+0). US clocks went back on Sun 1 Nov, so during the first
week Eastern Time was EDT (UTC−4).

| Event | Time (UTC) | After kickoff | Source |
|---|---|---|---|
| **Kickoff**: Mon 26 Oct 2026, 12:00 ET | 2026-10-26 16:00 | 0 | Hackathon schedule |
| **First commit** `58ee050` (*Accnomos: monorepo scaffold, Flutter shell, ledger + VAT engine, …*) | 2026-10-26 22:29:35 | +6 h 29 min | `git log --reverse` (author and committer date agree) |
| **GitHub repository created** (`zaytunazs/accnomos`) | 2026-10-26 22:30:57 | +6 h 31 min | `gh api repos/zaytunazs/accnomos` → `created_at` |
| First commit message naming a second coding assistant and its model, `d1ccaae` (*web: app shell + Review inbox …*) | 2026-10-26 23:18:34 | +7 h 18 min | `git show -s d1ccaae` |
| First commit message reporting a live local open-weights model run, `8023a01` (*F2: Choose-your-AI screen … tested live against the local open-weights model on the Spark*) | 2026-10-27 00:09:34 | +8 h 10 min | `git log` |
| Latest commit on `main` when this page was first written, `206848c` | 2026-10-28 01:33:20 | +33 h 33 min | `git log -1 origin/main` |
| Latest commit on `main` at the 4 Nov refresh, `8debc2e9` (1,727 commits on `main`) | 2026-11-04 09:42:38 | +8 d 17 h | `git log -1 origin/main`, `git rev-list --count origin/main` |
| First hackathon's submission deadline: Wed 4 Nov 2026, 21:00 ET (EST, UTC−5) | 2026-11-05 02:00 | | Hackathon schedule |
| PayPal AI Hackathon submission deadline: Thu 12 Nov 2026, 20:00 London | 2026-11-12 20:00 | | Devpost |

No commit on any branch of the remote has an author or committer date before kickoff; the earliest author date on any ref
is the first commit's, 2026-10-26T22:29:35Z (`git log --all --format='%aI %cI'`, checked 28 Oct).

## The first commit is large, and why

`58ee050` adds **7,146 lines in 70 files**. It was made in the first six hours with coding agents, from an empty folder,
and committed once before the GitHub repository existed (the repository was created 82 seconds later and the commit
pushed into it). What is in it:

- **5,369 of the 7,146 lines (75 %) are lockfiles** written by package managers: `apps/web/pnpm-lock.yaml` (4,172),
  `uv.lock` (992) and `apps/mobile/pubspec.lock` (205).
- 264 lines in 19 files are the Android platform folder from the Flutter project template.
- The rest (about 1,500 lines) is the scaffold the commit message lists: a Flutter shell with four tabs, a Next.js app
  scaffold, the ledger package with a VAT nine-box engine and its tests (`packages/ledger`), the connector interfaces with
  an in-memory fake (`packages/connectors`), and two FastAPI skeletons (`services/runtime` with `/health` and `/ai/test`,
  `services/hmrc-relay` with `/health`).

The commit carries a coding agent's `Co-Authored-By` trailer. Its `/ai/test` stub already names the two modes (a hosted-model key or a
local open-weights model), but no provider model had been called by then: the first message reporting a live local open-weights model run is
`8023a01`, 8 h 10 min after kickoff.

## What pre-existed

| Item | Pre-existing? | Notes |
|---|---|---|
| The owner's **own AI server** and its **local model runtime** | **Yes** | Hardware and a model runtime: infrastructure, not product code. Nothing from it is in the repository. |
| AI models on that machine (the local open-weights model), and the model endpoints Accnomos calls (the hosted model's API, the open-weights host, the hosted GPU) | No | Configured after kickoff. |
| Any Accnomos code, design, brand art, data or docs | No | The repository starts at `58ee050`. Brand art was made with an image-generation model during the event (`tools/brand_muse.py`). |
| Evaluation data | No | Every gold document, bank statement and mailbox fixture under `evals/` is synthetic and was generated during the event (`evals/harness/`, a second open-weight model on the Spark for some fictional names and text). |
| Third-party open-source libraries | Yes, as dependencies | Pulled in through the lockfiles above (Flutter, Next.js, FastAPI, Pillow and so on); not copied into the repository. |

## Commits per day on `main`

Up to `8debc2e9` (2026-11-04 09:42:38 UTC; re-run on 4 Nov). Dates are UTC, which was also UK time. "Lines" counts
non-merge commits only (generated files included).

| Day (UTC) | Commits | of which merges | Non-merge | Lines added | Lines removed | Author: Zohaib Sharif | Author: coding agent on our own server | Author: coding agent (cloud sessions) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Mon 26 Oct (from 22:29) | 7 | 1 | 6 | 12,239 | 140 | 7 | 0 | 0 |
| Tue 27 Oct | 966 | 106 | 860 | 196,078 | 18,374 | 477 | 489 | 0 |
| Wed 28 Oct | 407 | 73 | 334 | 137,739 | 3,631 | 177 | 5 | 225 |
| Thu 29 Oct | 69 | 10 | 59 | 18,992 | 1,628 | 16 | 0 | 53 |
| Sat 31 Oct | 4 | 0 | 4 | 199 | 16 | 4 | 0 | 0 |
| Sun 1 Nov | 51 | 7 | 44 | 3,924 | 787 | 39 | 0 | 12 |
| Mon 2 Nov | 32 | 7 | 25 | 10,030 | 484 | 0 | 0 | 32 |
| Tue 3 Nov | 56 | 8 | 48 | 16,258 | 1,590 | 0 | 0 | 56 |
| Wed 4 Nov (to 09:42) | 135 | 17 | 118 | 30,368 | 2,794 | 1 | 0 | 134 |
| **Total** | **1,727** | **229** | **1,498** | **425,827** | **29,444** | **721** | **494** | **512** |

The last two columns are the git identities of the coding agent that ran on our own server and of the same kind of agent
in cloud sessions. Commits under Zohaib Sharif's name include agent-written work too (their `Co-Authored-By` trailers say
so; see the next section). Generated files (lockfiles, eval reports, video footage and manifests) are part of the line
counts. The table covers `main` only; re-run the commands below before quoting it after 4 Nov.

## How each part was built

Every line was written during the event with coding assistants, directed and reviewed by the owner. The AI models in
`docs/AI_MODELS.md` are what the product *runs*; the assistants below are what *wrote* it.

| Assistant | Used for | Trace in git |
|---|---|---|
| **A coding agent** (other AI tools, in cloud sessions and on our own server) | The first scaffold, the runtime, ledger, relay, most tests, evals harness, docs, and the second-agent review of every branch | 1,222 commits on `main` carry its `Co-Authored-By` trailer; 156 merges of its `claude/*` branches (4 Nov) |
| **A second coding assistant** (on the hosted model) | Web and Android screens: the Review inbox and app shell, the VAT return page, the Android Review and Ask screens, and later web and Android feature branches | Commit messages naming it (first: `d1ccaae`, 23:18 on 26 Oct); 70 merge commits of `muse/*` branches on `main` (4 Nov) |
| **A second open-weight model, of a different model family** (local on our own server) | Synthetic eval data (gold documents 061–200, the `ledger2` gold set) and a second reader in the Ask eval | 9 commit messages naming it (first: `93f1d13`, 03:44 on 27 Oct) |

**Every merge was reviewed.** Each feature branch was read by a second agent before it was merged, and its review is
committed under `docs/reviews/<branch>/REVIEW.md` (101 reviews in 102 folders on 4 Nov; one folder holds only a task brief):
what was checked, what the reviewer fixed, and what remains. The gaps they leave open are collected in `docs/HONESTY.md`.

## Re-run the checks

```bash
git fetch --unshallow origin main 2>/dev/null || git fetch origin main
git log origin/main --reverse --format='%h %aI %cI %an | %s' | head -5            # first commits
gh api repos/zaytunazs/accnomos --jq .created_at                                   # repository creation
git log --all --format='%aI %cI %h' | awk '$1<"2026-10-26T16:00:00" || $2<"2026-10-26T16:00:00"'   # empty = nothing before kickoff
git show --stat 58ee050 | tail -1                                                  # 70 files, 7146 insertions
git show --numstat --format= 58ee050 | awk '$3 ~ /lock/ {a+=$1} END {print a}'     # 5369 lockfile lines
TZ=UTC git log origin/main --format=%cd --date=format-local:%F | sort | uniq -c    # commits per day
TZ=UTC git log origin/main --merges --format=%cd --date=format-local:%F | sort | uniq -c
git show -s --format='%cI %h %s' d1ccaae
ls docs/reviews/*/REVIEW.md | wc -l
```
