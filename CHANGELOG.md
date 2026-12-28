# Changelog

All notable changes to hippo are recorded here. Format is loosely
[Keep a Changelog](https://keepachangelog.com/)-shaped, kept plain. The release
process is formalized in [`RELEASING.md`](RELEASING.md) (DOC-7, v0.6.0): entries
are written by hand as the final commit of each release PR, `plugin.json` and
`marketplace.json` versions are kept in lockstep by `tests/test_version_sync.py`
and the tag-time `release.yml`, and every entry states a **re-bootstrap** flag.

## v1.50.2 — 2026-12-27 — "Retired stays retired"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**.
Nothing re-indexes.

**Operator action: on `high`, restart every open session.** One left open keeps the old code
and the crash loop in the first item. On `lean` and `floor`: none required. On a corpus that
saves to the outbox, a copy the second fix reclassifies shows as `stale` in `hippo ship`'s
preview; clear it with `hippo ship --drop <name>`.

**Fixed**
- **On `high`, the shared embed daemon crash-looped, and recall was served `lean`.** One machine
  started it about 436,000 times between 2026-11-28 and 2026-12-27, some 23 times a minute with
  every session idle. Each start loaded 4 GB onto the GPU, failed three passes and left.
  - *The cause.* The daemon was started with a bare `fork`. On macOS such a process has no
    connection to Metal's compiler, so its model failed every pass that needed a kernel Metal
    had not already cached. It is now started as a new program. Seen on an M4 Max: the same
    small kernel compiles in a daemon started the new way and fails in one started the old way.
  - *The limit.* A daemon whose model keeps failing leaves so a fresh one can try, and nothing
    limited how often. Now one fresh start is free, and from the second failure in a row no
    session starts another for 60 s, doubling to an hour. The count is kept on disk beside the
    daemon's lock, so every session shares it, and a crash counts too. Recall is `lean`
    meanwhile and `high` comes back by itself. An idle session no longer starts the daemon
    during the wait.
  - *The indexes.* A build whose model failed wrote the `high/` index back with no rows. It now
    keeps the rows it has. An index emptied this way rebuilds in the background on `high`, at
    about a second per memory.
  - *What you can see.* `/hippo:doctor`'s retrieval-profile line says how often the model failed,
    the last error and when it is tried again. The daemon's log is dated, keeps the whole error
    and turns over at 1 MB; it had reached 197 MB.
  - Not tested before release: the fixed daemon with the real 4B weights, or started from a
    live session.
- **OUT-2: `hippo ship` no longer brings back a file the default branch deleted.** A new
  memory has no `base_sha256` in the outbox manifest. Once it shipped, its branch landed by
  squash merge and was deleted, and a later commit deleted the file on the default branch (a
  fold that retires round journals, say), the plan compared "no base" with "no file", found
  them equal and classed the copy `new`. The next `--yes` would have put the deleted file back.
  The copy stays in the outbox until this checkout pulls the landing, so this happens whenever
  the deletion lands first. Found on a corpus whose daily fold retired a journal shipped the
  same week. Now a copy with a `shipped` stamp, whose base lacks the file but whose history
  once held it, is `stale` with "the default branch deleted this file", the same as an edit
  of a file deleted upstream. The check is one path-limited `git log`, run only for such a
  copy. This covers a copy edited after it shipped too.
  - `--drop` takes it, since it only takes a stale item. `--yes` neither ships nor drops it:
    the outbox is not versioned, so dropping is the lane's one act that cannot be undone, and
    hippo does not do it on an inference. A deletion upstream can be a mistake.
  - `--mine` on a deleted file re-adds it on purpose. The preview now says so ("re-add it to
    origin/main on purpose") rather than "keep the outbox copy as an edit of the current
    version", which has no current version to edit.
  - Unchanged: a shipped copy whose branch was deleted without landing, and that the default
    branch never held, is still `new` and ships again.

## v1.50.1 — 2026-11-27 — "Only what is used"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**.
Nothing re-indexes.

**Operator action: none required.** Restart open sessions to load it. It matters only on the
`high` profile. If you set `HIPPO_EMBED_DAEMON_IDLE_S`, read the first item: it now means
something else.

**Changed**
- **The shared embed daemon's lifetime, as the owner ruled it.** In v1.50.0 the daemon exited
  after 15 minutes with no request, so every session on `high` met a cold reload about once per
  quiet quarter hour. Now:
  - it stays while any warm server on `high` is alive, and leaves 60 s after the last one goes,
    with nothing in flight;
  - a model nobody has asked for in 30 minutes is dropped and its memory handed back, while the
    process keeps listening at about 0.2 GB. Each model has its own clock.
    `HIPPO_EMBED_DAEMON_IDLE_S` keeps its name and now sets this window (default 1,800 s); in
    v1.50.0 it was when the process exited;
  - a daemon whose model fails three passes in a row leaves, so the next call starts a fresh
    one. Seen while measuring: a daemon that had lost Metal's compiler service failed every
    query while still answering that it was ready.

  A served prompt still never waits on a load: the first one after a drop is served `lean`
  (20 of 20 [0.84, 1] on real weights, 48 ms [44, 69]) and the model is back 0.49 s
  [0.45, 0.54] after it, against 1.85 s [1.81, 1.88] for v1.50.0's restart. Replaying 56 hours of
  one machine's prompts, the share that meet a dropped model falls from 3.0% [2.0, 4.4] to
  1.2% [0.7, 2.3] (a model of daemon activity, not a measurement of it).
- **An explicit recall (`/hippo:recall`, the MCP `recall` tool) brings back a daemon that has
  left and asks again.** It used to keep the fused order for that call. With no warm server on
  `high` (warm recall off, the CLI) the daemon now leaves a minute after each request, so
  without this most such recalls would have lost their rerank.
- `/hippo:doctor`'s retrieval-profile line says when the daemon has dropped its model.

**Fixed**
- **On `high`, a warm server kept every index it had loaded.** Its freshness check held each
  (`lean`, `high`) pair of indexes it compared, up to 65 pairs, and the server reloads both every
  30 s and on every prompt's wake. On a 1,070-memory corpus that held 100 to 165 MB more each
  time: the building server went from 0.49 GB to 2.41 GB over a build and to 6.89 GB in the
  minute of prompts after. It now forgets a pair once either index is gone. The same build
  taken again on real weights with the fix: the building server at 0.49 GB at its first prompt,
  0.58 to 0.74 GB as each pass's highest sample (median 0.61, peak 0.77), and 0.49 GB through 120
  prompts after (one build each way).
- **On `high`, building the `high/` index no longer embeds digest sections that nothing reads.**
  The `high/` build ran the same digest-section step as the `lean` build, so every `### <slug>`
  section of a fold digest went through the big model too. Recall never reads sections from
  `high/`: it reads them from the `lean` index, and skips them on a call served `high`, because
  they are in `lean`'s embedding space. On a 1,070-memory corpus that was 2,879 of the build's
  6,657 rows and about 8 of its 42 minutes (one run, measured before the fix; the saving was
  not re-measured after it). Now a `high/` build embeds and writes no sections. The `lean`
  index's sections are untouched, and what recall returns does not change. A `high/` index built
  before this holds `sections.*` files under `high/`; its next build removes them, and nothing is
  rebuilt to remove them sooner.
- README's cost of `high` is re-measured through the daemon: holding the 4B, 4.32 GB; while
  building a 1,070-memory corpus, 6.01 GB median (peak 6.49); the 8B, 7.63 GB held and 9.10 GB
  median while building. One daemon holding both models for two sessions, 12.0 GB.

**Not changed:** the spawned recall hook, the `lean` and `floor` profiles, and digest sections
on a `high` call (still not served; a `high` index of their own is a separate item).

Built as #266 (the daemon's lifetime, the explicit recall's retry, the warm server's indexes,
the cost paragraph; evidence `planning/HCR-7.lifetime.evidence.2026-11-27.json`) and #267 (the
digest sections).

## v1.50.0 — 2026-11-27 — "One embedder per machine"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**.
Nothing re-indexes.

**Operator action: none required.** Restart open sessions to load it. It matters only on the
`high` profile.

**Changed**
- **On `high`, the embedder and the warm reranker load once per machine, not once per session.**
  Each session's warm server used to load its own copy of Qwen3-Embedding-4B (4.1 GB of unified
  memory; MLX copies the weights, so nothing was shared). Ten sessions held 41 GB, and on
  2026-11-26 an index build ran a 128 GB Mac out of memory. Now one background process per user
  holds the models and every warm server asks it for vectors and scores. hippo starts it the first
  time a warm server needs it: there is no install step and no launchd entry. It listens on a
  private Unix socket (mode 0600 in a 0700 directory under the plugin's data directory) and opens
  no port, and it exits after 15 minutes without a request (`HIPPO_EMBED_DAEMON_IDLE_S`). Measured
  with ten real warm servers: one copy of the model, each server 0.32 to 0.39 GB, the daemon 4.70 GB,
  about 8.5 GB in all.
- **Recall never depends on it.** A prompt is served `lean` when the daemon is not running, still
  loading, too busy to answer in time, or gone in the middle of the call; the session carries on,
  and the daemon is brought back for the next prompt. A served prompt waits at most 0.75 s for its
  query vector, a daemon that cannot answer in time says so at once, and time lost to the daemon is
  not charged to the session's warm-recall breaker. Measured: 30 prompts each with the daemon
  absent, slow and killed mid-call, all served `lean`, none raised, no breaker trip; 300 prompts
  fired ten at a time, none over the 1.5 s budget, slowest 1.15 s.
- **The same vectors as before.** A query and an index row embedded through the daemon are the same
  bytes the in-process embedder produced (228 of 228 queries, 567 of 567 rows), so every
  calibration carries over and no index is rebuilt; the reranker's scores through the daemon are
  identical too (180 of 180 pairs). Recall's hard-set results are unchanged on four corpora.
- `/hippo:doctor`'s retrieval-profile line names the daemon and asks it for its state.

**Not changed:** the spawned recall hook, the `lean` and `floor` profiles, and the 4B as `high`'s
default (the 8B with the warm reranker, read in hook mode: 135 of 228 against the 4B's 134, not
resolved).

The evidence: `planning/HCR-7.evidence.2026-11-27.json` and its independent re-check,
`planning/HCR-7.verification.evidence.2026-11-27.json`. Seven of the roadmap's eight acceptance
points hold; one stamp misses, "each warm server under 0.2 GB", because a warm server on `lean`
with no daemon already holds 0.29 to 0.31 GB. The owner kept the daemon as `high`'s default path
with that miss on record. Built as EMB-1 (#260), EMB-2 (#261) and HCR-7 (#264).

## v1.49.1 — 2026-11-27 — "Past the empty tier"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**.
Nothing re-indexes.

**Operator action: none required.** Restart open sessions to load the fix. It matters only on
the `high` profile.

**Fixed**
- **On `high`, warm recall never served the `high/` index for a project with an empty private
  tier.** `hippo init` creates the private tier (`.claude/memory.local`) with no memory in it,
  and SessionStart indexes it, which leaves an index with no entries. Recall skips an empty
  tier on every path, but the warm server's plan waited for that tier's `high/` twin, and an
  empty index can never have one. So the server loaded the model, kept its indexes level, and
  served `lean` on every prompt: on every project whose private tier is empty, which is most
  of them, in v1.48.0 and v1.49.0. Found while installing v1.49.0: on the machine it was
  measured on, all six projects were in this state. The plan now skips an empty tier, as
  recall does, and the catch-up loop builds nothing for one.
- `/hippo:doctor`'s retrieval-profile line said "serving lean while the high index catches up"
  throughout. With the fix it says "serving high" once the indexes are level.

**What this does to the earlier numbers.** Nothing measured was wrong: every `high` figure in
the v1.48.0 and v1.49.0 notes came from a bench that hands recall the `high/` index directly
(explicit mode, and hook mode through the same function the warm server calls), not through
the server's plan. What was wrong is the claim that a machine on `high` was being served
those results per prompt. `/hippo:recall` and the MCP `recall` tool were not affected the same
way: their rerank of the top 30 ran, over `lean`'s candidates.

## v1.49.0 — 2026-11-27 — "Whole memories"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**.
Nothing is re-embedded on `lean`. On `high`, the `high/` index rebuilds itself: automatically,
in the background, once per project, while recall serves `lean`.

**Operator action: none required.** `lean` is still the default. A machine on `high` waits for
its `high/` index to rebuild (about a second per memory); nothing needs running.

**Changed**
- **`high` embeds each whole memory (HCR-9).** A memory's dense row on the Qwen3-Embedding-4B
  now embeds the whole file, frontmatter included, cut at the embedder's 1,024 tokens. It used
  to embed the name and the one-line description. The body rows beside it, keyword search and
  the description recall shows are unchanged, on every profile. `lean` and the 8B keep
  description rows: a model's rows change only together with its own calibration run
  (`build_index_dense.WHOLE_ROW_MODELS`).
- **The 4B's space was measured again on whole-memory rows**, on five corpora, with off-topic
  probes and replayed prompts. Dense floor 0.42 -> 0.44. Gate 0.60/0.60, row-count rule (band
  0.12, wide 0.14) and floor band 0.002 are unchanged, each re-checked. `/hippo:doctor`'s
  `high_space_calibration` line now says the numbers are for whole-memory rows.
- **The diversity re-cut is rescaled, on every profile.** After ranking, recall re-cuts the top
  rows so near-duplicates do not crowd out other memories (MMR). Its relevance term was the raw
  fused score, near 0.02, against a similarity near 0.7, so at its setting of 0.8 it weighed
  diversity about nine times more than relevance and set the order by dissimilarity. Relevance
  is now scaled to the candidates (best 1.0, worst 0.0) and the weight is 0.4.
  `HIPPO_MMR_LAMBDA` still overrides it and `1.0` still turns the re-cut off; the number weighs
  the scaled score now.
- **One session builds a project's `high/` index at a time.** Every session's warm server
  watches the same index, and each used to embed it for itself when the corpus moved: ten
  sessions, ten builds of one corpus at once. A lock file beside the index lets one build while
  the others wait for its result.
- **A `high/` build keeps what it has embedded.** It works in passes of at most 256 rows and
  writes each pass, so a session that ends mid-build loses one pass and the next server
  resumes. One pass over everything kept nothing until its last row.

- **The index records each memory file's whole content.** An entry carries a second key
  (`row_hash`) over the whole file, which is what a whole-memory row is built from. One side
  effect on every profile: an edit anywhere in a memory file now makes the next refresh rewrite
  the index manifest, with every embedding row reused. Edits outside the description and the
  first body sections used to leave the index untouched.

**Fixed**
- **An index build on `high` no longer grows MLX's buffer cache without limit (#254).** The
  cache is capped at 512 MB (`HIPPO_MLX_CACHE_MB`) before either model loads. Uncapped, a
  build over a 1,054-memory corpus ran a 128 GB machine out of memory on 2026-11-26.
- **`/hippo:doctor`'s index-alignment check reads an index whose rows are whole memories.** It
  samples body rows there, whose text the index holds, where it sampled description rows.

**Measured.** 347 held-out questions over three corpora (hippo's own, and two private project
corpora of 113 and 1,070 memories), each written from one memory with no retriever in the
loop; right memory in the top 10. Every interval is 95%.
- `high` as released: 336 of 347 (96.8% [94.4, 98.2]), MRR 0.774 [0.738, 0.809]. `lean` as
  released: 302 (87.0% [83.1, 90.2]), MRR 0.684 [0.640, 0.725].
- **`high` over `lean`: +9.8 points [+6.6, +13.3]**, MRR +0.090 [+0.061, +0.122]. 36 questions
  only `high` found, 2 only `lean`. In v1.48 it was +4.9 [+1.2, +8.9] (303 against 286).
- If `lean` were given whole-memory rows too, the margin would be +5.2 [+2.3, +8.1] (335
  against 317, both with the re-cut off). All of it is on questions that paraphrase the
  memory; on questions that use its own words the two tie.
- `lean` against its v1.48 self, same index: +4.6 [+2.3, +7.2] (302 against 286), from the
  re-cut alone.
- The re-cut as it was did remove duplicates, and lost right answers doing it. On a set built
  to test it (274 re-captures of 75 questions' target memories and of their strongest wrong
  competitors): with a competitor saved three times it took 0.75 and 1.21 of that
  competitor's rows out of the top 10 (`lean`, `high`), and the right answer left the top 5
  more often (-10.7 points [-18.7, -2.7] and -8.0 [-14.7, -2.7]). Rescaled at 0.4 it loses
  nothing the sets can resolve against the re-cut off, and a fact saved three times still
  takes half a row less of the top 5 on `high` (-0.51 [-0.68, -0.35]) and a fifth of a row on
  `lean` (-0.20 [-0.29, -0.11]).
- In the prompt hook, 539 questions on five corpora: `high` 369, `lean` 324. `high` injects on
  225 and 219 of two corpora's 300 replayed prompts, `lean` on 227 and 211. `high` serves 8.7
  rows per injecting prompt, `lean` 5.3 and 5.5.
- Off-topic probes turned away, `high` then `lean`, by corpus (its own probes / 12 generic /
  12 technical-but-unrelated): 5/12/12 and 5/12/12; 6/11/11 and 6/11/11; 7/10/8 and 7/10/11;
  -/11/7 and -/11/8; 12/10/5 and 15/7/5 (of 20/12/12).
- A `high/` build with whole rows costs about a second per memory on an idle machine (1,218 s
  for 1,070 memories' rows; their body rows, about 17 minutes more on a first build, are reused
  on an upgrade). The process building it held 6.0 to 6.5 GB and peaked at 6.8 GB, measured
  alone on a machine whose GPU was shared; a warm server that is not building holds 4.1 GB.
  Stopped after its first pass, it had kept that pass's 256 rows.

Evidence, all dated 2026-11-27 under `planning/`: `HCR-9.tuned-lean.evidence`,
`HCR-9.mmr.evidence`, `HCR-9.calibration.evidence`, `HCR-9.release.evidence`. The question set
is `HCR-8.evidence.2026-11-26`. The ruling and the three calls made under it are in
`planning/ROADMAP.retrieval.yaml` (HCR-9).

**Known and not changed.**
- `lean` keeps description rows. Whole rows raise its plain recall (+4.3 points [+1.4, +7.2] on
  top of the re-cut change) and not what the hook serves (320 of 539 against 316), and they
  would triple its index build on every machine and re-embed every corpus.
- `high` serves more rows per prompt than `lean` (8.7 against 5.4). A wider row-count rule
  brings it to `lean`'s volume and finds 359 of 539 in the hook instead of 369. Left as it is.
- `high` turns away fewer technical-but-unrelated prompts than `lean` on hippo's own corpus
  (8 of 12 against 11), as before this release.
- The 8B was not re-measured. It keeps description rows and its v1.48 calibration.
- The 30-candidate rerank on `/hippo:recall` and the MCP `recall` tool is unchanged and was
  not re-measured on the released configuration.

**Contributors.** Three benches: `bench/space_calibration.py` (one space's floor, gate, count
rule and band, explicit and hook mode, with probes and replayed prompts), `bench/mmr_eval.py`
(the re-cut on near-duplicate clusters), and `bench/high_eval.py --phase2 --lean-only` (the
lean arms without loading a model). Commands are in `bench/README.md`.

## v1.48.0 — 2026-11-25 — "Retrieval profiles"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**,
so nothing re-indexes. One opt-in feature: a machine can now say how much model it spends on
recall. `lean` stays the default and recalls as it did.

**Operator action: none required.** A machine that sets no profile is on `lean`, and nothing
about `lean` changed. `hippo setup --profile` and `/hippo:doctor` mention `high` only on an
Apple Silicon Mac with at least 64 GiB of memory, and only as an offer: no profile is changed
for you and nothing downloads until you run the fetch with `--yes`.

**New**
- **Retrieval profiles: `floor`, `lean` (default), `high`.** One switch per machine, kept in
  the plugin's `model.json`; `HIPPO_RETRIEVAL_PROFILE` overrides it for one process.
  `hippo setup --profile` shows the active profile and what it serves here,
  `--profile <name> --yes` writes it, `--profile --off --yes` removes it. `floor` is
  keyword-only recall, the same as `HIPPO_DISABLE=dense`. `/hippo:doctor` gains a
  `retrieval_profile` line.
- **`high`: Qwen3-Embedding-4B through MLX, on Apple Silicon, served by warm recall only.**
  Four steps, each yours to run: install `plugin/requirements-high.txt` into hippo's venv,
  `hippo setup --profile high --fetch --yes` (about 5 GB), `hippo setup --profile high --yes`,
  `hippo setup --warm --yes`. The session's warm server keeps a second index (`high/`) beside
  the usual one and serves from it once it has caught up. The spawned recall hook is
  untouched: on every profile it serves the `lean` index with the `lean` model. When `high`
  cannot serve (not an Apple Silicon Mac, no MLX, weights missing, a model that failed to
  load, the `high/` index still catching up, warm recall off) recall serves `lean`. Nothing
  raises, nothing blocks a prompt and recall never downloads; doctor's line says which case
  applies.
- **`/hippo:recall` and the MCP `recall` tool on `high` rerank the top 30 candidates** with
  Qwen3-Reranker-0.6B, then cut to k. Warm recall does not rerank unless `HIPPO_RERANK=1`,
  on `high` as on every other path.
- **The 8B is a knob.** `HIPPO_HIGH_EMBED_MODEL=Qwen/Qwen3-Embedding-8B` (or `high_embed_model`
  in `model.json`) selects Qwen3-Embedding-8B: a 7.8 GB download and 7.8 GB per warm server
  against the 4B's 4.1 GB.
- **The high space is calibrated, and doctor says so.** Dense floor, corroboration gate and
  row-count rule for the 4B (0.42; 0.60/0.60; band 0.12, wide 0.14) and the 8B (0.40;
  0.50/0.48; band 0.11, wide 0.12), each measured on three corpora. `/hippo:doctor` gains a
  `high_space_calibration` line on the high profile, and `hippo eval --floor-sweep` also
  sweeps inside the high space there (`floor_sweep.high.json`). A truncated width
  (`HIPPO_HIGH_EMBED_DIM`) is not calibrated, on purpose: neither 1024 nor 2048 added a hit
  over the full width, so doctor warns while one is set and says to unset it.
- **`python -m bench.profile_ab`**: `lean` against `high` on your own corpus in one command,
  the 8B included when its weights are on disk. The report carries counts and timings only.

**Measured, on hippo's own corpus (108 memories, 38 questions, top 10).** This is one corpus
on one machine.
- `lean` finds 33 of 38 (MRR 0.57). `high` finds 31 (MRR 0.59): it does not yet beat `lean`
  at finding the right memory, and what it finds it ranks higher.
- With the 30-candidate rerank that `/hippo:recall` and the MCP tool run on `high`: 34 of 38
  (MRR 0.60), the only setup that serves today and beats `lean`. It takes about 2 seconds,
  which is why the per-prompt path does not do it.
- The warm reranker raises `lean`'s ranking (MRR 0.62) and lowers `high`'s (0.57), so it is
  off by default on both.
- The 8B finds 34 of 38 in plain recall (MRR 0.60) and no more than the 4B where `high`
  serves: the prompt hook reads the same on both, and the 30-candidate rerank reads 33 of 38
  on the 8B. So the 4B is the default.
- In the prompt hook every embedder reads 26 of 38 by the strict measure, because 7 of the
  38 questions expect a memory that is already on the always-loaded floor, which the hook
  never repeats. Counting those as found: `lean` 32, `high` 33.
- On 300 replayed prompts `high` injects on 227 and `lean` on 229. With the gate `high` was
  first calibrated at (0.48/0.46) it injected on 271; the gate was moved to 0.60/0.60, which
  changed no test-set result on any of the three corpora. Whether the 44 prompts it stops
  were wanted is not known: replayed prompts carry no labels.
- Memory: 4.1 GB per warm server for the 4B, and 0.6 GB more for the reranker when it is on.

Evidence, all dated 2026-11-25 under `planning/`: `HCR-3.evidence`, `HCR-3.count.evidence`,
`HCR-3.8b.evidence`, `HCR-3.hook-gaps.evidence`, `HCR-4.evidence`, `HCR-6.evidence`,
`HCR-6.8b.evidence`. The rulings are in `planning/ROADMAP.retrieval.yaml`.

**Not shipped.** A personalized-PageRank graph lane was built, measured flat to worse against
the 1-hop pull over both indexes, and removed (`planning/HCR-5.evidence.2026-11-25.json`).
The 1-hop pull is unchanged.

**Known and not changed.** `lean`'s row-count rule costs the starter packs' test set 5 of 32
questions in the prompt hook (29 with `HIPPO_SIGNAL_COUNT=0`, 24 with the rule on), all of
them multi-hop. A six-row cap restores 2 for 10% more rows per prompt. The owner ruled to
leave it until it is read on the two field corpora the rule was calibrated on.

**Contributors.** After a change, a rebase or a conflict fix, run the test files the diff
reaches; the full suite is the exception (`CLAUDE.md`, `CONTRIBUTING.md`).

## v1.47.0 — 2026-11-14 — "The floor diet as one list"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**,
so nothing re-indexes. One feature and two fixes, all to the floor diet (NAT-3): a long diet
can be reviewed as one list and applied by one verdict. v1.46.1 said of the diet: "A
reviewed batch for the diet is not built: one yes per write is a standing rule, and changing
it is the owner's call." The owner made that call, on 2026-11-13 and 2026-11-14, after a
diet of 72 demotions was worked on emgl's floor (16,334 bytes, target 7,680): 14 answered
one at a time, then 58 approved as one list a session showed and applied one
`hippo tend apply` at a time.

**Operator action: none required.** A corpus that declares no `budgets.floor_bytes` sees no
change: no review, no record, no new key in its tend state. The single-item verdict is
unchanged too: the same `hippo tend apply floor:diet:<name> --verdict demote`. Its queue
changes in one case, a diet line the tend state keeps (below). With a budget declared, things
you may notice:
- **`hippo doctor` starts the diet at `hippo tend diet`**, not `hippo tend next --kind floor`.
- **A floor item names the other memories on its line** when the line points at more than one,
  and `hippo tend show floor:diet:<name>` prints the line itself.
- **A diet line you hold, snooze or skip is replaced in the list by the next one.** Before, a
  held line still counted toward the target, and when it covered what was left `hippo tend`
  showed no diet item while the floor stayed over its target.

**The rule, amended.** hippo's corrective writes are per-item and agent-gated: one verdict,
one write, never autonomous. From this release a batch is allowed in one shape only: one
verdict over an enumerated set the user was shown, applied by the digest of that list, so
nothing is applied that was not listed and nothing runs by itself. The floor diet's reviewed
list is the one that exists. There is still no apply-all; no hook, schedule or other verb
calls it; and no other `hippo tend` kind has a list form. The wording is in `CONTRIBUTING.md`,
the pull request template, the tend skill and the roadmap's guiding invariants; the ruling is
V2Q-35 in `planning/ROADMAP.v2.yaml`, beside V2Q-1 and V2Q-20, which allowed a reviewed
changeset for graduates, format rewrites and folds.

**New**
- **NAT-3 — the floor diet as one reviewed list, applied by its digest.**
  `hippo tend diet` (the tend tool's `action='diet'`; `hippo tend show floor:diet` prints the
  same) is the review. It prints every demotion the batch would make, in the diet's order,
  each with its evidence and the floor line itself; then what a batch never takes, each with
  its line and any other pointer on it; then where the floor would end against its target and
  budget, and a digest. It writes nothing in the corpus.
  `hippo tend apply floor:diet --verdict demote --digest <digest>` (the tool's
  `action='apply'`, `id='floor:diet'`, `verdict='demote'`, `digest`, `except`) is the one
  verdict. It demotes the lines that review listed. `--except <name>,<name>` leaves some on
  the floor.
  - **The digest** is 12 hex characters binding the sha256 of the floor's bytes (the outbox's
    floor copy when there is one) and the listed names in order. The verdict is refused when
    the digest is not the last review's, or when `MEMORY.md` is no longer the bytes that were
    reviewed, so a digest is spent by the first line it removes. A name after `--except` that
    the review did not list refuses the whole verdict: a typo cannot demote the line it was
    meant to spare.
  - **Each line is judged again as its turn comes, and skipped, never forced.** A line is
    demoted only if the floor is still over its target and the diet still proposes the line as
    safe: it loses no recall hit, its replay is finished, it is not too new, and its text is
    still the reviewed text. The answer names every skipped line and why, says where the floor
    ended against the target and the budget, and names what the diet proposes next. A failure
    part way through is a named skip too, so the answer always counts the lines that did go.
  - **Never in a batch:** a "wait" or "keep it" item, and a line that points at more than one
    memory. The diet weighs the first pointer on a line; the others have no use count and no
    replay, so a batch that took the line could lose their recall hits unseen. The review
    shows these lines and what is on them, and each takes its own `demote` on its own id.
  - **The list is built by weighing the floor again after each line**, which is the sequence
    the one-at-a-time path serves. Trim-safety is judged against the floor a pointer sits on:
    a demoted memory stops collapsing onto its floor line and competes for the hook's slots.
  - **A line the tend state keeps is planned around.** A held, snoozed or skipped line stays
    on the floor and the review lists the next line in its place; a hold placed after the
    review is honoured by the verdict.
  - **The review records its digest, the floor's hash and the listed names** (no floor text)
    in the gitignored tend state, the file snoozes and holds live in. The review and the
    verdict finish the trim-safety replay before judging (`hippo tend` ranks at most 50
    prompts per call), so with a cold replay cache and the dense model they can take about a
    minute on a thousand-memory corpus.

**Fixes**
- **NAT-3 — a floor diet item names the other pointers on its line.** A floor line can carry
  more than one pointer (two or more links joined on one line). The diet weighs the first,
  and a demotion removes the whole line, so the others leave the floor with it; the item
  described one pointer and the demotion answered about one. Now the item's evidence names
  the others ("its line also points at 1 other memory, which leaves the floor with it:
  <name>"), `hippo tend show floor:diet:<name>` and `hippo tend next` print the literal line a
  demotion removes, and the demotion's answer names what left the floor with it. A line of one
  pointer reads as before.
- **NAT-3 — the floor diet proposes past a line the tend state keeps.**
  `hippo tend hold floor:diet:<name> --reason "<why>"` is how a line is kept on the floor
  whatever its use count says. The diet did not read the tend state, so a held line still
  counted toward the target. On a fixture (floor 535 bytes, target 515, one diet item), after
  the hold the queue was empty and the floor still 535 bytes. Now a held, snoozed or skipped
  line stays a queue item, filed as it was, and takes no bytes off the floor in the diet's
  plan: the next line is proposed in its place, in `hippo tend` and in the review alike.
  `hippo tend release floor:diet:<name>` brings it back. The test covers hold, snooze and
  skip, and failed on all three before the change.

**Why skip and not pin.** Between a review and its verdict the trim-safety judgments can
move. The replay judges the newest 200 prompts, and the reviewing session's own prompts enter
that window: on the diet worked on emgl on 2026-11-13, three approved demotions had become
lines that lose a recall hit by the time they were applied, and one pointer went safe,
unsafe, safe again in one session. A batch could have been pinned to the rankings the review
used. It is not, for three reasons. A prompt on which the hook reached a memory only through
its floor line is evidence whichever session typed it. A skip costs a second, shorter review;
a forced demotion costs a recall hit nobody is told about. And pinning the rankings would not
pin the judgments, because they also depend on the floor, which the batch changes line by
line. A fixture shows that last one with no new prompt at all:

| With lanes declared: eight habits on the floor that all match one recorded prompt | lines proposed as safe |
|---|---|
| `hippo tend` (each line judged against the floor as it is) | 8 |
| `hippo tend diet` (the floor weighed again after each line) | 4, and 4 shown as "keep it" |
| the one-at-a-time path, taken to its end | 4, then "keep it" |

Once four are demoted they hold the behavior lane's four slots, and each of the other four
loses that hit. Another test drives the one-at-a-time path on a copy of its fixture and
compares the two floors byte for byte.

**Measured** on fixtures only. A corpus of 14 floor pointers (one line carrying two, one
journal, one memory saved that day), budget 800 bytes, target 750, floor 1,977 bytes; run
again on this release's code, with the same output:

| step | listed | demoted | skipped | left out | floor after |
|---|---|---|---|---|---|
| review 1 (the two-pointer line shown as not in the batch) | 9 | | | | would be 744 B, 6 B under the target |
| a prompt typed after the review reaches the journal only through its floor line | | | | | |
| verdict 1 with a misspelt name after `--except` | | 0 | | | refused, 1,977 B unchanged |
| verdict 1, one name left out | | 7 | 1 (it now loses 1 recall hit) | 1 | 1,012 B, 262 B over the target |
| the same digest again | | 0 | | | refused: the floor changed |
| a hold on the left-out line, then review 2 | 2 | | | | would be 738 B |
| verdict 2 | | 2 | 0 | 0 | 738 B, 12 B under the target |

At a thousand memories, 150 floor pointers and 200 replayed prompts (BM25 only), a review
that lists 92 demotions takes 2.6 s with a cold replay cache and 1.1 s warm, and the verdict
1.3 s. Those timings are from the build of the list and were not run again for the release.

**Limits, stated**
- **Not run on a live corpus.** The reviewed list has only met fixtures. The counts from the
  diet on emgl are what prompted it, not a measurement of it: that diet was applied one line
  at a time, before the list existed, and emgl's floor budget was declared on 2026-11-14 once
  that floor was under its target.
- **The other pointers on a line are named, not weighed.** A line that carries more than one
  stays out of every batch and takes a single verdict; nothing replays the others. On a floor
  with many such lines the list alone will not reach the target. How many of emgl's floor
  lines are such lines is not counted.
- **`hippo tend`'s own list is unchanged**, so with lanes declared it can show a diet line as
  safe that stops being safe once earlier lines go (the table above). The review is the
  accurate one, and a single `demote` on a line that has come to read "keep it" is still
  accepted, as before.
- **Which cause moved the three judgments on emgl is not established:** the reviewing
  session's prompts, the diet's own demotions, or both. That corpus was not examined.
- **Only the last review is kept.** A second `hippo tend diet` replaces the first's digest.
- **A verdict that skips every line still exits 0.** It ran; the answer says nothing was
  demoted and why.

## v1.46.2 — 2026-11-13 — "A floor diet that leaves room"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**,
so nothing re-indexes. Two fixes to the floor diet (NAT-3). Both were found by running the
diet on a copy of emgl's corpus with its real prompt history, which v1.46.1's measurement did
not have, and because of them the floor budget was not declared on that corpus.

**Operator action: none required.** A corpus that declares no `budgets.floor_bytes` sees no
change. With one declared, things you may notice:
- **`hippo tend` lists floor items while the floor is within its budget.** The diet now runs
  to a target under the budget (a sixteenth of it), so a floor inside that room gets the
  demotions that restore it. `"floor_headroom_bytes": 0` beside `floor_bytes` puts the
  stopping point back on the budget.
- **Some floor items say "wait: too new".** The memory is younger than the window its use is
  counted over; the evidence line gives its age. `demote` still works on it.
- **Doctor's floor budget line says more.** Within the budget but inside the room: `ok`, the
  bytes to spare, and the command for the next line. Over the budget: where the diet ends.

**Fixes**
- **NAT-3 — the floor diet does not call a new memory "least used".** The diet orders floor
  pointers least used first, counting the prompts that named a memory and the Read opens over
  the span the usage ledgers hold. A memory created inside that span has had less time to be
  used, so it sorted to the front for being new. Now a pointer whose memory is younger than
  the span the ledgers hold, and never less than seven days, is not proposed on its use
  count: it is listed after every pointer judged on a full span (and before the pointers that
  lose a recall hit, which stay last), its item says "wait: too new to judge on use", and its
  evidence line gives the age and the bar it is under. A memory's birth is the commit that
  first added its file, read for the whole corpus by one `git log` (about 0.26 s on a
  repository of 5,728 commits), only when the floor is over its target. A file git does not
  date (a corpus outside git, a gitignored corpus, an unshipped outbox copy) is dated by its
  last change.
- **NAT-3 — a finished floor diet leaves room for the next floor pointer.** The diet stopped
  at the budget, so within one line of it. The gate reports a finding when a change leaves the
  floor over its budget and bigger, and `hippo ship --yes` refuses on a finding, so the first
  save that added a floor pointer after a finished diet was refused. Now the diet runs to the
  budget less a headroom: a sixteenth of the budget by default (512 of 8,192), or the new
  optional key `"budgets": {"floor_headroom_bytes": N}`, a whole number from 0 to under
  `floor_bytes`. Only the diet reads it. The gate is not changed: it judges against
  `floor_bytes` alone, and a change that holds or shrinks a measure still passes.

**Measured** on a copy of emgl's corpus with `"budgets": {"floor_bytes": 8192}` declared: a
floor of 22,140 bytes, 150 floor pointers, usage ledgers holding 4.5 days.

| | v1.46.1 | v1.46.2 |
|---|---|---|
| demotions proposed | 103 | 118 |
| of the first 41, memories first committed inside the ledger span | 11 | 0 |
| of the first 63 | 16 | 0 |
| of all proposals | 23 | 0 |
| floor when the diet is finished | 8,152 B | 7,601 B |
| room under the budget | 40 B | 591 B |
| floor pointers left | 47 | 32, 23 of them the new ones |

A floor pointer add on that corpus is 100 to 230 bytes, so 591 bytes is two to five adds.
v1.46.1's entry gave 95 demotions ending at 8,120 bytes, from a run with no prompt history
(200 synthetic prompts). The v1.46.1 column above is the same code with the real history.

**Limits, stated**
- **Not run on a live corpus.** The counts are from a copy, and each memory's birth was read
  from the real repository's history, because the copy's own history is two commits.
- **The defaults are from one corpus.** Seven days, and a sixteenth of the budget. With the
  headroom, one save over the target brings one demotion proposal.
- **The age bar follows the ledgers, up to the 30-day window.** On a quiet corpus whose
  ledgers hold all 30 days, a new memory waits 30 days before its use count is read.
- **A corpus whose whole history is younger than the bar** (imported this week, or a shallow
  clone) has every floor pointer wait. It errs toward proposing nothing.
- **Outside git, a memory is as old as its file's last change,** so editing a memory makes its
  floor pointer wait again.

## v1.46.1 — 2026-11-13 — "Follow-ups from the estate install"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**,
so nothing re-indexes. Two fixes for defects found while v1.45.0 was installed across an
estate of four repos, and one measurement that changed no code.

**Operator action: none required.** Things you may notice:
- **A doctor error about a dream edge whose source memory is deleted goes away** after the
  next `hippo dream` pass, which adds one line to the tracked `dream-ledger.jsonl`. Commit
  that file the way you commit the corpus.
- **`hippo setup --conventions --yes` says where it wrote.** On a corpus that saves to the
  outbox it writes the outbox, and `hippo ship` carries the file.

**Fixes**
- **DRM-7 — a memory deleted outside the archive retires its dream edges.** A memory file
  removed by a plain delete (a fold commit, a hand `git rm`) left its applied dream edges
  active in the ledger with no stamp on disk, which doctor reports as an error naming each
  edge. Now the promote move and every link pass on a trusted corpus retire an active edge,
  with the cause `source-deleted`, when its source memory is in neither the corpus,
  `archive/` nor the outbox and no readable memory file carries its stamp. A source that is
  still there but lost its stamp is left to `hippo dream --retire-ghost`, as before. On a
  copy of emgl's corpus the one such edge is retired by the first pass and doctor's line
  reads clean (102 stamps reconcile).
- **GAT-4 — the conventions refresh lands where the corpus's write path says.**
  `hippo setup --conventions --yes` wrote the resolved corpus dir whatever the corpus asked
  for: with `write_path: "outbox"` it changed the tracked `CONVENTIONS.md` in the working
  tree, from a linked worktree it changed the main checkout's tracked file, and `hippo ship`
  ignored a `CONVENTIONS.md` in the outbox. All four estate repos hit it on v1.45.0. Now:
  - with the outbox honoured, `CONVENTIONS.md` (and `CONVENTIONS.local.md`, when lines move)
    are written to the outbox and `hippo ship` carries them, classified like a memory (new,
    waiting, stale, held, landed). The working tree is not touched. A conventions file in
    the outbox that hippo did not record writing is held and never written over;
  - from a linked worktree with a direct write path, the worktree's own corpus dir is
    written, never the main checkout's;
  - a plain checkout with a direct write path is unchanged.
  Doctor's conventions line reads the outbox copy when hippo wrote one and says it is there
  until `hippo ship`.

**Measured, not changed**
- **The floor diet at emgl's size.** On a copy of emgl's corpus with
  `"budgets": {"floor_bytes": 8192}` declared, `hippo tend` proposes 95 demotions, one floor
  line each, and applying all 95 takes the floor from 22,140 to 8,120 bytes. Each
  `hippo tend next --kind floor` and each apply takes about 0.15 s once the trim-safety
  replay is cached; with 200 prompts to replay, the first four calls take 5 to 7 s each. The
  machine time is under a minute; the cost is 95 separate yeses. In outbox mode the 95
  removals ship as one commit. The copy had no real prompt history (the replay ran on 200
  synthetic prompts and flagged none), so which lines are safe to demote on the live corpus
  is not measured here. Two things to know before declaring the budget: `budgets` is not a
  consent-sensitive key, so it takes effect on merge with no `hippo trust policy --accept`;
  and while the floor is over the budget, `hippo ship --yes` refuses any ship that makes the
  floor bigger (a ship that removes at least as many bytes as it adds passes). A reviewed
  batch for the diet is not built: one yes per write is a standing rule, and changing it is
  the owner's call.

## v1.46.0 — 2026-11-13 — "Recall that reaches its memories"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**,
so nothing re-indexes. Five items of the road to v2.0.0 (amendment 2, added under the owner's
delegation of 2026-11-13) and six fixes. **OWN-5 is not in it:** it was built and measured,
and its gate missed. Every gate this release measured and missed is stated below with its
number.

**Operator action: none required.** One opt-in is new (below). Things you may notice:
- **The prompt hook's block is shorter.** The first row keeps its description; later rows'
  descriptions are cut at a word boundary, the "already in floor" line names three memories,
  the "already surfaced this thread" line gives its count, and a session's later blocks carry
  a shorter header. Which rows are served does not change. `HIPPO_HOOK_COMPACT=0` restores it.
- **A journal can be served without being named**, on a corpus that declares `journals`, when
  it leads every candidate for the prompt and has evidence of its own. At most one per
  prompt, as an extra row. `HIPPO_JOURNAL_SIGNAL=0` turns it off.
- **Doctor says more:** how many memories are withheld from recall and by which route, and
  how many hard-set rows pin a memory that no longer exists.
- **`hippo init`, `bootstrap` and `audit`** in a terminal now name `/hippo:setup` and
  `/hippo:doctor`, the skills that carry those flows.

**Consent**
- **OUT-5 — consent for the bytes a session wrote on this machine (opt-in).** hippo's setup
  links Claude Code's native memory directory into the corpus, so a session's own memory
  writes land in a trusted corpus with no consent recorded and wait for `hippo trust review`.
  On two estate corpora that was 67 withheld memories, none of them written by a hippo verb.
  With `"consent": {"session_writes": true}` in `hippo.json`, accepted on the machine with
  `hippo trust policy --accept`, the file-tool hooks record a per-file consent for the bytes a
  session's own Write, Edit or MultiEdit left in a memory file, by content hash, when: the
  corpus is already trusted; the file was absent or consented before the write; the bytes on
  disk are exactly the ones the tool call produced; the call was not made in a subagent; and
  the bytes pass the secret and threat lints a review gates on. Bytes from a pull, merge,
  checkout or shell redirect, an edit over unconsented bytes, and a subagent's write still
  wait for review. `hippo trust status` names every memory consented this way, and the daily
  rollup counts grants and holds. A corpus without the key, or with it not accepted, is
  byte-identical. Claude Code's native loader already reads these files with no gate; this
  changes only what hippo's own recall injects. Measured on scratch copies of emgl: 0 of 4
  withheld after native-path and repo-path writes and edits with the key on; the trust file
  byte-identical with the key off; pulled bytes still withheld. **Short of its gate as
  measured:** the hook-cost bound (p95 under 20 ms added outside a memory dir) read +72 and
  +101 ms under a load average of 60 to 150, where the base hook's own p95 is over 1.2 s; the
  bash fast path is unchanged.

**Recall**
- **HOT-13 — a journal admitted by its own signal.** Of emgl's 31 hard-set rows that expect a
  journal, the journal leads the fused candidates in 3; the rest rank past the fifteenth
  candidate, which no admission reaches. Such a leading journal is now served beside the
  prompt's rows. emgl hook-mode hard-set recall@10 0.495 → 0.524 (gate 0.52), Skyline 0.60 →
  0.68, hippo unchanged; journals are 1.2% and 3.1% of served rows; median rows unchanged.
  **On a second, later copy of emgl's corpus it reads 0.467 → 0.495, under the gate.**
- **HOT-14 — characters per prompt.** emgl 1,455 → 982 per injecting prompt (gate 1,000),
  Skyline 1,296 → 888, hippo 1,456 → 989, with the hard sets unchanged and no visible row name
  lost. More rows fit in full: 3.5 → 4.1 per prompt on emgl.
- **OWN-4 — a promoted lesson keeps its place at home.** The fused index (project, user and
  private tiers, an accepted outbox copy, a named digest section) laid out its dense rows so
  that every tier after the first was misread: a promoted lesson's description was scored as
  a body chunk. And a promote put a lesson recalled on demand onto the user tier's floor. Both
  are fixed; ten promoted lessons on emgl keep their explicit rank and fused score (10 of 10,
  3 of 10 before).
- **HOT-15 — speed on the largest corpus.** Explicit recall embeds the query once (the section
  pass reused nothing), one staleness scan walks history once instead of once per chunk of
  paths (emgl: 67 to 210 s → 1 to 12 s cold, the same verdicts, and a scan cut short by its
  timeout or output cap now says how many memories it did not check), and a long-lived process
  stops re-parsing unchanged memory files and the link cache on every prompt (warm hook p50
  278 → 150 ms). Results are byte-identical on three corpora. Explicit recall p50 on emgl,
  interleaved on a quiet machine: 249 ms in v1.44.0, 447 ms in v1.45.0, 261 ms now (the gate
  is within 20 ms of v1.44.0's). Under heavy load the same comparison read 105 to 157 ms apart,
  so on a busy machine expect it to stay slower than v1.44.0.

**Not shipped**
- **OWN-5 — promotion proposals for a lesson with no twin.** Built and measured: sibling
  corpora gained 0 of the ten probe answers against a bar of 5. 66 lessons qualify on emgl
  and 6 of the ten probes are among them, but the telemetry window spans three days, so every
  qualifier ties and none of the probes was in the first twelve proposals. It stays out until
  a longer window can be measured.

**Fixes**
- The episode record keeps the rows a prompt served apart from the names it collapsed
  (`served_names`); injection precision, co-recall pairs and the capture seed read it. On
  emgl a record named 24.7 memories of which 8.1 were served.
- The floor lint that reports a floor line an always-loaded rule already says reads bare
  pointers (on emgl's floor: 0 → 141 lines read).
- A fused recall keeps each row's "indexed @sha" mark.
- Promoting a memory with a bare floor pointer in outbox mode leaves `hippo ship`'s floor plan
  shippable.
- `hippo init`, `bootstrap` and `audit` name the live skills, and their use is counted.
- Doctor counts hard-set pins that no longer resolve (emgl: 2 of 105 rows, 1 with no pin left).

## v1.45.0 — 2026-11-13 — "Fewer rows, each earned"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**, index schema still **8**,
so nothing re-indexes. Three derived files may appear beside the index (a section sub-index, a
citation-binding sidecar, a ledger cache); each is gitignored and rebuilt from the corpus.
Sixteen items of the road to v2.0.0 and seven fixes. Cut from `main` on the owner's word, like
the two releases before it. **Three 1.x items are not in it and move to v2.0.0:** TND-4
(batched acknowledgement), OUT-4 (consent that travels with the bytes) and PLT-3 (two platform
receipts). Six gates are open and named in the ledger; the ones this release measured and
missed are stated below, each with its number.

**Operator action: none.** Things you may notice:
- **The prompt hook serves fewer memories.** A prompt with a weak match gets at most five
  rows, each with evidence of its own; a prompt with a strong match still gets up to ten.
  Explicit recall is unchanged. `HIPPO_SIGNAL_COUNT=0` restores ten rows. A BM25-only install
  is unchanged.
- **A floor written as bare names is read again.** If `MEMORY.md` lists memories as
  `- name — text` with no markdown link, hippo did not see those pointers; it does now. The
  first SessionStart after the update will report the floor's pointer set as grown.
- **Three dream tiers are deprecated.** Reverse replay no longer runs in a discovery pass.
  The generative tier and de-parasite, which only ever ran when asked for, print one line
  saying they go at v2.0.0. `hippo dream` with no flags does what it did.
- **Doctor says more.** New lines for the citation binding, the dream tiers, evidence anchors
  (a count, never a warning), and, where they apply, the ledger, the floor budget and the
  corpus's `CONVENTIONS.md`. On a corpus whose `CONVENTIONS.md` came from an earlier release
  the conventions line warns until `hippo setup --conventions --yes`.
- **`hippo tend` lists more kinds.** Lessons another trusted corpus also keeps (`promote`),
  path-scoped rule proposals (`rule`), a memory that disagrees with a rule, floor lines an
  always-loaded rule already says, and, with a floor budget declared, floor demotions.

**Recall**
- **HOT-8 — an injection count that scales with signal.** The hook served ten rows whenever
  it served any. Now, when the prompt's best cosine clears the dense floor widely, up to ten
  rows are served as before. Otherwise at most five are, and a row is served only when its own
  cosine is close to the prompt's best, or it ranks in the top ten of both the dense lane and
  a lexical lane, or its description shares three of the prompt's terms. The best-ranked row
  and any memory the prompt names are always served. A row cut this way is not named on the
  overflow line. The roadmap entry asked for one margin per query and at most three rows;
  measured, that took the largest estate corpus's hook-mode hard-set recall@10 from 0.476 to
  0.419 or lower, because with recall lanes on the first rows are behavior rows, so the count
  is decided per row and the cap is five (owner ruling, 2026-11-13).
  Measured on three corpora, hook mode, dense, before and after: hard-set recall@10 0.875 →
  0.875, 0.476 → 0.467 and 0.60 → 0.60; median rows per injecting prompt 10 → 5, 10 → 5 and
  8 → 3; characters per injecting prompt 1,761 → 1,444, 1,988 → 1,399 and 1,572 → 1,296.
  **Short of its gate, stated plainly:** the largest corpus's characters per injecting prompt
  read 1,399 against a bound of 1,000. The daily rollup now counts rows served per injecting
  prompt, and doctor's recall-lanes line reports the median. The floor sweep records, per
  corpus, how far under the best cosine the expected memory sits, and doctor warns when the
  configured band is tighter than that.
- **HOT-11 — folded digest sections are recall units.** In a file matching `fold_digests`,
  each `### <name>` section is indexed on its own, in a sub-index beside the main one: the
  main index gains no row and no schema bump, and existing memories rank exactly as before.
  `hippo recall` and the recall tool list up to five matching sections after the memories,
  shown as `name (digest.md:LINE)`; a query no memory answers stays unanswered. The prompt hook
  shows a section only when the prompt names it. On the largest estate corpus (1,293 sections
  in 85 digests) a 30-question probe set went from 0.00 to 0.80 recall@10, and the hook's
  output over 369 replayed prompts is byte-identical. The upgrade embeds only the new rows,
  over a few SessionStarts, and recall never drops to BM25-only while it does. **Short of its
  gate:** a cold full build there costs 27% more CPU (21% more wall time) against a bound of
  25%. Explicit recall there takes about 200 ms longer per call.
- **LDG-1 — a cited tracker id shows its status, dated.** A corpus that commits a mirror of
  its tracker declares it under `ledgers` in `hippo.json`. A recall row that cites an id then
  ends `· <ID> <status> (snapshot <date>)`, at most two ids per row. hippo reads the committed
  file line by line into a derived cache, for a trusted corpus only, and never calls the
  network or writes to the tracker or a memory. A corpus with no ledger is byte-identical.
- **GP-S4 — `hippo recall --for-issue <ID>`, and the issue admission.** The verb lists the
  memories that cite an id as a whole token, under the id's status. In the prompt hook, a
  journal the lanes would withhold is let through when it cites an issue id the prompt names;
  it still has to rank. **Measured, and it does not do what it was moved forward for:** it
  recovers none of the hard-set rows the lanes cost in v1.44.0, because none of those
  journal-only rows names an issue id.
- **Floor pointers may be bare names.** hippo's floor readers recognised a pointer only as a
  markdown link. A list item that starts with a memory's name and a separator, where that
  memory exists, is now a pointer too; hippo still writes the link form. On an estate floor
  of 147 bare lines, the readers went from seeing 0 pointers to 141, and prompts that served a
  floor memory as an ordinary row went from 303 of 340 to 0. Not a roadmap item.
- **The tokenizer skips its per-character check for ASCII tokens.** Identical tokens, about
  seven times faster (4.4 s → 0.6 s of CPU over a thousand-memory corpus's text). Not a
  roadmap item.

**Tending**
- **TND-3 — evidence anchors, report-only.** An anchor is an identifier a memory names that
  also occurs in a file it cites. A memory whose cited file changed without touching its
  anchors would be "quiet". Doctor counts them and `hippo staleness --anchors` lists them with
  the evidence. **The gate missed, so arming is unchanged:** replayed on the held-out half of
  441 real graduate verdicts, 7.3% would have been quiet (the gate asks for 50%), with 2.3% of
  fix and demote verdicts suppressed (bound 5%). An anchor was touched on 89% of graduated
  memories' drifted paths.
- **FMT-2 — the index derives each memory's citation binding.** `build_index` derives the
  cited paths from the body into a sidecar, and staleness, the first-touch reminder,
  `recall --for-diff` and the review packet read it when it is current for that exact text;
  writers still write frontmatter. A plugin update that changes the extractor no longer
  queues one re-derivation per memory. On the largest estate corpus 6 of 1,073 staleness
  verdicts differ (0.56%, bound 1%). A path only frontmatter carries, which the body no longer
  names, stops arming. `HIPPO_INDEX_BINDING=0` restores frontmatter-only.
- **NAT-3 — a floor diet.** With `budgets.floor_bytes` declared, tend's floor kind proposes
  one demotion at a time (the pointer line leaves `MEMORY.md`; the memory stays and recall
  still finds it): non-behavior pointers first, least used first, each with a replay that
  says whether removing it loses a recall hit. Two corpora reached 8,192 B with no lost hit;
  the largest corpus's proposals reach 8,137 B once its bare-name pointers are read.
- **OWN-2 — promotion as a tend kind.** A lesson another registered, trusted corpus also
  keeps is proposed for the user tier; the same rule reading differently in two corpora is
  shown as a diff, with `adopt`, `distinct` or `promote`. Only the corpus being tended and
  the user tier are ever written. **Short of its gate:** a lesson that lives in one corpus
  only has no twin and is never proposed, so siblings gained none of the ten probe answers.
- **RUL-8 — a memory that disagrees with a rule.** A deterministic text check pairs a
  behavior memory with a rule section that shares most of its words but differs in its
  directive (ask or run, always or never, before or after), and queues it as a contradiction
  item. Nothing picks a winner, and hippo never edits a rule file. **Half its gate:** the
  known conflict is listed where its rule lives; its copy in a second corpus is not, because
  that corpus has no rule to compare against.
- **RUL-9 — promote-to-rule as a tend proposal.** When a feedback memory's first-touch
  reminders land under one path glob, tend shows the path-scoped rule file it would write and
  writes it on a yes.
- **RUL-10 — a floor line that restates a rule.** `hippo lint-floor`, doctor and tend report
  a floor line that an always-loaded rule already says. Informational; no gate judges it.
- **TND-7 — the scheduled-sleep offer.** When ten or more items wait and no sleep pass ran in
  a week, `hippo tend` names the command that prints a report-only schedule, once a day.
  hippo still installs no scheduler. A scheduled pass now refreshes a stale floor sweep.
- **GAT-4 — one versioned `CONVENTIONS.md`.** The plugin's copy carries a version stamp.
  Doctor says whether a corpus's copy is current, behind, or edited, and
  `hippo setup --conventions` previews the refresh; `--yes` applies it and moves a corpus's
  own lines to `CONVENTIONS.local.md`, which hippo never writes otherwise.
- **A merge item's supersede verdict clears its pair,** and **`done` on a hand-fixed link or
  floor item answers fixed** (the follow-up left open since v1.42.0). Not roadmap items.

**Dream**
- **SRF-7, the rest — dream is the linker.** Measured first, on three corpora: reverse
  replay, the generative tier and de-parasite each moved recall@10 by 0.000, and the last two
  have produced nothing in the field. They are off by default and deprecated; nothing is
  deleted before v2.0.0 (owner ruling, 2026-11-13). The linker's applied edges and recall
  output are unchanged. The dream tool's schema text shrank from 4,150 to 1,112 characters.

**Contract and runway**
- **CON-3, the draft — `STABILITY.v2.md`.** Every shipped surface is classified as frozen at
  v2.0.0, explicitly unfrozen, or a legacy name v2.0.0 removes; a test fails when a legacy
  name in the tree is missing from it. Nothing is frozen or unfrozen by this release.
- **OBS-8 — a nightly dense lane at 1,000 memories** with eight concurrent recalls. Its first
  real run is on CI after this release.
- **The warm-recall decider reads a large prompt in linear time.** With warm recall on, a
  180 KB pasted prompt spent 89 seconds in the hook before recall ran. Not a roadmap item.
- Three changes to tests and CI only: two wall-clock bounds moved to the slow lane, two tear
  scenarios moved to a sibling file, and CI tries a dependency install three times before it
  fails a lane (a dropped connection had failed one).

## v1.44.0 — 2026-11-12 — "Selective, and shippable"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, citation derivation still **6**, link cache still **6**; `stale.json` schema still
**1**. **Index schema is now 8** (was 7), so every corpus re-indexes once. Six items of the road
to v2.0.0 from [amendment 1](ROADMAP.v2.amendment-1.md), and one hook fix. Cut from `main` on
the owner's word, like v1.43.0. The eighteen 1.x items that are not built, and the rest of
SRF-7, move to a new v1.45.0 row in the ledger with their gates.

**Operator action: one, and only for a large corpus.** The index rebuild re-embeds every
memory, offline. Left alone it happens across SessionStarts in slices of about 15 seconds, and
recall runs BM25-only until it is done: a dozen or so SessionStarts on a corpus of about a
thousand memories, two to six on a hundred. `hippo build-index` in a terminal does it in one
pass (about nine minutes at a thousand memories). Things you may notice:
- **Recall lanes are opt-in.** Nothing changes until a corpus declares `journals` in its
  `hippo.json` (an empty list opts in with no journals). A corpus that declares nothing gets
  byte-identical hook output.
- **Hub damping is on for everyone.** A memory much of the corpus links to no longer rides
  along with almost every recall. `HIPPO_HUB_DAMPING=0` turns it off.
- **The outbox is whole.** With `write_path: outbox` accepted, tend verdicts stay out of the
  working tree too, and `hippo ship` lands the outbox as one commit on one new branch.
- **Doctor says more.** Two new lines, both always `ok`: why recalls ran BM25-only, and the
  share of hook-injected memories by lane beside each lane's share of the corpus.
- **`hippo dream` may name edges to review.** If earlier versions linked memories on a text
  mention alone, each apply pass now says how many, and how to list and revert them.

**Recall**
- **HOT-7 — recall lanes by kind.** Each memory gets a lane from what the corpus already
  declares: **behavior** (`type: user`, `feedback`), **fact** (`project`, `reference`),
  **journal** (files matching `fold_digests` or the `journals` globs). The index stores it. In
  the prompt hook, for a corpus that declares `journals`:
  - a journal is admitted only when the prompt names its id (`name`, `[[name]]` or `name.md`);
    a withheld journal takes no slot and seeds no expansion. Explicit recall is unchanged;
  - behavior memories take the first share of the slots and of the character budget (0.4 by
    default, `HIPPO_LANE_BEHAVIOR_SHARE`); unused share flows to the rest;
  - the daily rollup counts injected and fully rendered rows by lane.

  Replayed on the largest estate corpus's raw window: journals went from 14.4% of hook-injected
  rows to 0%, and behavior rows from 26.1% to 36.4%, twice their share of the corpus.
  **Short of its gate, stated plainly:** hook-mode hard-set recall@10 fell 0.029 there and 0.04
  on a second corpus, against a bound of 0.02. Almost all of it is hard-set rows whose only
  expected file is a journal, which the hook now withholds by design. On the second corpus the
  behavior share did not move: its behavior memories are all in its floor already, so they take
  no slot. The 14-day field gate has not run. The issue-join admission is not built.
- **HOT-9 — hub damping in neighbor expansion.** A linked neighbor's score is divided by the
  square root of its in-degree over the corpus median (no change at or below the median), and a
  memory enters by expansion at most once per session. Hard-set recall is unchanged on three
  corpora. The largest share of prompts any one memory rode by expansion alone fell from 9.1%
  to 3.6% on one corpus and from 2.2% to 0.9% on another.
- **OBS-11 — say why a recall ran BM25-only.** The hook records a reason beside the backend
  label: dense turned off, an index without vectors, a matrix that did not load, a tier without
  vectors, another model, the model not in the offline cache, the dense timeout, an error, or
  simply no memory clearing the dense floor. The rollup counts reasons, and doctor names the
  most common one over 30 days with what to do about it.

**The write path**
- **OUT-1, the tend half — every verdict that edits a memory edits its outbox copy.** With
  outbox mode accepted, a reverify, a demote, a typed edge, a re-derivation, a baseline heal
  and a dream edge all copy the memory up and edit the copy, and the tend queue reads the same
  view, so a decided item does not come back. Archive, promote's removal of its source and
  pack installs stay working-tree changes and say so. A withheld outbox file now shows in
  `hippo trust review`. A shadowing copy no longer recounts the corpus's lexical statistics on
  every prompt; it still costs some tens of milliseconds on a thousand-memory corpus.
- **OUT-2 — `hippo ship`.** It previews by default. `hippo ship --yes` writes one commit on
  one new branch off the local default-branch ref and stops: no push, no pull request, no
  fetch. HEAD, the index and the working tree are never touched. Each outbox file is **new**
  (ships), **same** (already landed), **stale** (the committed copy moved since: shown as a
  diff, never overwritten; `--drop` or `--mine` settles it) or **held** (a credential shape, a
  threat-lint class, or bytes hippo did not write here: the class is named, never the match).
  Deletions never travel. The floor ships as a replay of pointer adds and removes onto the
  committed floor, never as a file. Shipped copies stay recallable until the batch has landed
  and the checkout has it; the next `hippo ship --yes` then drops them and nothing is withheld.
  The repository's own git hooks do not run for this commit; hippo's gate judgment does.

**Dream**
- **SRF-7, the cofire floor — a completion edge needs an observed co-recall.** The linker
  applied a completion whenever a body named another memory, even when recall had never
  returned the pair together. It now needs any nonzero co-fire. `hippo dream --below-floor`
  lists the edges already applied below that, and `hippo dream --undo-below-floor` reverts
  exactly those, byte for byte. Nothing reverts them on its own. The rest of SRF-7 is not in
  this release.

**Hooks**
- **RWY-7 — the PostToolUse fast path reads a large payload in linear time.** Its
  duplicate-key check used a bash 3.2 pattern substitution that is quadratic in the payload: a
  180 KB Write took 25.6 seconds, past the hook's timeout, and now takes 0.4. Same check, as a
  glob. Not a roadmap item.

## v1.43.0 — 2026-11-12 — "Gates, receipts, an outbox"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still **6**;
`stale.json` schema still **1**. Fourteen items of the road to v2.0.0, most of them from
[amendment 1](ROADMAP.v2.amendment-1.md), which the owner ratified on 2026-11-12. The release
is cut from `main` as it stands, on the owner's word, so that the opened-after-recall
instrument starts its 14 days on an installed release: the recall-lane work in v1.44.0 is
gated on that data. The chartered "derived self-tending" items that are not built (TND-3,
TND-4, TND-7, FMT-2, OBS-8, the rest of SRF-7, CON-3's draft) move to v1.44.0 with their gate.

**Operator action: none required.** Nothing changes for a corpus that declares nothing new.
Things you may notice:
- **A new hook.** The plugin adds a `PreToolUse` hook on file writes. It warns when a write
  into the corpus pushes a floor or body budget further over; it never refuses unless the
  corpus's committed `hippo.json` asks and this machine accepted that. Sessions started before
  the update pick it up on restart.
- **Policy keys that need one yes per machine.** `write_path` and `gate` in `hippo.json` change
  what hippo does, and `hippo.json` arrives by pull, outside the consent fingerprint. Each is
  honoured on a machine only after `hippo trust policy --accept` there. Until then saves are
  direct and the gate only warns; doctor names what is pending.
- **Doctor says more.** New lines: opened-after-recall (always `ok`), the write gate, the
  outbox, the user tier's git posture, full attention costing context. The floor-calibration
  line is now a WARN when the recorded sweep is stale; `hippo eval --floor-sweep` refreshes it.
- **Two eval commands moved out of the plugin.** `hippo eval --calibrate` and
  `hippo eval --ab HIPPO_DREAM` print a pointer and exit 2; they run from a checkout
  (`bench/`). See [UPGRADING.md](UPGRADING.md).
- **A save can be refused for its floor line.** On a corpus that declares
  `floor_lint.max_line`, saving a `user` or `feedback` memory with no `hook` whose description
  would make an over-long `MEMORY.md` line is refused before anything is written. Pass a
  `hook`.

**Receipts**
- **OBS-10 — opened after recall.** The recall block ends with "read the file before relying
  on it", and PostToolUse already logs Reads. This joins the two: was an injected memory's own
  file opened later in the same session? Split by memory type; rolled up daily
  (`hook.injected_memories`, `opened.{opens, after_recall}`) so the rate outlives the ledger's
  rotation; a doctor line and `hippo outcome --opened`. Reads through the native memory path, a
  worktree copy, the private tier and the user tier are now recorded (they were dropped).
  Measured on three corpora's ledgers: 11 of 10,986, 4 of 7,708 and 125 of 6,563. Feedback
  memories are almost never opened (0 of 3,650; 0 of 911; 2 of 455), so this is a gauge for
  fact memories. Report-only: no threshold is set until it has 14 days (ruling V2Q-15).
- **CLM-9 — doctor says when full attention is costing context.** One line joins two facts
  doctor printed apart: attention is `full`, and N of M SessionStarts hit the cap with these
  producers dropped. It names the one setting that turns calm on.
- **NAT-4 — census names native memory that belongs to no corpus.** A session launched from a
  folder with no hippo corpus leaves a real `memory` directory under Claude Code's projects
  dir. The census skipped anything that was not a symlink. It now lists each such directory
  with its file count and the adopt route. Read-only; no file is opened.

**Gates the plugin owns**
- **GAT-1 — a write-time gate.** The `PreToolUse` hook simulates a file-tool write into the
  corpus and asks whether it leaves a budget over *and* makes it worse: `MEMORY.md` bytes,
  lines, line length, the corpus's banned pattern, section budgets, and, new, the same banned
  pattern over memory bodies. Standing debt never objects. By default it adds one warning line
  to context and the write goes ahead. It denies only when the committed `hippo.json` says
  `"gate": {"write": "deny"}` and this machine accepted it. The invariant's wording moves with
  it: no hook blocks unless the corpus's own committed policy asks it to (ruling V2Q-22).
- **GAT-2 — `hippo gate`, and declared budgets.** `hippo gate --staged` runs the floor checks
  on what the next commit records; `--commit <rev>` on one commit (read-only). `hippo.json`
  gains `budgets` (`files`, `floor_bytes`, `floor_lines`, `journals`). `hippo gate --install`
  previews a git pre-commit hook and `--yes` writes it; it never overwrites a hook that is not
  its own, and it passes on a machine without the plugin. Ruled after a 30-day replay: status
  words in memory bodies are a write-time warning only, never a failed commit.
- **GAT-3 — declared floor sections, and a pointer line of its own.** `hippo.json` gains
  `floor_sections` (headings and which types file under each; a section with no types is
  hand-maintained). The save path, the tier skeleton and `lint_floor` read one accessor. A
  description is never copied into the floor when it would not fit the corpus's line limit:
  the save is refused with the limit named, and the MCP `new_memory` tool gains `hook`.
- **TND-13 — acknowledging a cleared lint finding.** `hippo.json` gains
  `acknowledged_findings` (file, rule, the reviewed content hash, a reason, a date). An
  acknowledged finding is counted, not warned; a one-byte change re-arms it. The release
  secret scan never reads the list, a review range cannot silence its own finding, and local
  doctor honours an entry only for bytes this machine consented to.

**The write path and the owner's own memory**
- **OUT-1, first slice — an outbox that recall already sees.** Opt-in per corpus
  (`hippo.json: "write_path": "outbox"`, accepted per machine). A save and its floor pointer
  land in `.claude/memory.outbox/`, a self-ignoring sibling of the corpus, and the working tree
  is not touched. Recall fuses the outbox like a tier, so the memory is recalled on the next
  prompt; each outbox file is injected only while its bytes are the ones hippo recorded
  writing. **Not in this release:** tend verdicts still write to the working tree, and there
  is no ship verb yet, so the only landing route is moving files into the corpus dir by hand.
  A corpus with several writers should wait for v1.44.0 before turning it on.
- **OWN-1 — a git home for the user tier.** `hippo setup --user-tier` previews; `--yes` runs
  `git init` (no commit, no remote). A memory marked `machine_local: true`
  (`hippo new --machine-local`) is listed in the tier's `.gitignore` before the file exists.
  Doctor reports the tier's posture from local state. A link to a machine-local memory reads
  as "lives in the user tier on another machine", not as dangling. hippo never pushes, pulls
  or fetches.

**Recall**
- **HOT-10 — a soft band at the dense floor.** A description row within 0.002 under the floor
  (`HIPPO_DENSE_FLOOR_BAND`; `0` turns it off) is admitted only when the lexical lane ranks it
  in its top 10, and is otherwise dropped with its own reason, `dense_floor_band`. Nothing at
  or above the floor moves, and abstention is unchanged. Hard-set recall@10 held on two
  corpora and rose on the third (0.36 to 0.40). **Short of its gate, stated plainly:**
  off-topic abstention reads 7, 7 and 6 of 11 on the three corpora against a gate of 8, the
  same before and after; and the sweep does not yet run on a schedule, because it loads the
  embedding model.

**Runway**
- **RWY-4 — the plugin ships only the runtime.** 845 lines of evaluation tooling move to
  `bench/`, and a test fails if `plugin/` ever imports it.
- **RWY-5 — foundation modules no longer import the recall orchestrator.** Two upward imports
  are gone, and a test walks each foundation module's AST to keep it so.
- **RWY-6 — writers clean up after themselves.** A writer killed mid-write strands
  `<target>.tmp.<pid>`; the next successful write now removes siblings whose process is gone.
  `hippo setup --worktree-copies` lists the old derived-dir copies worktrees carry and removes
  one directory per yes.
- **CON-5, the CI half — a merge commit on `main` fails a lane.** `main` requires linear
  history, and an admin merge can go around that. The `linear-history` lane now fails a push
  that carried one.

## v1.42.8 — 2026-11-06 — "Haiku 5.5, thinking off"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still **6**;
`stale.json` schema still **1**. The opt-in LLM passes (capture triage, the dream contradiction
and generative passes) move from Claude Haiku 4.5 to Claude Haiku 5.5, and every request now
turns thinking off on the models that allow it.

**Operator action: none, unless you pinned a model.** A machine with the **LLM model** option,
`HIPPO_LLM_MODEL` or a config-file `model` set keeps that model. Clear it to follow the new
default. `/hippo:doctor` is unchanged.

- **The default model is `claude-haiku-5-5` (owner word, 2026-11-06).**
  - **What broke.** The default was the `claude-haiku-4-5` alias, on the 2026-07-13 reasoning
    that an alias tracks the tier. It does not: an alias follows snapshots within one model
    version, so hippo kept calling Haiku 4.5 (`claude-haiku-4-5-20251001`) after Haiku 5.5
    shipped. A cost monitor that treats Haiku 4.5 as retired raised a critical model-drift
    alert on hippo's key every day.
  - **The fix.** `DEFAULT_MODEL = "claude-haiku-5-5"`, still the alias, never a dated snapshot.
- **Thinking off per model family (`thinking_param`).** On the 5.5 generation, a request with
  no `thinking` field runs adaptive thinking, and thinking tokens count against `max_tokens`.
  The dream pass asks for 256 tokens, so a thinking model could spend all of them and return
  no text, which `complete()` reads as a failure and skips silently. The body now carries
  `{"type": "disabled"}` for Haiku 5.5 and `{"type": "between_tools"}` for Sonnet 5.5 (where
  `disabled` is a 400). Older models, and those that cannot turn thinking off (Opus 5.5,
  Fable), get no field, as before.
- **Tests.** `tests/test_llm_client.py` pins the default, the per-family table, the default
  request's thinking field at 256 tokens, and an unlisted override sending no field.

## v1.42.7 — 2026-11-03 — "One matrix per manifest"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7** (the manifest gains an additive `dense_file` key),
citation derivation still **6**, link cache still **6**; `stale.json` schema still **1**. Two
concurrent index builds could leave one build's manifest over the other's embeddings, and
recall then scored memories against each other's vectors. Each build now writes its own
matrix and the manifest names it, and an index torn before this release heals by itself.

**Operator action: only on a corpus that many sessions share.** The first session on v1.42.7
checks the existing index. If it is torn, recall uses BM25 while each SessionStart re-embeds
what its time budget allows. `hippo build-index` in a terminal finishes it in one pass.
`/hippo:doctor` names a torn index. See [UPGRADING.md](UPGRADING.md).

- **A manifest names its own matrix (#166, IDX-1).**
  - **What broke.** `build_index` wrote `dense.npy` and then `manifest.json`, each atomically
    (COR-12), but nothing ordered two builds. A writes its matrix, B writes its matrix and its
    manifest, A writes its manifest last, and A's entries now index B's rows. The load check
    (QUA-4) compares shape and row bounds, and a pair of the same size passes it. Every later
    incremental build copied the wrong rows forward by hash, so only `--force` cleared it.
    On em-growth-labs (1,315 memories), 1,016 entries (77%) carried another memory's vector,
    and the tend queue raised unrelated memories as duplicates at similarity 1.00.
  - **Now.** Each build writes `dense.<id>.npy` and the manifest records it as
    `dense_file`. Whichever manifest lands last names the matrix its own build wrote. A
    `dense_file` that is not that shape is never opened. A build deletes the matrices it
    supersedes once they are five minutes old, so a reader that holds the previous manifest
    can still open its file.
  - **Older sessions.** A session still running an older plugin writes the old shape, a
    manifest with no `dense_file` and a `dense.npy`, and that is still served. A v1.42.7
    build deletes the old `dense.npy`, so such a session's reader falls back to BM25 instead
    of pairing it with the new manifest.
  - **The heal.** Before a build reuses rows from an old-shape index, it re-embeds 8 of
    them and compares. A torn index is re-embedded, never copied forward, and never kept by
    the never-worse guard: wrong vectors are worse than BM25. The SessionStart refresh
    rebuilds an old-shape index once even when nothing changed, so a torn one heals at the
    next session start, not the next memory write.
  - **doctor.** The `index_corruption` check samples alignment once the shape passes, and
    fails with the rebuild command.
  - **Purge.** Step 3 of *Purging a memory* says superseded matrices stay up to five minutes
    and how to delete them sooner.
- **`tend show` prints a derivation item's citation diff (#166, TND-10).** It printed
  `(evidence unavailable: 'cited')`: it passed a preview to the renderer for a re-derivation
  result. The diff was only readable through the deprecated `rederive action=worklist`. It
  now prints the gains, losses and kept paths, with the `cited_paths_exclude` hint.
- **A tend verdict says when its consent fold failed (#166, TND-11).** A graduate, fix or
  re-derivation whose write did not join the consent baseline returns a note: recall will
  withhold that memory. `tend apply` printed only "recorded", so the memory came back as a
  trust item with nothing said at the verdict. The note now rides the message on both
  surfaces.
- **Receipt.** On a scratch copy of em-growth-labs' live index (that repo untouched), doctor
  flags it in 0.17 s. Three offline refreshes serve BM25 while they re-embed, with entry rows
  going 704 → 1,280 → 1,316. One `hippo build-index` (110 s) leaves 0 of 1,316 entries
  misaligned. hippo's own index passes the check. A new test runs two builds interleaved the
  way the field race did; on v1.42.6 it leaves every entry misaligned.

## v1.42.6 — 2026-10-20 — "Every copy counted"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. A pre-migration backup is a full copy of the corpus.
The purge procedure now reaches the backups, and doctor's `snapshots` line counts all of them,
the copies the Claude desktop app laid into each worktree included.

**Operator action: only if you purged a memory while backups existed.** The purge procedure
predates the backups, so a memory purged by it, a leaked secret included, is still in every
backup taken before the purge. Run the procedure's new step 5 for that memory. See
[UPGRADING.md](UPGRADING.md).

- **The purge procedure clears the backups (#163, SEC-23).** Step 5 of *Purging a memory* in
  `plugin/memory/README.md` names the three places backups have lived:
  `.hippo/snapshots/memory.pre-cite2-*/` (v1.42.5 and later), `.hippo-snapshots/` (v1.42.3 and
  v1.42.4) and `.claude/memory.pre-cite*/` (older, and copied into every desktop-app worktree
  under `.claude/worktrees/*/.claude/`). One `find` lists every copy of the memory. For each,
  delete `<name>.md` and its pointer line in that backup's `MEMORY.md`, or delete a spent
  backup outright. The backups are gitignored, so the history scrub never reaches them, and
  hippo never deletes one by itself. The verify step (now step 6) greps the backups for the
  phrase too. The test builds the paths from the snapshot module's own constants, so the next
  move of the backups fails it until the doc follows.
- **doctor's `snapshots` line counts every backup (#164, MIG-16).**
  - With backups still in `.claude/`, the line named those and `.hippo-snapshots/` but did not
    count `.hippo/snapshots/`. It counts them in both cases now.
  - The desktop app copies `.claude/` into each worktree it makes, so
    `.claude/worktrees/*/.claude/` holds copies of the old backups, which doctor never named.
    The line counts them with their size and prints a `find` that lists them; removal stays
    per item. A copy whose name no backup outside the worktrees has is named, since retiring
    the worktrees that hold it deletes that backup. It never warns.
  - The count is on this line, not on `worktree copies` (SHP-7), which is n/a from the main
    checkout. It runs from whichever tree doctor runs in, since a worktree session resolves to
    the main checkout's corpus. A worktree whose `.claude` is a symlink is skipped.
  - The purge doc's step 5, the README's backup section and the doctor skill say so too.
- **Receipt.** On hippo's own checkout (read-only), the line still lists the four `.claude/`
  backups (1.6 MB, 259 files) as kept, and now adds 30 copies in 8 of its 11 worktrees
  (11.9 MB), none of them a backup that exists only in a worktree, in 47 ms.

## v1.42.5 — 2026-10-20 — "Under one roof"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. The pre-migration backups join the derived dirs in
`.hippo/`. v1.42.3 put them in `<project>/.hippo-snapshots/`, and v1.42.4 then gave the index,
telemetry and pending queue `<project>/.hippo/`, which left two hippo dirs at the project root.

**Operator action: only if you took a snapshot on v1.42.3 or v1.42.4.** hippo does not move
an existing `.hippo-snapshots/`. `/hippo:doctor`'s `snapshots` line names it and prints the
command that moves it. See [UPGRADING.md](UPGRADING.md).

- **Backups land in `.hippo/snapshots/` (#162, MIG-12).** `hippo provenance --snapshot
  <label>` and the `tend` / `rederive` snapshot action copy the corpus to
  `<project>/.hippo/snapshots/memory.pre-cite2-<label>/`. Both `.hippo/` and `snapshots/` get a
  `*` .gitignore before the copy, and a `snapshots/` marker that no longer ignores everything
  still refuses it. The copy holds no marker, so it stays byte-identical to the corpus. A
  corpus outside `.claude/` gets a `.hippo/snapshots/` beside itself.
- **doctor names the v1.42.3 dir (#162, MIG-13).** No hook moves it: a backup is the only undo
  a gitignored corpus has, and the dir sits outside `.claude/`, so no worktree carries it. The
  line stays ok and prints a command that picks its branch when it runs. With no
  `.hippo/snapshots/` yet it is one rename, which takes the old dir's `*` .gitignore along.
  Otherwise it moves each backup the new dir lacks, and removes the old dir only when nothing
  but its `.gitignore` is left. A backup the new dir already has by name stays where it is,
  and the line says so.
- **`/hippo:remove` keeps the backups (#162, MIG-14).** Its cleanup step said to remove
  `.hippo/` at the project root, which would now delete `.hippo/snapshots/`. It removes
  `.hippo/index`, `.hippo/telemetry` and `.hippo/pending` by name, removes `.hippo/` only when
  nothing else is in it, and lists every backup (`.hippo/snapshots/`, `.hippo-snapshots/`,
  `.claude/memory.pre-cite*/`) with its size for the user to delete.
- **A runnable move for backups in `.claude/` (#162, MIG-15).** The `snapshots` line said to
  move them into the snapshot dir, which usually did not exist yet, so a plain `mv` failed. It
  now prints the command: make `.hippo/snapshots/` with its `*` .gitignore, then move each
  `memory.pre-cite*` dir it lacks. Every command on the line sits in backticks, so the two
  moves can share it, and they work run in either order.
- **Receipt.** No `.hippo-snapshots/` exists anywhere on this machine, so no live backup needed
  moving. On hippo's own checkout (read-only), doctor still lists its four `.claude/` backups
  (1.6 MB, 259 files) as kept, now with the move, in 5 ms cold. Tests run every printed command
  under `sh`, `zsh` and `bash` in a path with a space, and require the backups to arrive byte
  for byte with `git status` still empty.

## v1.42.4 — 2026-10-20 — "Nothing left to copy"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. hippo's three derived dirs move out of `.claude/`, the
follow-up v1.42.3 named. The Claude desktop app lays down every worktree it creates with a copy
of the checkout's whole `.claude/` directory, ignored files included. In the repo that filled
the disk on 2026-10-19, `.claude/.memory-index` (15 MB), `.memory-telemetry` (13 MB) and
`.memory-pending` (8 MB) rode into each worktree: 50 worktrees carried 1.66 GB of copies that
nothing read, since v1.34.0 (SHP-7) points a worktree session at the main checkout's dirs.

**Operator action: only if you scheduled `hippo sleep`, or want the space back.** The first
session on v1.42.4 moves the dirs. A schedule installed from an older `--print-schedule` logs
into `.claude/.memory-telemetry/`, which stays as an empty stub until you reinstall the
schedule. `/hippo:doctor` in the main checkout totals the copies existing worktrees carry and
prints the command that deletes them. See [UPGRADING.md](UPGRADING.md).

- **The derived dirs live in `<project>/.hippo/` (#161, MIG-9).**
  - **Where.** `.hippo/index`, `.hippo/telemetry` and `.hippo/pending`, beside `.claude/`. The
    path comes from the corpus path alone, by the same rule as v1.42.3's `.hippo-snapshots/`,
    so the engine, the CLI and the bash fast paths (the PostToolUse touch path and the usage
    spool) all compute the same one. A machine-local cache was ruled out: the bash fast path
    would have to hash the repo path, the pending queue and telemetry are not caches, and a
    moved repo would orphan them.
  - **Old dirs are read in place.** Until a dir is moved, every resolver returns the old one,
    so an update never loses the index or the queue between sessions. On the recall hot path
    that is at most two stats (5 µs measured).
  - **Self-ignoring.** A dir created inside `.hippo/` gives the container its own `*`
    `.gitignore` first (SEC-3). `/hippo:setup` writes `.hippo/` into `.gitignore` instead of
    the two `.claude/.memory-*` lines.
  - **Unchanged.** `HIPPO_INDEX_DIR`, `HIPPO_TELEMETRY_DIR` and `HIPPO_PENDING_DIR` still win.
    A corpus that is not `<project>/.claude/memory` keeps its sibling dirs, so the user tier's
    index stays at `~/.claude/.memory-index` and no `~/.hippo` appears.
- **SessionStart moves them, and keeps moving what older sessions write (#161, MIG-10).**
  - **The move.** One `rename` per dir, under a non-blocking lock in `.hippo/`; a second
    session that finds it held moves nothing and leaves it for the next start.
  - **The fold.** Hooks keep the hippo version a session launched with, so a session open
    across the update writes the old paths again. Each SessionStart folds that in: ledger lines
    (`*.jsonl`, `*.log`) are appended on a line boundary, entries the live dir lacks are moved,
    locks, the session token and `*.tmp.*` leftovers are dropped, and a second index is
    deleted (it is a cache). A seed or state file the live dir also has is never overwritten:
    it stays, with the old dir's own `.gitignore`, for doctor to name.
  - **The sleep stub.** An installed `hippo sleep` schedule appends to
    `.claude/.memory-telemetry/sleep.log` from the shell, before hippo runs, and that fails if
    the dir is gone. A telemetry dir that held a `sleep.log` stays behind as an empty stub
    with a `MOVED` note; no resolver reads it, and its log is folded in at each start.
    `hippo census` now reports a schedule whose log dir is missing as `stale-path`.
- **doctor's `derived dirs:` line (#161, MIG-11).** It names a dir still in `.claude/` with
  its size and the `mv` that moves it by hand (warn), entries the fold left (warn), or the
  sleep stub with the reinstall step (ok). In the main checkout it totals the old copies under
  `.claude/worktrees/*/.claude/` and prints a `find … -exec rm -rf {} +` that deletes those dirs
  and nothing else.
- **Receipt.** Run on copies of two of this machine's corpora (nothing was changed in either
  repo). em-growth-labs: 36 MB moved in 0.55 ms, leaving nothing in `.claude/` but the corpus;
  the next start's check costs 0.02 ms. hippo's own checkout, whose telemetry holds a
  scheduled `sleep.log`: moved, with the stub left and named. Doctor's worktree total, read-only
  on em-growth-labs: 50 worktrees, 1.66 GB, in 0.73 s. A test runs the printed `find` and
  requires each worktree's `.claude/` to keep everything else.

## v1.42.3 — 2026-10-20 — "Out of .claude/"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. The pre-migration corpus backup moves out of
`.claude/`. The problem was found on 2026-10-19, when a 1.8 TB disk filled. The Claude
desktop app lays down every worktree it creates with a copy of the checkout's whole
`.claude/` directory, ignored files included, and in one repo 53 worktrees each carried six
spent backups: about 44 MB and 3,915 files per tree.

**Operator action: only if you have old backups in `.claude/`.** `/hippo:doctor`'s new
`snapshots` line names any `.claude/memory.pre-cite*` dirs with their size, and says whether
they are spent. Delete spent ones, or move them into `.hippo-snapshots/` at the project root.
See [UPGRADING.md](UPGRADING.md).

- **Backups land in `.hippo-snapshots/`, not `.claude/` (#160, MIG-6).**
  - **What broke.** `hippo provenance --snapshot <label>` and the `tend` / `rederive`
    snapshot action copied the corpus to `.claude/memory.pre-cite2-<label>/`, so each backup
    rode into every worktree made after it.
  - **Now.** The copy goes to `<project>/.hippo-snapshots/memory.pre-cite2-<label>/`, beside
    `.claude/`. The path comes from the corpus path alone, so every surface writes and prints
    the same one. The plugin data dir was not used: a terminal and the Bash tool cannot see
    it, and Claude Code deletes it when the plugin is uninstalled. The result prints the
    `cp -Rp` that restores the copy.
  - **Still self-ignoring.** `.hippo-snapshots/` gets its `*` .gitignore before the copy,
    and a marker there that no longer ignores everything refuses the copy. The copy holds no
    marker of its own, so it is byte-identical to the corpus. Before, the marker sat inside
    the copy, and a corpus with its own `.gitignore` overwrote it, so the backup showed in
    `git status`.
  - **Stamps.** A stamp is a plain label (letters, digits, `.`, `_`, `-`); one with a `/`
    could have put the copy anywhere, `.claude/` included.
- **A committed, clean corpus is not copied (#160, MIG-7).** Git already undoes a migration
  there. When every memory file and `.format` is tracked and `git status` shows nothing
  under the corpus, the snapshot names HEAD and prints `git -C <corpus> checkout <sha> -- .`
  instead of copying. A gitignored corpus, an uncommitted edit, or a new or ignored memory
  still gets the copy.
- **doctor names the old backups (#160, MIG-8).** The `snapshots` line lists the
  `memory.pre-cite*` dirs beside the corpus with their total size and file count. Once the
  citation derivation is stamped and the re-derivation worklist is empty it warns that they
  are spent. Before that it lists them as kept, since they are still the undo, and says
  where to move them so new worktrees stop carrying them.
- **Receipt.** On this machine's hippo checkout, doctor lists four backups in `.claude/`
  (1.6 MB, 259 files) as kept: that corpus is stamped v4 on purpose. In the repo that filled
  the disk, the corpus currently has uncommitted edits, so a snapshot there copies, now
  into `.hippo-snapshots/`; once committed, it records the commit instead. The two restore
  tests (copy and git) run the undo command the snapshot prints after a real re-derivation,
  and require the corpus back byte for byte.

## v1.42.2 — 2026-10-18 — "Room for the undecided"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. One fix to the merge items in the `tend` queue. It was
found on 2026-10-18 while working through Skyline's queue, where two pairs that had a verdict
could not take it.

**Operator action: none.** Verdicts already recorded stay hidden: the entry they were hashed
over is unchanged byte for byte.

- **Decided merge pairs no longer crowd out undecided ones (#154, TND-9).**
  - **What broke.** The incoming-merge duplicate check stopped at five pairs, and `tend` hid
    the pairs that already had a verdict only after that. When the first five pairs, sorted by
    incoming memory name, were decided, `tend list` showed no merge items, and `tend apply`
    refused the undecided pairs past them as "not in the maintenance queue now". The
    SessionStart digest used the same list, so it listed decided pairs and left out undecided
    ones.
  - **Now.** The five-pair cap counts only undecided pairs: those with no verdict, skip,
    snooze or owner hold. `tend`, the SessionStart digest and doctor see the same pairs. The
    digest and doctor leave decided, snoozed and held pairs out. `tend` still lists them as
    skipped, snoozed or held, and a snoozed pair can still take a verdict. doctor's clean
    line reads "no undecided duplicate pairs".
  - **Receipt.** On Skyline the digest no longer lists three decided pairs. A third pair for
    `skyline-gro811-named-partial-round` (similarity 0.81), which the old cap hid, now reaches
    the queue. A regression test decides the first five of seven pairs with `tend apply` and
    requires the last two to reach `tend list`, the digest and doctor, and to take a verdict.

## v1.42.1 — 2026-10-06 — "Name what's missing"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. Follow-ups to the three owner calls v1.42.0 left open,
ruled 2026-10-05, plus two no-corpus fixes and a test race. The common thread is a thing that
is missing: a repo with no corpus of its own, a corpus that does not exist, a run that cannot
see the LLM key. Each now says so in one line, instead of borrowing a parent's corpus,
printing a traceback, calling an absent corpus "untrusted", or skipping its LLM pass silently.

**Operator action: only if you relied on one of these.**
- **A nested repo or a submodule** no longer reads its parent's `.claude/memory/`. Run
  `/hippo:setup` in it for a corpus of its own, or point `HIPPO_CORPUS_ROOT` at the parent to
  share the parent's on purpose. The hooks now honor that pin too. See
  [UPGRADING.md](UPGRADING.md).
- **A scheduled `hippo sleep`** never sees the options saved in /config. If your schedule runs
  the LLM contradiction check, give it `HIPPO_DREAM_CONTRADICTIONS=1` and `HIPPO_LLM_API_KEY`
  in its own environment. `hippo sleep --print-schedule` shows where, and a schedule that
  relies on `~/.claude/hippo-llm.json` needs that pair before v2.0.

- **Nested repos resolve their own corpus (#144).**
  - **Where the walk stops.** Corpus resolution now stops at the session's own git toplevel.
    Before, a session started at the top of a nested repo or a submodule with no corpus
    climbed into the parent's. There, the MCP tools and the CLI read and wrote the parent's
    corpus against the child's files, while the hooks did nothing.
  - **The line.** SessionStart and doctor say "this repo has no corpus of its own; <parent>
    has one — init here, or pin HIPPO_CORPUS_ROOT to share it". A repo pinned to its parent's
    corpus now recalls in the six command hooks as well as in the MCP tools.
  - **Symlinks.** A launch through a symlink resolves the same way.
- **The not-bootstrapped line is the machine's (#143).** It shows in the first session of
  each day, in any repo, and its hint dismisses it on this machine. Before, it showed in every
  session, and dismissing it in one repo also hid that repo's nested and no-corpus lines,
  which still show every session and are dismissed per repo.
- **A missing LLM key is named (#145).**
  - **The line.** A cron or launchd `hippo sleep`, a shell `hippo dream` or a shell `hippo
    capture` with an LLM switch on and no key in sight prints one line naming the skip and the
    fix. Before, the pass skipped silently. Dream skips the check outright rather than making
    calls that cannot succeed. The sleep report keeps that line even when it would otherwise
    be the one-line "nothing to do".
  - **Where it is said.** `--print-schedule` and doctor's legacy-file line name the pair a
    schedule needs.
  - **Receipt.** A key saved in /config reaches the SessionStart, UserPromptSubmit and
    SessionEnd hooks and the MCP server on Claude Code 2.1.286 and 2.1.289, in every process
    started after the save, so capture triage in the SessionEnd hook uses it. The dated rows
    and the probe procedure are in [PLATFORM.md](PLATFORM.md) §4.
- **No corpus is an answer, not a traceback (#146).** In a repo with no `.claude/memory/`,
  the rederive worklist, `--stamp-derivation` and a bare `python -m memory.provenance` answer
  in one line instead of printing a `FileNotFoundError` traceback, and `tend` no longer
  reports "the baseline source failed". `--snapshot` no longer creates an empty
  `.claude/memory.pre-cite2-*` directory first. A corpus that exists but cannot be read still
  fails loudly.
- **No corpus is not "untrusted" (#150).** The 19 trust-gated MCP tools and the three
  resources answer "no corpus at <dir> — run /hippo:setup to create one" when there is no
  corpus. Before, they asked you to review and trust a corpus that did not exist. doctor's
  two trust lines read N/A there instead of UNTRUSTED. The gate itself is unchanged, and a
  corpus that exists, even an empty one, still refuses as untrusted until you trust it.
- **A warm-recall test race (#149).** Three tests lowered the claim wait before priming, so a
  slow `/bin/bash` spawn on a loaded macOS runner read "spawn" where it expected "warm". The
  prime now asserts the shipped wait, and the breaker test times a tripped server against
  it. Test-only.

## v1.42.0 — 2026-10-05 — "One door, one queue"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` still schema **1**. The third release of [`ROADMAP.v2.md`](ROADMAP.v2.md):
its 13 v1.42.0 items. The consolidation lands in one release, so the two-minor deprecation
window (v1.42–v1.43) can count how the old names are used before v2.0 removes any of them.
Every engine entry is now one command, `hippo <verb>`. Every kind of upkeep is one ranked
queue, worked with `tend`. The MCP tools come down to ten, the skills to nine, and the frozen
environment variables to twelve. Nothing old stops working.

**Operator action: none required.** Things you may notice:
- **Skills.** The nine verbs are `/hippo:setup`, `new`, `recall`, `tend`, `doctor`, `share`,
  `review`, `dream` and `remove`. The other twelve names (`bootstrap`, `init`, `why`,
  `consolidate`, `resolve`, `audit`, `pack`, `promote`, `promote-rule`, `publish`,
  `export-agents`, `import`) still run as one-line routes into the verb that absorbed them,
  until v2.0.
- **MCP tools.** The v2 set is `recall`, `new_memory`, `inspect`, `tend`, `doctor`, `setup`,
  `trust`, `share`, `dream` and `review`. Every other name still works and says so in each
  answer. A permission rule that names an old tool keeps working until v2.0; doctor lists
  each one, and [UPGRADING.md](UPGRADING.md) maps every old id to its new one.
- **Settings.** Corpus policy can live in a committed `.claude/memory/hippo.json`. Machine
  settings are plugin options, and the LLM API key option is stored in your OS keychain.
  `HIPPO_DISABLE=dense,jit,…` is the new spelling of the six `HIPPO_DISABLE_*` switches.
  Every old name keeps working, and doctor lists the ones it sees.
- **Trust.** `hippo trust review` shows each memory that changed since you consented, as a
  diff against the consented bytes. `hippo trust grant` consents to exactly what the review
  showed, one file or all of them.
- **Onboarding.** The setup nudge appears only in repos where hippo is enabled or was set up
  before, and dismissing it is per repo. Setup can adopt Claude Code's own memory directory
  for a repo, previewing first. A repo nested inside another corpus's repo is named.
- **Captures.** A subagent's capture folds into its session's seed. Seeds older than 14 days
  or 20 sessions move to `expired/`, never deleted, and `hippo capture --restore` brings
  them back.
- **Warm recall** is opt-in: `hippo setup --warm` previews the hook it would add to your user
  settings, and `--yes` writes it.

**Receipts first**
- **The door.** 0 `-m memory.` call sites remain in skills and hooks (there were 65), and a
  test holds it. `hippo help --all` lists 38 verbs: the 7 frozen ones unchanged, 29 new, and
  2 that only hooks call.
- **The queue.** On the dogfood corpus `tend` built a 30-item queue in 4 kinds in about a
  second. Each item routes to the engine call that owns its write.
- **The format check.** `hippo migrate --check --all-projects` ran over this machine's 7
  registered corpora (1,397 memories). Every corpus's files hashed identical before and
  after: 1,481 files, compared by content, size and mtime.
- **Warm recall.** A live two-prompt headless probe served the second prompt's recall in
  31 ms from the session's server. A spawn-only control took about 400 ms.
- **The surface.** The v2 tools' listing is 11,385 chars at the newest protocol (budget
  15,000; it was 36,546 for 28 tools). The full listing during the window, old names
  included, is 46,385.

**One door**
- **SRF-1 — `hippo <verb>` is the one engine entry.** `bin/hippo` hands every verb but `mcp`
  to `memory.cli`. It runs that verb's module exactly as `python -m memory.<module>` did:
  same argv, output and exit code. The usage text is generated from the one verb table.
  Hooks call the door with the bash that runs them. A Bash-tool shell has no plugin env, so
  `bin/hippo` derives a marketplace install's data dir from its own path, using it only when
  a bootstrap sentinel is there.
- **SRF-2 — the MCP v2 toolset.** Five new names (`inspect`, `setup`, `trust`, `share`,
  `review`) route by action to the v1 handlers, so a v2 route answers exactly what the v1
  name did. Each v1 name outside the v2 set stays listed and callable. Its description opens
  with the route to use, and each answer carries a deprecation notice as its own content
  block. OBS-2 counts every call by the name used.
  - Protocol negotiation is real. Tools carry `annotations` from 2025-03-26. `recall`,
    `doctor` and `tend` return `structuredContent` from 2025-06-18.
- **SRF-3 — the nine-verb skill set.** The twelve retired skills' flows moved, verbatim, into
  the verbs that absorbed them. The content audit is a supporting file that doctor reads on
  request, so a routine health check does not load it. Its shell blocks ask
  `eval "$(hippo env)"` for the plugin paths, because Claude Code fills those into SKILL.md
  only. The merged skills name only v2 tools and verbs, and a lint holds that.
- **SRF-4 — config consolidation.** One resolver applies one precedence: environment, then
  plugin option, then `hippo.json`, then the legacy location.
  - The v2 frozen environment set is twelve names: the nine directory overrides,
    `HIPPO_DISABLE`, `HIPPO_TRUST_ALL` and `HIPPO_TRUST_NONGIT`.
  - Legacy names are read through v1.43. doctor prints each one it sees, and SessionStart
    counts each once per session. CI now sets `HIPPO_DISABLE=dense`.
  - An LLM path that runs from a shell cannot read the keychain key. Dream's contradiction
    check therefore runs through the MCP `dream` tool (`contradictions: true`).

**One queue**
- **TND-1 — one derived, ranked maintenance queue.** It covers trust drift, broken baselines,
  contradictions, incoming merge duplicates, pending captures, the reverify worklist, link
  rot, floor overflow and citation derivation. Each entry carries its evidence, a likely
  verdict and the per-item gate. The queue writes nothing to the corpus. It keeps two
  gitignored files: the last build's counts, and the operator's snoozes, skips and owner
  holds. Held items count as resolved.
- **TND-2 — `tend`.** It is a verb, an MCP tool and a skill: list, next, show, apply, snooze,
  skip, hold and release. `apply` executes one verdict on one item through the engine call
  that already owns that write, and refuses any verdict the kind does not accept. Link and
  floor items are re-checked before they clear. A stamp is refused while any memory still
  re-derives. The calm SessionStart digest's next action and counted line now say
  "tend memory".
- **TND-5 — capture-queue hygiene.** A SubagentStop seed now folds into its parent session's
  seed instead of overwriting it. Expiry, the cap prune and restore keep every seed: nothing
  is deleted except by a human. Inflow and drain are counted.
  - Repro first: `new_memory` appended a discovered `Related:` line under one the body
    already ended with. That shape was on 20 of the dogfood corpus's 94 memories. It now
    merges into the existing line. `hippo lint-links` lists duplicates, and
    `hippo links --merge-related <name>` merges one memory's lines, per item.
- **TND-6 — `hippo trust` and batched re-consent.** `status`, `review`, `grant` and `revoke`.
  - A review finds each changed memory's consented bytes by hash in its git history, or in a
    local baseline store for files git cannot recover. It diffs against them and prints a
    digest. A grant consents to exactly the reviewed files.
  - Consent is never inferred from git authorship.
  - The field case: three corpora with 31, 4 and 1 withheld memories, whose only remedy was
    a whole-corpus `mark_trusted` or a per-file hand call.
  - Repro first: three mechanical hippo rewrites (`heal_baselines`, `--refresh-one` and
    `--refresh`) wrote memories without carrying their consent forward, so recall withheld
    memories nobody had changed. They carry it now, but only for bytes that were consented
    when hippo read them.
- **FMT-1 — `hippo migrate --check`.** It inventories what corpus format 6 will touch: the
  marker's state, the citation derivation, flat files, legacy keys, derived citation fields,
  policy keys due to move, and unreadable files. It is read-only, a test hashes the tree to
  hold that, and doctor runs it.

**Calm and plain**
- **CLM-4 — the onboarding nudge, scoped per repo.** The machine-wide every-fifth-session
  counter is gone. "Opted in" means hippo is enabled in the repo's own settings, or the repo
  is in the projects registry. Dismissal is per repo, and the old global marker is still
  honored.
  - Setup adopts a native memory directory in two steps: preview, then a digest-bound
    confirm. It copies the files byte for byte, keeps a dated backup, makes the link, builds
    the index, and stamps the format only after a key-collision check. Adopted memories wait
    for review before recall uses them.
  - doctor's symlink line used to print an `rm -f` repair that cannot remove a directory. It
    now names the adoption.
- **CLM-5 — jargon lint.** Roadmap ids are gone from every skill, every runtime string
  (doctor, SessionStart, MCP descriptions and handler output, CLI help), the strings hooks
  print, and the live MCP listings: 241 strings and 182 skill lines. A test fails CI on a new
  one. Comments, docstrings, the CHANGELOG and the roadmaps are exempt.
- **CLM-6 — one remediation spelling.** Every hint is a plain intent phrase ("say *tend
  memory*") or a bare `hippo <verb>`. That rewrote 42 `python -m` hints, 83 retired skill
  names and about 20 references to v1 tool names. A test holds all three rules.
  - Repro first: reverify refused a memory with no provenance ("run backfill first") and
    named no command. It now names `hippo provenance --refresh-one <name>`, which unblocks
    the verdict.

**Warm recall (opt-in)**
- **HOT-6 — recall served by the session's own MCP server.** `hippo setup --warm` adds a
  UserPromptSubmit `mcp_tool` hook. The internal `recall_hook` tool then answers from a
  server that already holds the model. The command hook stays and decides every prompt
  through one exclusive claim file per `prompt_id`, so exactly one path injects.
  - It falls back to spawning on a version mismatch, a dead server, a busy server or a
    tripped breaker.
  - Every outcome is logged as warm, spawn or failed, and doctor shows the counts.
  - The served path never writes the corpus or index; a test hashes both.
  - Default-on at v2.0 only if contended field latency is at least 40% below spawn over 14
    days.

**Also**
- doctor's in-process MCP launch check no longer resets the serving session's negotiated
  protocol and client name. The structured-content tests caught it.
- The crash-test kill lane moved to `tests/test_crash_faults_kill.py` to stay under the
  test-module size cap.

## v1.41.2 — 2026-10-04 — "Only real questions"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. Two patches for harness traffic that hippo read as a
person's question. SIG-3's recall blind-spot backlog clustered envelopes that a hook older
than HOT-1 had logged as abstained queries, so `/hippo:consolidate`'s interview asked the
human to write down a memory for a cross-session message that recall had "abstained" on 7×.
And the desktop app's `<ci-monitor-event>`, news about a pull request it is watching, was on
no envelope list at all, so the recall hook ranked memories against it and injected them as
if it were a typed prompt.

**Operator action: none required.** Both changes apply on update. A draft row the SIG-6
drafter already queued from an envelope stays in
`.claude/.memory-pending/recall_hard_set.drafts.yaml` until you delete it: the drafter only
appends. CI-monitor turns recorded before this release stay counted as human in the daily
rollups.

- **SIG-3 — an envelope is not a question (#138).** `abstention_backlog` skips a preview
  that opens with a harness envelope (`harness_envelopes.is_envelope_preview`), the check
  the lived-in drafter, capture and `recall_query` already made. Every reader of the
  backlog inherits it: the SessionStart blind-spot nudge, both doctor checks, the
  consolidate interview, the abstention fixture drafts, capture's seed score, dream's
  frozen baseline and archive regret.
  - Envelopes also took slots under the 5-cluster cap, so they could push a real blind
    spot out of the backlog.
  - A query that only mentions a tag ("why does an agent-message hand-back draft…") does
    not open with one and still counts.
  - Run against a real ledger whose only two clusters were envelopes (7× and 3×), the
    backlog is now empty: its remaining abstentions are one-offs.
- **HOT-1 — a CI event is not a question (#139).** `<ci-monitor-event>` joins
  `HARNESS_ENVELOPE_TAGS`, so every plane that reads the one list now drops it:
  `clean_query` strips its body, the hook neither recalls on it nor logs a ledger or
  episode row, the lived-in drafter and capture skip its preview, and the blind-spot
  backlog's new filter sees it.
  - It gets its own trigger class, `ci-monitor-event`. A daily rollup row keys its counts
    by class name, so rows written before the class existed read and merge unchanged, with
    no `ROLLUP_VERSION` bump.
  - A local ledger held 7 such turns. The 5 logged after HOT-1 (on v1.40.2 and v1.41.0)
    each injected 2.3k–3.9k chars.

## v1.41.1 — 2026-10-03 — "Quiet and quick"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. A patch to RUL-2's rules-plane rot check, the
SessionStart and doctor signal that names a governance file's backtick reference to code
that left the tree. Its symbol leg found a dotted ref's module by name and flagged whatever
it could not find there: every one of the seven symbol findings in Skyline's
`.claude/rules` was false, and so were all eight in four other repos. Its data leg parsed
every tracked YAML/JSON/TOML file before a symbol ref could flag, which cost em-growth-labs
3.6s of every SessionStart.

**Operator action: none required.** Rules-plane rot shows fewer symbol findings, and
SessionStart is faster on repos with many data files.

- **RUL-2 — a module found by name is a guess (#134).** The symbol leg moves to a new
  sibling, `rules_plane_symbols`.
  - The resolved module is parsed, so `async def`, annotated and bare-annotated names,
    class attributes and fields, re-exports and try/if-bound names all count as defined.
    Function locals do not. A star import or a module `__getattr__` makes any name
    possible. Source that will not parse falls back to a generous regex.
  - A package qualifier that contradicts the picked file (`ingest.ads.tests` against the
    one `ads.py` elsewhere), or a dotted path that is itself a module, is silence.
  - A ref that still looks missing gets one pass over the tracked tree. It is alive if it
    appears inside a quoted string (an event type, a Railway `${{nightly.PGHOST}}`
    reference, a schema.table), or if its token is bound as something other than the
    module (a `settings` object, a field, an alias, a table name) and its symbol is defined
    somewhere. A symbol that moved to another module still flags: that move is the rot
    this leg exists to catch.
  - Skyline: 7 symbol findings before, 0 after. Seven true-rot probes planted in a clone
    (a missing function, constant, settings field, event and column, a moved function, a
    fully qualified missing symbol) all still flag.
- **RUL-2 — the data leg reads before it parses (#136).** The leg moves to a new sibling,
  `rules_plane_data`.
  - A data file is parsed only when every part of the dotted path occurs in its raw bytes,
    or when it holds a double-quoted key built from `\x`/`\u`/`\U` escapes or a YAML
    escaped line break, the one way a key can name an identifier without spelling it.
  - Small data files (≤32KB) are tried first, then the tree pass, then the big data files,
    each only for refs nothing has vouched for yet. Every pass only ever silences a ref, on
    that ref's own evidence, so the order changes the cost and never the findings.
  - `rules_rot` with identical findings: em-growth-labs 3.78s → 0.20s, Skyline 0.10s →
    0.075s, ic-memobot 0.11s → 0.07s. A genuinely rotten ref whose words are common still
    parses the big YAMLs that mention them.

## v1.41.0 — 2026-10-03 — "Earned injection"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` still schema **1**. The second release of [`ROADMAP.v2.md`](ROADMAP.v2.md):
its 12 v1.41.0 PR items, plus OBS-7's operational drain. Field baselines were pinned before
any ranking change. Recall now has to earn each injection: it abstains when nothing
corroborates the prompt, and it renders inside a per-prompt and a per-session budget. Corpus
writes become compare-and-swap. The floor gets hard edges, and readers refuse a corpus
format they cannot read.

**Operator action: none required.** Things you may notice:
- Recall injects nothing more often (emgl replay: 72 of 276 human prompts, up from 23).
  `why` on a prompt shows the closest memory and the threshold it missed.
  `HIPPO_DISABLE_ABSTAIN_GATE=1` restores the old rule.
- Each prompt's block is at most 2,500 chars. Rows that don't fit collapse into one
  "N more past this prompt's context budget" line that still names them.
- `calm_session_start` is a new plugin option, off by default (or set
  `HIPPO_ATTENTION=calm`). `HIPPO_MUTE` hides named SessionStart signals; integrity signals
  always show.
- doctor gains `installed_version`, `claude_code_version` and `attention` lines. The
  supported floor is now **Claude Code 2.1.269** (README support matrix).
- `HIPPO_DISABLE_TOUCH_FASTPATH=1` restores the always-spawn PostToolUse hook.

**Field scoreboard** (OBS-5; the pin is taken at the commit before any ranking change; both
runs on the same frozen snapshot of each corpus):

| corpus | memories | hard set (multi-hop) | recall@10 pin → now | MRR@10 pin → now | self-recall@10 | off-topic abstained |
|---|---:|---:|---:|---:|---:|---:|
| hippo | 89 | 16 (0) | 0.938 → 0.938 | 0.755 → 0.755 | 0.978 | 0/11 → 8/11 |
| emgl | 1,037 | 105 (6) | 0.457 → 0.448 | 0.269 → 0.264 | 0.792 | 0/20 → 18/20 |
| Skyline | 101 | 25 (4) | 0.440 → 0.440 | 0.302 → 0.302 | 0.951 | no fixture |

**Receipts first**
- **OBS-5 — field baselines on three corpora.** `eval_recall --scoreboard` prints the table
  above from each corpus's persisted `eval_runs.jsonl` and pinned
  `recall_eval_baseline.json`. It shows aggregates only, and a delta only when the corpus
  and fixture fingerprints match the pin. The pins and run ledgers were written on hippo,
  emgl and Skyline before HOT-2. emgl's hard set grew from 52 to 105 rows and Skyline got
  its first 25. Every row is a verbatim real prompt, reviewed and admitted one at a time.
  Multi-hop rows from real traffic came to 6 and 4; a ≥15-row multi-hop set would need
  synthetic queries.

**Earned injection**
- **HOT-2 — abstain unless the lanes corroborate.** A query injects only when its best
  cosine is ≥0.76; or a description in the lexical top 10 shares ≥3 query terms carrying
  ≥40% of the query's IDF mass; or one memory sits in both lanes' top 10 and shares ≥2 terms
  or has a cosine ≥0.72. A single shared word never admits without dense support. The
  thresholds are per embedding model, so a BM25-only index or an uncalibrated model has no
  gate. The pack corpus abstains on 6 of 6 off-topic probes (was 2).
- **HOT-3 — context budgets.** 2,500 chars per prompt, rows added whole. 12,000 chars per
  session: after that a prompt gets 800 chars, and every memory already shown this session
  collapses. Replayed over each corpus's retained human prompts (prompt p90 / session mean /
  KPI-2, before → after):
  - hippo: 3,876 → 2,463 / 12,898 → 7,605 / 8.0% → 8.0%
  - emgl: 4,198 → 2,468 / 9,355 → 4,400 / 1.07% → 1.07%
  - Skyline: 3,941 → 2,470 / 11,163 → 6,523 / 3.9% → 4.2%
- **HOT-5 — no interpreter per file touch.** A bash fast path appends the outcome row
  itself whenever Python would do nothing else. Python still runs for a cited path, a due
  fleet check whose HEAD moved, MEMORY.md, a possible worktree nudge, and anything it cannot
  parse exactly. The rows match Python's field for field, so KPI-2 is unchanged on a
  replayed fixture. Median Python spawns per human prompt that touched files, replayed:
  hippo 8 → 2, emgl 4 → 1.5, Skyline 8 → 2. (`mcp_tool` hooks were ruled out by PLT-1's
  receipts: a failed call is invisible to the model.)

**Calm surfaces**
- **CLM-1 — the calm SessionStart digest (opt-in).** It has four parts: an integrity lane
  that is never cut; orientation (the fleet line, the resume card, relevant-to-work, the
  portable floor); one next-best action; and one counted line of everything else queued.
  The whole digest aims at 2,000 chars. On copies of each corpus (full → calm): hippo
  7,344 → 1,796, emgl 8,997 → 1,824, Skyline 8,919 → 1,933. A corrupt index still shows the
  integrity lane.
- **CLM-2 — the attention setting.** A calm/full switch: `HIPPO_ATTENTION`, then the boolean
  `calm_session_start` option (no `options` picker, which would break loading before Claude
  Code 2.1.271), then full. `HIPPO_MUTE` mutes signals by name. Integrity signals (venv,
  harness, corpus format, malformed memories, index, trust quarantine, and a new
  native-interference line) can never be muted.
- **CLM-3 — the resume card reads clean.** Themes are the human text of human turns, with no
  harness XML or paste wrappers. "You leaned on" names the three memories the session was
  served most, never "+54 more".
- **CLM-7 — a floor with hard edges.** Floor governance now models native memory's 200-line
  limit beside the 25 KB one, plus declared `floor_lint.section_budgets`. hippo refuses its
  own floor-pointer write past either limit or past its section's budget.
  `lint_floor --trim-report` replays recent prompts and says, per floor line, whether recall
  would still carry that memory without it.

**Write safety and compatibility**
- **RWY-3 — compare-and-swap corpus writes, repro first.** Both repros failed first: an
  interleaved MEMORY.md writer was erased, and a crash between create and backfill left a
  memory with no provenance. `atomic.write_text_cas` / `update_text_cas` now carry every
  corpus read-modify-write:
  - floor pointers;
  - verdicts and citation backfill;
  - the `.format` marker;
  - typed edges;
  - dream edges and their undo (which also stops truncating in place);
  - pack merges;
  - the hard-set fixture.

  `new_memory` stages, backfills and then `os.link`s, so a memory is born whole. An AST
  registry fails the suite on any corpus read-modify-write left on a plain write. The floor
  edits moved to `new_memory_floor.py` to make room.
- **FMT-3 — readers refuse a newer corpus format.** recall injects nothing, SessionStart
  shows one integrity line, and JIT stays quiet, each naming the fix. A garbled `.format`
  is now named instead of silently reading as format 1. doctor compares
  `installed_plugins.json` with the version the process actually runs.
- **PLT-2 — a declared minimum Claude Code.** 2.1.269 is checked through `AI_AGENT`, which
  hooks inherit. That isn't documented; PLATFORM.md §6 dates the receipt. doctor prints it,
  and SessionStart names an older harness.

**Ledger and dogfood**
- **CON-4 — `ROADMAP.v2.yaml` is the one live ledger.** It holds all 59 v2 items with
  status, the unchartered threads (LDG-1, growing-pains S4–S7) and the twelve rulings. A
  test keeps it in step with ROADMAP.v2.md. The five `ROADMAP.enhancements*.yaml` files now
  open with a HISTORY header.
- **OBS-7 (operational, no code).** hippo's own corpus:
  - 5 dream-proposed contradiction pairs, each judged not conflicting;
  - 18 pending captures discarded, every one covered by an existing memory or the code;
  - the withheld memory, already re-consented.

  `cite_derivation: 4` stays, on purpose, as FMT-4's first rehearsal target.

## v1.40.2 — 2026-10-03 — "Filled in on load"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. A patch for a defect v1.40.1's receipts uncovered. On
Claude Code 2.1.286 and 2.1.289 the Bash tool gets no `CLAUDE_PLUGIN_DATA` and no
`CLAUDE_PLUGIN_ROOT` on any surface, the interactive terminal included. Every skill's bash
preflight read `${CLAUDE_PLUGIN_DATA:-}`, so every `/hippo:*` skill stopped in the terminal
too. The 11 routed skills fell back to their MCP tools. The 7 terminal-only verbs
(`export-agents`, `import`, `promote`, `promote-rule`, `publish`, `remove`, `review`) had no
working route anywhere.

**Operator action: none required.** Update the plugin; the skills' bash flows run in the
terminal again.

- **INT-20 — the skills pin the paths Claude Code fills in.**
  - Claude Code writes a bare `${CLAUDE_PLUGIN_DATA}` / `${CLAUDE_PLUGIN_ROOT}` into a
    plugin skill's text when the skill loads, in the terminal (2.1.289) as on Desktop
    (2.1.286). Every preflight now opens by exporting both from that bare form, then
    checks them. A copy Claude Code did not fill in (the SKILL.md file itself, or a Claude
    Code that substitutes nothing) still stops at the guard before any path expands.
  - The guard's message says what happened. The old one blamed an old Claude Code and
    suggested exporting `CLAUDE_PLUGIN_DATA` to `~/.claude/hippo-data`, an empty dir with
    no venv.
  - Each Bash call is a fresh shell, so the `$PY` a preflight set never reached the next
    block. Every block that runs hippo's python now pins the paths and resolves `$PY`
    itself, and sets the variables it reads. The exported data path also reaches the
    engine, which reads it for the model cache, `model.json` and its ledgers.
  - The 7 terminal-only skills stop on Desktop by their own check
    (`CLAUDE_CODE_ENTRYPOINT=claude-desktop`). Desktop fills the paths in too, so the data
    guard no longer stopped them there. None of their bash flows has a Desktop receipt
    yet, so Desktop behavior is unchanged: the 11 routed skills still take their MCP
    tools, and `surfaces.py` keeps its 7 `terminal_only` rows.
  - The contract tests run every preflight the way Claude Code delivers it, in a shell
    with no plugin env, and run it again unfilled to prove it fails closed. A lint holds
    every bash block to setting what it reads. The block extractor is now line-anchored:
    a fence in `consolidate` with an info string had hidden that skill's four later bash
    blocks from every block check.
- **PLATFORM.md §1** adds the interactive-terminal receipts: no plugin env in its Bash
  tool, skill-body substitution, no shell state between Bash calls, and an end-to-end run
  of `/hippo:review` and `/hippo:why` on 2.1.289. The SRF-1 input records the preflight
  route as built and lists what a Desktop bash route still needs.

## v1.40.1 — 2026-10-03 — "Nothing to translate"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` schema still **1**. ROADMAP.v2's patch candidate CLM-8, rescoped by its
receipts. Typed `/hippo:*` commands now run in the Claude Desktop app's Code tab: on
2026-10-03 a typed `/hippo:doctor` loaded its skill, which routed to the `doctor` MCP tool.
In July the desktop app refused typed plugin commands. hippo was still telling Desktop users
they would fail, and SessionStart appended a 1,723-char note that mapped every verb to an
MCP tool.

**Operator action: none required.**

- **CLM-8 — the Desktop routing note is retired.**
  - Desktop SessionStart output is now byte-identical to the terminal's. A Desktop session
    whose context names a `/hippo:` command carries 1,725 fewer chars (the note and its
    separator), and an over-budget session keeps that budget for its own signal.
  - Nothing in the note still needed saying at session start. The 11 routed skills send
    themselves to their MCP tools. The 7 terminal-only skills (`export-agents`, `import`,
    `promote`, `promote-rule`, `publish`, `remove`, `review`) say so in their own preflight.
    The producer that needs a repair tool names it.
  - The doctor tool's closing line, the two Desktop onboarding nudges and both READMEs no
    longer say typed commands are terminal-only. A lint fails the suite if a shipped string
    or README says it again.
  - **Kept, unlike the roadmap's first draft:** the "Surface routing" sections in the 11
    skills and the `terminal_only` rows in `surfaces.py`. The Desktop Bash tool still gets
    no `CLAUDE_PLUGIN_DATA`, so the skills' bash flows still can't run there, and those
    sections are what route them. Their Desktop cue named the retired note; it now reads the
    session context, `CLAUDE_CODE_ENTRYPOINT`, or the preflight stopping on an unset
    `CLAUDE_PLUGIN_DATA`.
- **PLATFORM.md §1 records the Desktop receipts**, each with its method:
  - the typed `/hippo:doctor` run;
  - no plugin env in the Desktop Bash tool, while `bin/hippo` is on its `PATH` (where it
    falls back to bare `python3`);
  - the Desktop MCP server now uses the terminal's plugin-data dir (`hippo-hippo`); in July
    it had its own (`hippo-inline`). The README's troubleshooting entry is dated to match;
  - Claude Code substitutes a bare `${CLAUDE_PLUGIN_DATA}` in a skill body when it loads
    the skill, but not the preflight's `${CLAUDE_PLUGIN_DATA:-}`;
  - the Bash tool of a headless terminal `claude -p` has no plugin env either. An
    interactive terminal was not probed.
  - It closes with an input note for SRF-1 (v1.42): two ways to give the bash flow a route
    from Desktop.
- **Still open:** plugin install end to end on Desktop. Claude Code's docs say it works;
  hippo has not run it, so the README's install step stays in the terminal.

## v1.40.0 — 2026-10-03 — "Room, receipts, clean turns"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**; `stale.json` keeps schema **1** (one additive field). The first release of the
owner-ratified [`ROADMAP.v2.md`](ROADMAP.v2.md), all 14 of its v1.40.0 items. Four modules
get room to grow. Machine-generated turns stop reaching recall. Durable receipts start
recording, so every later v2 claim is measured on more than 2.3 days of ledger. The README
stops claiming what the field telemetry disproved.

**Operator action: none required.**
- The first SessionStart after updating rewrites `stale.json` with the armed set. From then
  on, recall's verify-at-use banner names only what SessionStart arms.
- Four doctor lines are new: `hook_wall`, `kpi_rollups`, `surface_usage` and
  `native_auto_memory`. The last one warns if Claude Code's auto memory is turned off or
  redirected, because either stops hippo's floor from loading (see `PLATFORM.md`).
- Recall-ledger rows change meaning in two places: `names` is now what was served, and
  `query_preview` is the prompt's human text. Compare KPIs across the v1.40.0 boundary with
  that in mind.

**Runway**
- **RWY-1 — the four at-cap modules are pre-split (pure code motion).** The hook/CLI entry
  moves to `recall_hook.py` (`recall.py` 1695 → 1364; pin 1637 → 1424). `dream.py`'s CLI
  moves to `dream_cli.py` (900 → 642). The `stale.json` cache moves to `staleness_cache.py`
  (896 → 764). `reconsolidate.py`'s CLI moves to `reconsolidate_cli.py` (875 → 726). The
  five `pack_*` schemas move to `mcp_schemas_packs.py` (958 → 798). Each of the four now has
  at least 120 lines of runway. Old import paths and `python -m` entries still work, and the
  hook spawns `memory.recall_hook` directly. Bench recall output (hook + CLI, BM25 + dense)
  is byte-identical before and after.
- **RWY-2 — one frontmatter accessor.** `fm_access.fm_get` replaces 25 hand-rolled
  flat-or-nested reads in 13 modules. Each call states its precedence (`falsy=`,
  `nested_first=`), and a grep test keeps the idiom inside the accessor. A process-local
  flat-read counter is the signal FMT-1 will report. One defect fixed, repro first: the
  export receipt ignored a flat-shape `confidence:` that recall ranks on.

**Clean turns**
- **HOT-1 — machine turns never trigger recall** (completing v1.39.1's slice).
  `scheduled-task` and `!`-bash turns join the one envelope list. `turn_class` names each
  prompt's trigger class (human, task-notification, agent-message, cross-session-message,
  scheduled-task, bash-input, system-reminder-only). An envelope left open at the start
  (an 80-char preview, a message cut short) owns the rest of the text. A machine turn skips
  recall, the RCL-3 rescue and both ledger rows. The rescue blends only human text, and the
  ledgers store the human text, never harness XML.
  - Receipts: on the v1.39.1 base, 6 of 12 machine-turn fixtures (one per class, full and
    truncated) still injected; now 0.
  - Replaying every retained hook row on six local corpora, each machine row that used to
    inject now injects nothing: hippo 142, em-growth-labs 389, Skyline 184.
- **HOT-4 — one staleness truth.** SessionStart persists the subset it arms (VOL-1, TYPE-1,
  minus demoted and snoozed) into `stale.json`, and recall banners only that subset. On
  hippo's own corpus: 49 bannered before, 1 now, which equals SessionStart's armed count.

**Receipts**
- **OBS-1 — rotation-proof daily rollups.** Each recall-hook run and SessionStart folds into
  one durable row per active day per corpus: prompts by trigger class, backend mix,
  abstentions, injected chars, shell wall and latency histograms, SessionStart chars and
  dropped producers. Rows are capped at 365 days, survive ledger rotation, and update under
  an flock. Doctor's `kpi_rollups` line reads 30 days of them.
- **OBS-2 — every surface use is counted.** This covers MCP tool calls (with their
  `action`), `hippo <verb>`, every skill preflight, and hook spawns and failures. Bash-only
  surfaces append a spool line without spawning Python. Doctor's `surface_usage` line prints
  30-day per-verb counts, the input SRF-3 and SRF-8 need before removing any name.
- **OBS-3 — rows log what was served.** Floor- and cooldown-collapsed entries move to a
  separate `collapsed` list, so usage aggregates stop counting every floor memory as
  recalled on every prompt. Hook rows had named a median of 28 memories against k = 10.
- **OBS-4 — the hook's wall time, measured from the shell.** `hippo_stamp_t0` stamps
  epoch-ms with no spawn on bash 5, and the hook row logs `wall_ms`. Doctor's `hook_wall`
  line shows the gap that in-process latency never saw (bench corpus: logged 5–31 ms
  against a wall of 58–88 ms).
- **OBS-6 — trust drift's dominant source.** Across three corpora, every drifted file was
  classified by arrival. em-growth-labs' 28 all arrived by merge from worktree branches,
  their bytes written there by hippo verbs pinned to the worktree copy. Those verbs folded
  into a consent record keyed on the worktree, which had none, so the fold was a silent
  no-op. A write in a linked worktree now also extends the main tree's consent record.
  Hand edits still drift; authorship, never git, is consent.
- **OBS-9 — tests never write the live ledgers.**
  - Three end-to-end tests had been appending fixture verdicts to the developer's real
    ledger, and two write paths had been logging threat findings beside the launch dir
    instead of the corpus handed to them. Both are fixed.
  - An autouse guard runs every test from a tmp dir.
  - The rows already leaked are quarantined from every KPI reader: 752 of hippo's 1,025.
    The real graduate share is 185/242.

**Platform and native memory**
- **PLT-1 — dated receipts in [`PLATFORM.md`](PLATFORM.md)** (Claude Code 2.1.286).
  - `mcp_tool` hooks substitute `${prompt}`, `${session_id}` and `${cwd}`, and reach
    `plugin:hippo:hippo`. Their reply reaches context only as JSON `additionalContext`.
  - Turning auto memory off stops `MEMORY.md` loading, and a redirected
    `autoMemoryDirectory` bypasses hippo's symlink. A CLAUDE.md import loads the floor
    either way.
  - A general-purpose subagent received the floor under both channels.
  - An edit through the native memory path stamps the file; the same edit through the repo
    path does not.
  - `userConfig` values reach the MCP server but not the Bash tool.
  - `PostToolBatch` carries no `batch_id`, and async hooks are abandoned when the process
    exits.
  - Still open: a typed `/hippo:doctor` on Desktop needs a person at the keyboard.
- **NAT-1 — native auto memory, detected.** Doctor's `native_auto_memory` line reads
  `autoMemoryEnabled` (local, project, user), `CLAUDE_CODE_DISABLE_AUTO_MEMORY` and
  `autoMemoryDirectory`. It also counts corpus files carrying native's stamp without hippo
  provenance, and untracked ones.

**Contract and honesty**
- **CON-1 — doc drift fixed, and fact-linted.**
  - Fixed: UPGRADING's index schema (6 → 7), README's skill count (16 → 18), the `bin/hippo`
    usage line (adds `sleep`), and the stale LIF-8, OQ-9 and DRM-2 markers.
  - `ROADMAP.v2.md`'s baselines are restated on verdicts only.
  - The fact pins now cover UPGRADING, both READMEs and the usage line.
- **CON-2 — the falsified claims are gone.** "Recall costs zero tokens" and "no other tool
  checks whether the code a memory cites has moved" are out of the README, and the native
  "static and unranked" line now says what native does. Recall calls no model and no
  network; what it injects is context, and doctor counts it.

## v1.39.1 — 2026-10-03 — "Not something you asked"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**. One defect fix, the first slice of ROADMAP.v2's HOT-1. Harness traffic that reaches the
UserPromptSubmit hook as a prompt was being treated as something the user asked. Three planes
each kept their own copy of the harness tag list, and none of the copies knew the desktop
app's subagent hand-backs (`<agent-message>`) or messages from other local sessions
(`<cross-session-message>`). On em-growth-labs, one lived-in draft run queued 25 rows, all 25
of them hand-backs, and deleting the rows did nothing because the next refresh re-added them.

- **HOT-1 (part) — one harness-envelope list, read by every plane that needs it.**
  - New `memory/harness_envelopes.py` holds the envelope tags (task-notification,
    system-reminder, local-command-stdout, agent-message, cross-session-message) and the
    wrapper tags. It also holds `is_envelope_preview`, which matches an opening tag by name
    alone because query previews are cut at 80 chars, closing tag and all.
  - `clean_query` builds its block and marker regexes from that list. It also stops mining
    identifiers out of envelope bodies. That was a separate leak: v1.39.0 read the raw prompt
    for mining, so a stripped task notification came back as its own output-file path, and a
    cross-session message as its sender's socket address.
  - The RCL-3 rescue no longer revives an envelope-only prompt from the previous turns'
    previews, and it never blends an envelope preview into a terse follow-up.
  - The lived-in drafter skips both new envelope kinds, truncated or not.
  - Capture leaves envelope previews out of a seed's `query_previews`. That clears them from
    the SessionStart resume card, the triage prompt, the pending-queue listing and the
    salience score.
  - A structural pin fails the suite if any other `plugin/memory` module spells an envelope
    tag name in a string constant, so a second copy cannot drift again.
- **Measured** on real hook-form prompts from em-growth-labs transcripts. `clean_query` used
  to return a query for 503 of 510 task notifications, 87 of 87 hand-backs and 61 of 61
  cross-session messages. It now returns one for none of them (0 of 512, 87 and 61).
  `recall.py` drops two lines (1697 → 1695, back under its pin).
- **Still open in HOT-1 for v1.40.0:** `scheduled-task` and `bash-input` turns still reach
  recall; the ledgers still store the raw prompt rather than the cleaned one; the
  ledger-window replay is still to run.
- **Operator action:** rows already queued in `.claude/.memory-pending/recall_hard_set.drafts.yaml`
  stay until you prune them, since the drafter only appends. After the prune they do not come
  back. Capture seeds already pending keep their previews until drained.

## v1.39.0 — 2026-10-01 — "What the index already knew"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**, link cache still
**6**. **Operator action: none.** This is the owner-approved first step from the v1.38.0
hook-path write-up: before considering serving hook recall from the resident MCP server,
stop redoing per-prompt work the index already holds, then re-measure. Measured on the
em-growth-labs field corpus (999 project memories plus a 28-memory user tier). A warm recall
spent most of its time on recomputation rather than on the model:
- re-counting BM25 over all 3,431 fused docs, because a user tier existed;
- pure-Python YAML-parsing 200 frontmatters for the mid-session drift check;
- cyclic-GC passes over the loaded index.

- **PRF-6 — the fused index reuses each tier's persisted BM25 stats.**
  - `_merge_loaded_indexes` no longer recomputes `compute_bm25_stats` over every fused doc.
    It merges the stats each tier's index already persisted, doing only per-token work
    (document frequency, first doc, IDF in the same order).
  - Postings lists are assembled lazily on first read (`_MergedPostings`), since a query only
    reads its own few tokens.
  - A tier that lost entries to a slug collision (a promoted memory lives in both tiers)
    recounts only its own kept docs. The project tier never loses a collision.
  - A tier whose persisted stats don't describe its loaded docs sends the merge back to one
    full recompute, as before.
  - The result equals recomputing, down to dict order and float bits. A hypothesis property
    test pins that over random tiers with collisions. Field corpus: the tier merge went from
    ≈125–300 ms to ≈13 ms in isolation.
- **PRF-6 — frontmatter parses through libyaml.** `parse_frontmatter` uses PyYAML's
  `CSafeLoader` when the wheel ships it. It produced identical output on all 1,764 real
  frontmatter blocks across every corpus on the dev machine, and is ≈12× faster. Pure-Python
  PyYAML and the vendored miniyaml keep `yaml.safe_load`. The drift check went from ≈360 ms
  to ≈35–55 ms per prompt.
- **PRF-6 — the hook's one-shot process runs without cyclic GC.** `python -m memory.recall`
  disables cyclic GC for its lifetime. Each collection pass rescanned the loaded index's
  JSON containers (≈70 ms of a warm recall). It is guarded to the module-as-script path, so
  tests and the MCP server (which call `recall()` in-process) keep normal GC.

**Measured, end to end** (fresh-process hook runs, main vs this tree, alternating, 18 each,
host load ≈23 on 16 cores):

| | main | this tree |
|---|---|---|
| hook wall time p50 | 581 ms | **426 ms** |
| logged `latency_ms` p50 | 440 ms | **286 ms** |
| top-k results | — | identical for every query |

Warm in-process recall: median ≈870–1030 ms → ≈420–480 ms at load 23–38.

Serving hook recall from the MCP server stays unbuilt. It would now save only the
interpreter start and the model load, and that decision should wait for the
uncontended-slice numbers v1.38.0 now records. Pins: `tests/test_recall_tier_bm25.py`.

## v1.38.0 — 2026-10-01 — "The load you were under"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**. **Operator action:
none.** Rows logged before this release carry no host load, so doctor reports them as
unclassified until new recalls accumulate. Commissioned from a 2026-10-01 doctor pass on the
em-growth-labs field corpus (hippo 1.36.0, before v1.36.1 and v1.37.0 shipped the same day),
which warned `hot-path p95 = 2339ms over 534 recall(s) — ABOVE the 1500ms per-prompt budget
(KPI-3). A heavier model or new per-import cost likely regressed it.` That attribution was
wrong. Over the corpus's 577 recall events
(one model, all 1.36.0): p50 473ms, p95 2511ms. The tail was not first-call-of-session (p95
1903 first-in-session vs 2529 later) and not hippo's own concurrency (p95 2472 for events
with no other recall within ±5s). The host was running at load average 33–43 on 16 cores
(about 37 Claude sessions plus their test suites and headless-Chrome render gates). Capping
threads made no difference. The ledger had no host-load field, so nothing could tell
contention from a regression.

- **MSR-7 — every recall row records host load, and KPI-3 is judged on the quiet slice.**
  `log_recall_event` stamps `load1` (`os.getloadavg()[0]`) and `cpus` (`os.cpu_count()`) on
  every channel. The fields are additive and absent where the platform can't report them
  (no `getloadavg` on Windows, an `OSError`, an unknown CPU count). They are never a guessed
  0. Doctor's `hot_path_latency` line now reports the p95 overall and over the
  **uncontended** slice (`load1 / cpus < 1.0`; at 1.0 or above the run queue is at least as
  long as the core count, so a CPU-bound recall waits for a core):
  - **Breach in the uncontended slice:** the existing regression wording, now with both
    numbers.
  - **Breach only in the contended slice:** `p95 X ms overall, Y ms uncontended — the tail
    tracks host load (median N/cpus CPUs on contended recalls), not hippo`. Status is ok,
    because there is nothing in hippo to fix.
  - **Rows without the fields:** counted as unclassified and never put in either slice. A
    breach over unclassified rows, or over fewer than 20 uncontended rows, is named with no
    cause blamed.

  Every message carries the `uncontended / contended / unclassified` counts. Pins:
  `tests/test_doctor_host_load.py` (contended-only attribution, uncontended breach,
  all-unclassified, mixed old+new ledger, threshold boundary and malformed load fields) and
  `tests/test_telemetry.py` (fields recorded; absent on no-`getloadavg` / `OSError` /
  unknown CPU count); `test_concurrency`'s ledger key pin admits the optional pair.
- **Measured, not built — the hook pays a fresh interpreter and model load per prompt.**
  `memory_user_prompt.sh` spawns `python -m memory.recall` on every prompt, and
  `latency_ms` starts after interpreter start and imports, so the ledger understates the
  wait by 0.4–1.1 s per prompt (measured at load 46–66 on 16 cores). A recall with the model
  already loaded still costs 0.65–1.2 s here, most of it per-call frontmatter YAML parsing
  and BM25 stats recomputed on every call. Serving hook recall from the resident MCP server,
  and the cheaper per-index caching that would help both paths, are written up in the
  release PR for an owner decision.

## v1.37.0 — 2026-10-01 — "Folded, not gone"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**; the link cache
`links.json` moves **5 → 6** (a derived cache — it rebuilds itself on the next refresh, no
action). **Operator action: optional, one line** — a corpus with a fold ritual declares its
digests in `.claude/memory/.format` (below); an undeclared corpus behaves exactly as before.

- **GRF-7 — a link into a folded memory is not edge rot.** The em-growth-labs fold ritual
  retires an idle lane by moving its text into a digest — a `folded-*-rounds.md` family
  digest, where the slug survives as a `### <slug>` heading, or a `live-lanes-YYYY-MM-DD.md`
  day file, where it survives as a `- [<slug>](…)` row — and deleting the file. hippo
  resolves a wikilink to a file stem only, so every inbound link to a folded slug read as
  `dangling`, and doctor's edge-rot line could never clear. Re-pointing those links at the
  digests was refused corpus-side for a reason this release keeps: it would give six large,
  low-specificity digests ~80 inbound edges each and make them recall expansion's dominant
  hubs. So the fix is a classification, never an edge. A corpus declares its digests as
  filename globs — `"fold_digests": ["folded-*.md", "live-lanes-*.md"]`, the marker's third
  policy key after `volatile_paths` and `floor_lint` (operator-committed, no writer, read by
  `provenance.read_fold_digests`). A dangling wikilink whose target is on a declared
  digest's fold surface moves to an informational `folded` class beside GRF-1's
  `cross_tier` and GRF-6's `planned`: `memory.lint_links` and `memory.links --audit` list
  each as `src -> target (in <digest>)`, SessionStart's link-health line stops naming them,
  and doctor's edge-rot line counts only true rot and notes the folded count separately.
  Same guards as `planned`: an archived target is never masked, typed relations stay loud
  (a `supersedes:` into a folded slug disables the demotion it exists to cause), and the
  `--boundary` view stays fold-blind. Adjacency, `links.json`'s edge lists and recall's
  1-hop expansion are byte-identical with and without the declaration — asserted in the
  tests, and on the field corpus (63 digests, 905 surviving slugs, edge sets equal).
- **Measured on the field corpus before it shipped** (em-growth-labs, 989 memories,
  2026-10-01, read-only copy with the declaration added): audited edge rot **605 → 72**,
  533 reported as folded. What remains is real and corpus-side: 54 `superseded` edges (links
  into memories another memory supersedes — 40 of them into one), 17 dangling wikilinks
  (relative doc paths written as wikilinks, Linear ids, a few renamed lanes, one link to a
  day file that was itself folded), and 1 typed `supersedes:` into a deleted memory.
- **The fold surface rides `links.json` v6** (`folded` + the `fold_digests` it was read
  under), so the SessionStart producer still classifies with zero memory-file reads; its one
  corpus-dir read is the small `.format` marker, compared so that editing the declaration
  reads as a cache miss (a stat sweep cannot see `.format`). Recall's `load_edges` never
  reads either key. 16 tests in `tests/test_links_folded.py` on a fixture corpus (a digest
  with headings, a day file with rows, a truly dangling link, an archived target, a
  lookalike heading in an undeclared file, a fenced heading). GRF-7 was recorded deferred in
  v1.35.0; it ships reshaped — corpus-declared digests and two exact surface forms rather
  than any heading in any live memory, so a stray heading cannot quiet real rot.

## v1.36.1 — 2026-10-01 — "Defined before it runs"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **6**. One defect fix, found
in the installed v1.36.0: the floor lint's own terminal command crashed on every run.

- **FLR-2 — `python -m memory.lint_floor` runs again.** The module's
  `if __name__ == "__main__":` guard sat above `floor_governance` and
  `format_governance_summary`, which FLR-1 added below it. A `-m` run executes the module
  top to bottom, so `main()` ran before those defs existed and every invocation died with
  `NameError: name 'format_governance_summary' is not defined`. Importers (doctor's
  floor-governance line, the SessionStart `floor` producer, the edit-time nag) finish the
  import first and were never affected, and neither were the in-process tests, which is
  how it shipped. The guard is now the module's last statement. Two new pins:
  `test_floor_governance` runs the real CLI as a subprocess against a fixture corpus whose
  `.format` declares `floor_lint` (clean floor exits 0; a banned-token floor exits 1 with
  the governance line and no traceback), and `test_main_guard_last` is a structural check
  over every `plugin/memory/*.py`: a `__main__` guard followed by any more top-level code
  fails the suite. A sweep of every module found `lint_floor` was the only one.

## v1.36.0 — 2026-09-17 — "The directory you wrote"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**; citation derivation **5 → 6** (ORC-5 — the resolver
moved, an extractor-class change on the DRV-2 axis). **Operator action: one**, for a corpus
stamped v5: doctor and SessionStart name the older derivation and route to the per-item,
consent-gated `rederive` worklist (MIG-1); nothing migrates automatically. This is the
"own measured round" v1.35.0 promised, run the same day on the same field corpus
(em-growth-labs, 579 memories, Linear GRO-1745) once that corpus was v5-clean.

- **ORC-5 — among several same-named files, the token's directories may pick one.** v5
  dropped every directory-qualified token whose basename was ambiguous (`account/http.js`
  among 59 `http.js`), pinned as the accepted miss. `resolve_citations` now keeps such a
  token when its tail pins exactly ONE tracked file — the ORC-4 discipline (the token's
  directories must be the path's tail) applied to the multi-match case, not a relaxation of
  it: a tail matching two files still drops, another repo's `apps/api/http.js` still drops,
  a bare ambiguous basename never gains, and `count/http.js` is not `account/http.js`. One
  resolver, so `unresolved_citations`, `backfill_file`, `reverify_file` and
  `rederive_preview` all move together; `legacy_basename_repoints` is untouched (v4 never
  bound an ambiguous basename, so ORC-5 adds nothing to its report). **Measured before it
  shipped:** on the v5-clean field corpus the rule binds 133 citations in 71 memories onto
  76 files, every one the file the body names by its short directory form (a surface's
  `views.js` / `http.js` / `db.js`, an ingest package's `tests.py`); 4 tail-ambiguous tokens
  stay dropped; the one wrong binding is a memory that quotes `account/http.js` as an
  example, which `cited_paths_exclude` pins. That review — 66 memories returning to the
  worklist at once (five of the 71 already carried the path) — is the reason this is its
  own derivation version and its own release
  rather than a clause inside ORC-4's. `CITATION_DERIVATION_VERSION` 5 → 6 with its
  history entry; the doctor nudge names the v4 and v5 gaps in words.

## v1.35.0 — 2026-09-17 — "A derivation you can finish"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**; citation derivation **4 → 5** (ORC-4 + CUR-2 — the
resolver moved, so this is an extractor-class change on the DRV-2 axis). **Operator action:
one**, and only for a corpus already stamped v4: `/hippo:doctor` and SessionStart name the
older derivation and route to the per-item, consent-gated `rederive` worklist (MIG-1) —
nothing migrates automatically. Commissioned, like the four releases before it, from the
em-growth-labs field corpus: a 419-memory MIG-1 re-derive worked per item on 2026-09-17
(579 memories, Linear GRO-1745), every finding reproduced against the shipped v1.34.0
functions before a line changed. The theme is one sentence: **hippo could start a
migration it could not finish.** One memory could never be written again, a wrong citation
could be pruned but never stay pruned, the stamp that ends the migration could therefore
never be earned, and a doctor ✘ named two remedies that were both shut.

- **COR-24 — the insert walk takes the FIRST-level indent, and no writer claims a nested
  map's child.** COR-9's walk took the insert indent from the last indented KEY in the
  `metadata:` block. When the block's last key (after the provenance triplet is stripped)
  is a nested MAPPING — hippo's own `edge_origin:` dedup-review stamp is one — that last
  key is the map's CHILD, so `cited_paths` / `source_commit` / `source_commit_time` were
  written at the child's indent and YAML folded them INTO `edge_origin`. The damage guard
  refused the write (no corruption ever reached disk) and thereby made the file
  permanently un-writable by `rederive`, `--refresh-one` and `--reverify`: hippo's writers
  produced a shape its provenance writer could not round-trip. The indent now comes from
  the block's first key (a block mapping's first entry sets the indent every sibling
  shares; a comment line's indent is ignored); the insert position is unchanged. The audit
  of every caller found the same class from the other side: the owned-key regexes match at
  ANY indent, so a nested child that merely shares an owned key's name (`pack_info:` →
  `source_commit:`) was stripped or rewritten as if it were the memory's own. One new
  primitive, `_own_scope_key_lines` (top level, or a direct child of `metadata:` — the only
  two scopes any reader resolves), now gates `strip_frontmatter_keys`, `_has_cited_paths`,
  `links.add_typed_relation` / `remove_typed_relation`, and `dream_generate`'s
  `_set_confidence` / `_set_cited_paths`; the two typed-relation in-place rewrites also
  join the shared COR-20 `_value_run_end` rule instead of their own `- item` loop. The
  report's minimal repro sits beside COR-9's block-list fixture; a second test drives
  every writer on the walk (`set_invalid_after`, both typed-relation verbs, both dream
  setters, `_stamp_last_verified`, `_stamp_verified_by`, `_stamp_pack`) against the shape.
- **ORC-4 — a directory-qualified token must suffix-match.** `resolve_citations` fell back
  to `basename_index[token.rsplit("/", 1)[-1]]` whatever directories the token named.
  Measured on the field corpus: 21 such resolutions, **11 wrong** — another repo's file
  (`apps/api/routes/admin.py` → `ingest/nightly_steps/admin.py`), a never-built module
  (`ingest/ga4/audit.py` → `ingest/impact/audit.py`), an untracked `.handoff/x/census.mjs`
  → a tracked skill script of the same name. Each bound a memory to a file its claim is
  not about — the outcome this module's own comments call the worst one. A
  directory-qualified token that is not itself a tracked path now keeps a basename
  candidate only when the candidate path ENDS WITH the token, after leading `./` and `../`
  segments are normalised away; the basename must still be unique. `../views-kit.js`
  resolves by its tail, and a `../`-relative token must still pin exactly one file.
  (Letting a suffix pick one file among several same-named ones was tried and cut: it
  turned the field corpus's 21-memory worklist into 98 — its own measured round.) The accepted miss, pinned honestly: a slash-joined PAIR
  (`patterns.json/vocabulary.ts`) no longer resolves its last half. `rederive_preview`,
  `backfill_file`, `reverify_file` and `unresolved_citations` stay on the ONE resolver.
  **The migration half:** CUR-1 preserves any stored path whose file exists, so a v4
  corpus would have KEPT every wrong re-point silently and could have stamped v5 while
  still bound to the wrong files. `legacy_basename_repoints` identifies exactly the
  bindings only the v4 fallback could have made; the merge drops them, and the worklist
  (`- loses`, with a `↳ … bound by basename alone from <token>` line) and the rot line
  (its own ORC-4 clause — never "no longer in the repo", never a fake deletion) name the
  cause. A stored path the body ALSO names properly stays. `CITATION_DERIVATION_VERSION`
  4 → 5 with its history entry and the SessionStart nudge's v4 gap clause.
- **CUR-2 — `cited_paths_exclude`: a deliberate prune that holds.** `rederive_preview`
  computed `after = derived + kept`, so a DERIVABLE path removed from the frontmatter by
  hand came straight back as a gain, the worklist never emptied, and `action='stamp'`
  refused forever — the keep-line's advice ("edit the memory's frontmatter to prune
  deliberately") only ever worked for NOT-derivable citations. A memory may now carry
  `cited_paths_exclude:` (under `metadata:` or top-level; a list of repo paths, `./`
  normalised): owned by the human, **never written by a derivation**, honoured
  identically by the initial backfill, `--refresh` / `--refresh-one`, `--reverify`, and
  the `rederive` preview and apply — all five now call one `derive_citations` →
  `merge_citations`, so the preview and the write cannot disagree and the stamp's
  earned-empty-worklist proof stays sound. The COR-9 damage guard covers it as a key no
  writer owns (a rewrite that alters or drops it refuses). Held-out paths are a receipt,
  not a silence: a new `excluded` result key, an `ℹ excluded` line (never a ⚠ — it is not
  rot; a prune that empties `cited_paths` still says the memory is now staleness-EXEMPT),
  a `⊘ excludes` worklist line, and a standing worklist hint on both surfaces. This also
  covers the class no mechanical rule can fix: a bare generic basename unique in THIS repo
  (`plan.json`, `catalog.py`, `ci.yml`, `.env.example`) inside a memory plainly about
  another one. Pack extraction strips the key with the citations it prunes (it names this
  repo's paths). Additive, optional, human-owned — not a `corpus_format` event (the CLB-2
  `verified_by` precedent) — but part of what "derived by v5" asserts.
- **DRM-7 — a ghost dream edge can be retired.** Doctor's "dream stamp/ledger MISMATCH —
  N active ledger edge(s) with no on-disk stamp" named two reconcile routes that could both
  be shut: `--undo` is byte-exact and refuses when the stamped line is missing or the
  source is gone (correctly — it has nothing to reverse), and git history only helps if
  the stamp was ever committed. Field corpus, three rows: a source memory deleted by a
  compaction commit (a plain delete, not `archive_memory` — no file, no `archive/` copy),
  and two rows whose ledger lines were committed while the stamped lines never reached a
  commit. New per-edge verb `python -m memory.dream --retire-ghost <edge-id>
  [--reason …]` (MCP: `dream` `action='retire_ghost'`, `edge_id`, `reason`) appends the
  superseding `state: "undone"` line with `retired_ghost` / `retire_cause` /
  `retire_reason` — the `archive_draft` idiom through the existing `_mark_dream_rows`
  writer, append-only, no memory byte touched — and ONLY after proving the ghost: the row
  is ACTIVE and no readable `*.md` in the corpus root or `archive/` carries its
  `<!-- dream: … edge=<id>` stamp, the exact surface doctor reconciles. A stamp found
  anywhere refuses toward `--undo`; an unreadable file refuses (absence unproven); prose
  that merely mentions the edge id is not a stamp; there is no bulk form to call
  (signature-pinned). A retired pair stays a standing verdict — the next pass never
  silently re-stamps it. Doctor's fail now names each ghost's CAUSE (`source … DELETED — in
  neither corpus nor archive/` vs `stamp missing from <file>`), which is what makes a
  delete or fold outside `archive_memory` visible where it bites, and names the verb.
- **MIG-2 — `rederive` says what happened.** (a) `action='one'` printed "source_commit
  PRESERVED" on a memory that had NO `source_commit` — it takes the initial-backfill
  branch and baselines to the file's last commit. Right behaviour, false sentence: results
  now carry `baseline` (`initial` / `preserved` / `assigned`) and the line says which.
  (b) The worklist is computed against `git ls-files` at call time, so a sibling session
  staging files between the `worklist` read and the `one` write changed what got written
  (one field memory gained an archive path its reviewed diff never showed). `one` now
  previews at call time and prints an explicit `gained: … lost: …` line against the STORED
  frontmatter, saying what it means when that is not the diff you reviewed. (c) A memory
  file with no frontmatter at all was reported as "unparseable frontmatter — fix the YAML
  first", sending the reader after a YAML error that is not there; it now says **no
  frontmatter**. The CLI and the MCP tool share one rendering for the worklist items and
  the `one` result (`rederive_worklist_lines` / `rederive_one_lines`), so the two
  surfaces cannot drift — the CLI gains the baseline sentence it never had.
- **GRF-7 (roadmap only, deliberately not built) — folded-section awareness.** 478 of the
  field corpus's 499 "dangling" wikilink edges point at a slug that survives as a `###`
  heading inside a digest memory (a deliberate fold), so edge rot reads 499 where 21 are
  real. Recorded in `ROADMAP.enhancements2.yaml` with that evidence and the design
  constraint the field memory documents: it must be a lint CLASSIFICATION beside GRF-1's
  `cross_tier` and GRF-6's `planned`, never a graph edge (resolving the link would make
  six digests the graph's dominant hubs), and it needs headings carried through
  `links.json` to keep GRA-6's zero-read producer path — a schema bump that did not belong
  in a correctness release.
- **Code layout.** The citation layer — the extractor's vocabulary, the `git ls-files`
  oracle, the one resolver, the one merge policy — moved to
  `plugin/memory/provenance_citations.py` when the ORC-4/CUR-2 work crossed
  `provenance.py`'s size pin (pure code motion behind façade re-exports; it depends only
  on `provenance_env`, reached by module attribute so the zero-git test pins still bind).
  The four crash-contract writers stay AST-pinned to `provenance.py`. No new write site:
  DRM-7 appends through the already-allowlisted `archive._mark_dream_rows`. 46 new tests
  — `tests/test_provenance_field_round.py` (31), `tests/test_dream_retire_ghost.py` (14),
  and the COR-24 repro beside COR-9's fixture. Every defect-pinning test was run against
  the v1.34.0 plugin first and fails there; the controls (the right half of the ORC-4
  measurement, the no-exclusion stamp refusal) pass on both, by design.

## v1.34.0 — 2026-09-16 — "The tree you're standing in"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **4**. One item, commissioned
from the em-growth-labs field corpus by a bug that bit three separate sessions (2026-08-19,
09-09, 09-16) and had a documented *habit* instead of a fix.

- **SHP-7 — a linked git worktree resolves the MAIN checkout's corpus.** Every session in a
  repo whose rule launches them under `<primary>/.claude/worktrees/<name>/` used to resolve
  that worktree's git-checked-out **copy** of `.claude/memory/`: doctor reported a healthy
  corpus that was the branch's stale snapshot, the `.claude/.memory-pending` queue was a dead
  copy with different inodes, captures / reconsolidation / index builds landed in files that
  vanished with the worktree while the live corpus never changed, and SEC-1 refused applies as
  "corpus untrusted" because trust rows key on the repo root. `resolve_dirs` now starts from
  the main working tree when the launch dir's toplevel is a linked worktree (its `.git` is a
  file naming `<common>/worktrees/<name>`; the main tree is the common dir's parent, or
  `git worktree list`'s first entry for bare/custom layouts) **and** that tree carries a
  corpus — a subdir launch is mirrored into the main tree so SHP-2's nested-wins still
  applies. `repo_root` moves with it, so the trust gate, the projects-dir symlink check, and
  every derived sibling dir (`.memory-pending`, `.memory-index`, `.memory-telemetry`) key on
  ONE tree — a corpus in one tree with an index in another is exactly the class of lie this
  closes. This matches Claude Code's own native memory, which keys a worktree session's
  project slug on the main checkout. Session-local git facts stay on the worktree through the
  new `provenance.launch_root()`: the session-end capture still diffs the tree you edited,
  and the presence doc records the worktree's branch/HEAD (docs now carry a `tree` stamp and
  `_fresh_others` filters on it, so FLT-1/FLT-3 keep their documented per-working-tree scope
  although linked worktrees now share one telemetry dir). Escape hatches: `HIPPO_CORPUS_ROOT
  =<dir>` pins the start and disables the redirect; `HIPPO_MEMORY_DIR` is never redirected.
  Single checkouts, submodules (a `.git/modules/…` pointer is not a worktree), bare-repo
  worktrees, and a main tree without a corpus (a branch-only corpus stays local) are
  byte-identical to before — the probe is one `.git` stat on the common path, never a
  subprocess. The hooks' pre-Python guard (`hippo_corpus_present` / `hippo_floor_present` in
  `_resolve_py.sh`) consults the main tree for a worktree whose checkout carries no copy, so
  an uncommitted main-tree corpus still recalls from a worktree. **Doctor** now prints WHICH
  tree it resolved in the `resolved corpus:` line (`tree: MAIN working tree … (redirected from
  linked worktree …)` / `this checkout …` / `LINKED worktree …` / `OVERRIDE via …`), and a new
  `worktree_copies` check (`doctor_checks_worktree.py`) names a worktree's dead `.memory-*`
  copies from before this release — a dead pending queue WITH seeds warns, since nothing will
  ever drain it from there. 28 new tests in `tests/test_worktree_resolution.py` (a temp repo
  plus a linked worktree; the MEMORY.md inode pin; every override and non-redirect case; the
  doctor lines; the bash guard).

## v1.33.0 — 2026-09-01 — "Doctor, heal thyself"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0 (verified at the
cut); corpus format still **5**, index schema still **7**, citation derivation still **4**.
Commissioned, like the three releases before it, from the em-growth-labs field corpus — this
time by a 2026-09-01 live repair pass against the 505-memory corpus, with every finding
reproduced against the installed v1.31.0 before a line changed. The headline is that hippo's
own instruments were the defects: the pass's only hard doctor ✘ was a trap the plugin built
for itself, and four detector surfaces measured at or near a **100% live false-positive
rate** — the kind of scanner that trains its operator to ignore it, which is itself a security
regression. Side-by-side fixture doctor runs (installed 1.31.0 vs this tree) reproduce and
clear every finding. Shipped as the nine-commit PR #114 (merge `d39ec95`), plus the relanded
round-3 roadmap truing (#115).

- **DRM-2×TMB-3 — an archived memory keeps no live dream edges.** Archiving a dream-stamped
  source used to orphan its ledger rows: doctor's flat scan read every edge as a ghost (a
  permanent ✘) and the documented remedy refused, because `--undo` resolved only the corpus
  root. `archive_memory` now retires each row stamped in the moved file with a superseding
  `state: "archived"` line (the `archive_draft` idiom — append-only, no byte edit, the move
  stays one clean R100 rename); `restore()` reactivates exactly those rows; `--undo` falls
  back to `archive/<file>` byte-exactly with refuse-on-drift intact; and `check_dream_ledger`
  classifies the legacy trap (active row, stamp intact under `archive/`) as an inert-edge WARN
  naming the now-working remedy, while a true ghost stays a loud fail. The regret detector
  moved to `archive_regret.py` when `archive.py` crossed the size ratchet.
- **GRF-1 — the link plane learns the recall tiers.** 21 of the live corpus's 24 "edge rot"
  findings pointed at memories PROMOTED to the user tier — resolvable at recall every session,
  reported as rot forever. `lint()`/`graph_audit` now classify targets that resolve in the
  user or TEA-3 private tier into a distinct `cross_tier` non-rot class; SessionStart stops
  nagging them and doctor's rot count means what it says. `boundary_lint` stays deliberately
  tier-blind (PR #67's expected-not-error contract, pinned by test), and deliberate forward
  references stay advisory `dangling` per CLB-1.
- **CAP-3 — an existing filename can no longer dry-run as novel.** The own-name index
  exclusion (the stale-index self-match guard) GUARANTEED an exact-name twin never surfaced,
  so `check_candidate` cleared a committed 5,962-byte file as `route: "add"`. An on-disk
  collision now hard-routes to review ahead of the similarity heuristic, carrying the live
  file's description; `import_mdc` keeps its documented idempotence (a same-slug re-import
  still rides the exclusive-create refusal).
- **RUL-2 — a dotted ref can live in a YAML mapping, not just a `.py` module.** CLAUDE.md
  citing `meta.mechanisms` (a path under `meta:` in a 1.7MB data file) read as rot because the
  repo also had exactly one unrelated `meta.py`. An about-to-flag ref is now tried as a nested
  mapping path against tracked YAML/JSON/TOML (lazy, cached, 8MB cap sized by the motivating
  live file). `tomllib` is stdlib only since 3.11: on 3.9/3.10 the TOML leg degrades to the
  pre-fix verdict, pinned both ways after the first PR run caught exactly that.
- **SEC-20 — dictionary-word structure, the signal the SEC-16 scope pin named.** The entropy
  catch-all flagged 23 of 505 files; every distinct triggering core was a camelCase identifier
  in prose, zero real credentials. A case-run classifier (letters-only, lowercase-majority,
  word-length lowercase runs; `+`-joined lists judged per piece) takes the live count to **0**
  while every SEC-16 must-fire vector still fires — all 26 live cores are pinned as a
  calibration battery, and the one accepted miss (a camelCase-joined passphrase) is pinned
  honestly.
- **COR-23 — machine dream provenance is not a threat payload.** All five comment-flagged
  files held only the plugin's own `dream:links` grammar — and Tier-A is the pack-import HOLD
  plus publish-preflight set, so a machine stamp made its memory unpublishable. Exemption is
  byte-exact grammar, never prefix (every near-miss still flags; a forged stamp is caught by
  `check_dream_ledger` as an orphan); ED-3's lint-only decision is untouched. Capital Σ joins
  the COR-22 math set on live evidence (Σlanes/Σmin/Σtheir/Σcoverage were the only surviving
  homograph findings) — it passes the set's own no-Latin-lookalike admission test.
- **DOC-7 — the degraded doctor stops hiding drift.** With `CLAUDE_PLUGIN_DATA` unset the
  version check said "ok" and hid a real 21-version sentinel drift for ~7 weeks. It now probes
  the documented plugins/data convention (every `<name>-*` sentinel dir a candidate, labeled
  INFERRED), surfaces any delta as a warn, and otherwise says plainly the check was SKIPPED —
  never "ok" for a check that did not run.
- **HYG-2 — a retired worktree is mechanically decidable.** A dead target under a
  `.claude/worktrees` parent that is mounted and readable while the worktree dir is gone is
  definitively retired, never "possibly an unmounted volume" — registry prune and the symlink
  farm batch it; every other dead root keeps the conservative per-item default.
- **RET-7 — the relevance-set loader tolerates the provenance header.** Recovered verbatim
  from the marketplace clone's uncommitted working tree (authored in an earlier session,
  never committed — one plugin update from being lost). A header-bearing relevance fixture
  silently loaded as `[]`, precision@k reporting n=0 against a valid fixture; it now rides
  `_load_fixture_docs` exactly like `load_hard_set`, both header forms pinned.

## v1.32.0 — 2026-08-27 — "The floor governs itself"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0 (verified at the
cut); corpus format still **5**, index schema still **7**, citation derivation still **4**.
Commissioned, like v1.30.0/v1.31.0 before it, from the em-growth-labs field corpus — this time
from the 2026-08-27 growing-pains audit, whose headline measurement was governance-shaped: the
always-loaded MEMORY.md floor sawtoothed over the harness's 17,500-byte warn line in **87% of
228 commits** and past the 25,000-byte read cap in **9** — silently truncating its own tail out
of every session's context — while the one lint that existed (a repo-side CI script) had
structurally never run. And this release train itself supplied the second finding: two releases
shipped with no tag and no CHANGELOG entry, because the only notes gate lived in the
tag-triggered workflow that the missing tag never fired.

- **FLR-1 — floor governance: the lint lives where the edits happen.** One measurement
  (`lint_floor.floor_governance`), one phrasing (`format_governance_summary`), three surfaces
  that can never disagree about the same bytes: the SessionStart `floor` producer (was:
  link-placement + link-rot only), a new doctor line (`floor_governance` — warn on a real
  signal only: the read-cap breach is active data loss and leads the message), and a
  once-per-session PostToolUse nag that fires at the actual editing moment when a mutating
  file tool leaves the corpus's own MEMORY.md over the line (rides `record_from_payload`'s ONE
  `hookSpecificOutput`, QUA-2; SEC-1 parity at fire time via the JIT lane's trust re-check;
  killed by `HIPPO_DISABLE_FLOOR_NAG`, documented in STABILITY.md per REL-4). The SIZE halves
  always run — the harness read window (25,000-byte cap, 17,500-byte advisory warn) is
  hard-coded harness-side and applies to every corpus using the native floor; the constants
  live in `provenance_format.HARNESS_FLOOR_*` with their field-verified provenance. The LINE
  halves are the corpus's own policy, opt-in by declaration: `.format` gains its second POLICY
  key after VOL-1's `volatile_paths` — `floor_lint` (`banned_re` for status-vocabulary rot,
  `max_line`, and downward-only `warn_bytes`/`cap_bytes` overrides; an uncompilable regex or
  garbled declaration degrades to not-declared, ED-4; deliberately NO writer — operator-
  committed policy only, `read_floor_lint`). The empty norm holds everywhere: a lean, clean
  floor renders nothing on any surface.
- **REL-5 — the CHANGELOG gate moves to PR time.** DOC-7 split the gates on the assumption
  every release gets a tag; the tag was the one unenforced step, so v1.30.0 and v1.31.0 merged
  version bumps with no notes and no tag ever fired the four-way check.
  `tests/test_version_sync.py` now asserts the newest CHANGELOG heading equals the manifest
  version at PR time (same regex as `release.yml`'s), making notes and version inseparable in
  the same change — tag or no tag. The tag-time four-way match stays as the outer gate.
- **Backfill** — v1.30.0 and v1.31.0 receive their CHANGELOG entries below, written 2026-08-27
  from their commit inventories and marked as backfilled. Those two versions remain untagged by
  owner decision (roll-forward): this release is the first tag after the gap, and
  reconstructing either older tree is `git checkout f37bd83` / `git checkout 73b7bea` — the
  SHAs their entries record.

## v1.31.0 — 2026-08-17 — "The queue meters truth, not velocity" *(entry backfilled 2026-08-27; shipped untagged as `73b7bea`)*

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **4**. Shipped the same day as
v1.30.0, from the same em-growth-labs memory×Linear audit; this entry was written at the
2026-08-27 backfill (REL-5 above is why it will not happen again).

- **TYPE-1 — type-aware staleness arming** (`staleness_policy`): `type: project` memories are
  exempt from the three ARMING surfaces (reconsolidation worklist, SessionStart staleness note,
  watermark flag) — the owner-picked option A of the audit's slate, on the measurement that
  70/79 worklist items were `type: project`, 83% of past reverify verdicts were "graduate", and
  60/66 graduated items re-armed: on a living repo the project-memory staleness queue meters
  repo VELOCITY, not truth-risk. Detection, `stale.json`, RET-5/RET-6, JIT, `--for-diff`,
  derivation, and the deep-judgment surfaces stay type-blind; suppression is counted on every
  surface it happens on (`DIAG_TYPE_KEY`, partition order VOL then TYPE so VOL-1's counts keep
  their meaning); a typeless memory ARMS (fail-open — only an explicit type exempts);
  `HIPPO_ARMING_EXEMPT_TYPES` (comma-list; empty arms everything) is the reversible override.
- **COR-21** — a code span is not a hidden-instruction channel (#105): threat-lint precision —
  backtick-fenced spans no longer trip the invisible-payload heuristics.
- **COR-22** — a math-notation prefix is not a homograph (#106): mixed-script confusable
  detection stops flagging legitimate mathematical notation.
- Committed-subset memory repairs (#103, #104): 19 pre-launch merge SHAs + reverify stamps
  corrected in `.claude/memory/` — corpus data, no plugin behavior change.

## v1.30.0 — 2026-08-17 — "Context budget" *(entry backfilled 2026-08-27; shipped untagged as `f37bd83`)*

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0; corpus format
still **5**, index schema still **7**, citation derivation still **4**. Commissioned from the
em-growth-labs memory×Linear context audit (13-agent workflow + census telemetry over 1,300+
SessionStart firings); this entry was written at the 2026-08-27 backfill.

- **Producer reorder** (`session_start.PRODUCERS`): positive signal blocks
  (`relevant_to_work`, `resume_card`, `portable_floor`) now ride AHEAD of the warning lists —
  the fixed order is also the truncation order, and the measured warnings-first ordering
  starved them structurally (portable_floor discarded in 100% of over-budget sessions,
  resume_card in 35%+, relevant_to_work rarely surviving to context).
- **Item caps 20→5** (`_MAX_WORKLIST_ITEMS` / `_MAX_ITEMS_PER_PRODUCER`): each list producer
  bounds itself before the shared budget cuts blindly.
- **Collapse-summary render**: over-cap lists collapse to a counted one-liner instead of a
  mid-item truncation (rules-plane exempt).
- **`HIPPO_COOLDOWN_TURNS`** (default 3): bounds the recall cooldown set's monotonic growth
  (measured 29 names at turn 0 → ~98 by turn 9 before the bound).
- Field note recorded at the backfill, from the same audit's follow-up measurement: the reorder
  and caps changed injection COMPOSITION, not volume — SessionStart still saturates its
  9,000-char bound in ~100% of firings on the commissioning corpus. The volume lever is a
  different, future change; this entry states the shipped scope honestly.

## v1.29.0 — 2026-07-20 — "No false greens"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.28.0 (verified at the
cut: zero commits touched it); corpus format still **5**, index schema still **7**, citation
derivation still **4**. Same-day successor to v1.28.0 and the same theme turned on the
instruments themselves: v1.28.0 made the engine report its own sensitivity, and this release
answers what that measurement then found. Every item below is a thing that was **green while
measuring nothing** — a check pointing at a capability that never existed, a remediation naming
a mechanism that cannot work, a gate calibrated on a corpus it no longer runs against, a sweep
promising zero leakage from a matrix it wasn't scoring, and a test suite quietly demoting its
own dense lane to BM25. No ranking behavior changes anywhere in this release.

### ABS — the abstention instruments tell the truth (ABS-1..6, PRs #93, #98)

The organizing measurement: hippo's own 66-memory corpus abstained on **nothing** — 0 of 11
off-topic probes — and three independent instruments agree the two classes are not separable
here. Per-row cosine (off-topic 0.531–0.599 vs on-topic 0.585–0.600) fully overlaps; the
per-query margin z-score has off-topic **straddling** on-topic; `--floor-sweep` reports
`OVERLAPPING` outright. The worst leak — *"how do I tune nginx reverse proxy timeouts"* —
scores **more confidently than any real query in the hard set**, which is the embedding
behaving correctly: retrieval scores measure semantic distance, and "off-topic" is a judgment
about *answerability*. Different quantity. So the fix is scoping the instrument, not moving a
threshold.

- **ABS-1** — doctor claimed `recall_abstention_set.yaml` is "written by `/hippo:audit`". **No
  writer has ever existed.** Root cause is a name collision worth pinning: SIG-6's
  `draft_abstention_fixtures` drafts the abstention *backlog* — queries that DID abstain — into
  `recall_hard_set.yaml`, the opposite polarity. The check sat inert behind an unfollowable
  remediation for its whole life. Fixed in all four places the claim appears, plus a repo-wide
  lint verified against the reintroduced original line.
- **ABS-2** — both remediations named mechanisms that cannot work. `HIPPO_DENSE_FLOOR=0.95`
  leaves the rate at 0/11 (BM25 admits independently, with no score floor of any kind), and
  "warm the dense model and enable the abstention floor" is **inverted** — warming adds two
  candidate lanes, so it can only make abstention *rarer*. Demonstrated hermetically: dense OFF
  `1.0`, dense ON `0.0`.
- **ABS-3** — `GATE_PRECISION_AT_K` and `GATE_ABSTENTION` now bind only on the pack-corpus
  pairing they were calibrated against. A project-local fixture reports (`pass: None` +
  `reported_only`) with its real value still printed; an explicitly supplied `--relevance-set`
  or `--abstention-set` still gates. CI's pack-seeded lane still binds and passes at the
  documented values (`precision@10 = 0.15`, `abstention_rate = 0.3333`).
- **ABS-4** — `_raw_max_cosines` scored description rows only while its docstring called that
  "the exact quantity the dense floor gates" — true when GRF-3 wrote it, false since RET-2
  widened the matrix. It promised *"at 0.663, 0 probes would leak"* where **2 of 11 actually
  admit**. Now scores the whole gated matrix (the matmul already covered every row), and the
  two consumers that were overstating those numbers move with it.
- **ABS-5** — a corpus-local relevance set (12 rows / 34 stems, all verified present). The
  shipped set has **12 of its 13 stems absent here**, so `precision@10` could structurally never
  exceed ~0.01. Now 0.2083, reported.
- **ABS-6** — the suite's own false green. `test_concurrency` set `HIPPO_DISABLE_DENSE=1`
  directly in `os.environ` from a worker thread, silently demoting **every dense-path test that
  ran after it** to BM25-only — green alone, green in-suite, proving nothing in either case.
  Fixed at the source and held by a `conftest.py` guard that names the leaking test, repairs the
  variable before reporting so one leak cannot cascade, and does not flag well-behaved
  `monkeypatch.setenv` use.

### ED5R-3 — ratchet relief (PRs #94, #95, #97, #99, #100)

Pure code motion; **zero behavior change, zero surface change** — nothing under
`plugin/.claude-plugin/`, `plugin/skills/`, `plugin/hooks/`, or `plugin/commands/` is touched.
ABS left `eval_recall.py` with **0** lines of ratchet headroom and `doctor_checks_recall.py`
with **1**, having paid for every added line by compressing explanatory comments — the ratchet
working as designed and the documented style losing. EKPI5R-4 says no integration file enters a
feature tier at its cap, so each was relieved as its own reviewed PR.

- `eval_recall.py` 1863 → **1644** — the GRF-3 dense-floor sweep becomes `eval_floor.py`; the
  default-fixture resolvers move to `eval_fixtures.py` (a sibling cannot import its façade).
- `doctor_checks_recall.py` 900 → **692** — the floor-calibration and two abstention checks
  become `doctor_checks_abstention.py`. Registry order and check IDs unchanged, so doctor's
  rendered output is byte-identical.
- `telemetry.py` 1034 → **761** — the LIF-4/TEA-5 usage aggregates become `telemetry_usage.py`.
  **Leaves the grandfather ledger entirely**; the general cap governs it now.
- `provenance.py` 2047 → **1650** — the git/corpus-location/tier layer becomes
  `provenance_env.py`. Seam chosen by measurement: an AST pass found it the one block with
  **zero outbound dependencies**, because nothing in it reads, parses, or writes a memory file.
- `mcp_schemas.py` — re-pin 914 → 946, no source change, and the ledger comment corrected. It
  claimed the file "grows only with new tools"; measured against the pin commit it is **28 tools
  then, 28 now**, with all +32 lines being edited `description` prose. It grows from
  truth-maintenance, not new tools.

Every split verified structurally rather than by eye: each module-level definition AST-compared
against its pre-split original, asserting none lost, none duplicated, none changed. The ratchet
ledger shrinks from **10 entries to 9**, and no module is now within 48 lines of its budget
(four were within 28 at the start of the day).

## v1.28.0 — 2026-07-20 — "The engine tells the truth"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical since v1.27.0 (verified at the
cut: zero commits touched it this round); corpus format still **5**, index schema still **7**,
citation derivation still **4**. This is the WHOLE round-5 train in one release — five tiers,
18 items, `ROADMAP.enhancements5.yaml` T22–T26, all ratified 2026-07-19 and built across five
sessions (PRs #87, #88, #89, #90, #91). The organizing finding: hippo's flagship measurement
was near-null and rendered as normal — the recorded salience A/B evidence was measured through
a hard set with **1 of 32 rows resolvable** against the lived-in corpus (~3% sensitivity) and
neither the report, the stamp, nor doctor said so. Round 5 makes the engine state what is
actually true: every instrument reports its own sensitivity (**ED5R-2**), every write path
states its real outcome, every skew and dying schedule has a name, and both sides of the
publish ledger carry a number. Detection-first throughout (ED-1) — no autonomy was added, no
default ranking moved (ED-2), and every at-cap module was split as its own reviewed commit
before a feature needed its lines (**ED5R-3**).

### T22 — REL: the runway & the ship gate (REL-1..4)
- **REL-1** — the two AT-cap integration files split on the PR #72 facade pattern, pre-emptively:
  `session_start.py` 1705 → 539 (dispatcher) + `session_start_health.py` 469 +
  `session_start_signals.py` 805; `doctor_checks_corpus.py` 899 → 663 +
  `doctor_checks_lifecycle.py` 293. VOL-1's `check_volatile_paths` — which had landed in the
  `doctor.py` FACADE only because its proper sibling was full — is **repatriated** to the checks
  home (inv5). The `session_start` grandfather-ledger entry is DELETED; the ratchet ledger
  shrinks honestly. Pure code motion, byte-identical behavior.
- **REL-2** — the red-board merge lesson becomes protocol: `RELEASING.md` gains an explicit
  merge gate (run `gh pr checks <pr> --watch --fail-fast` as its **own command**, let its exit
  status gate `gh pr merge`, never chain a merge after a *display* command) and the
  tag-after-green-main-run discipline. Owner decision **Q2 (r5) = YES**: the QUA-12
  branch-protection ruleset codified in `ci.yml` since round 1 was **applied to `main`** — seven
  required checks by full name, strict up-to-date, PR-before-merge, linear history, no
  force-push or deletion. One disclosed solo-compatibility deviation: code-owner review off /
  0 approvals, because `CODEOWNERS = '* @youknowfred'` plus GitHub's no-self-approval rule would
  have forced `--admin` (which bypasses the checks) on every solo PR. Plain `gh pr merge` now
  mechanically refuses on red. Explicitly NOT built: auto-merge of any kind.
- **REL-3** — `tests/test_releasing_doc.py` on the DOC-16 facts-lint pattern: the required check
  count and names are **parsed from `ci.yml`** (never a second hardcoded copy), backticked paths
  are pinned to existence. `RELEASING.md` had already rotted — "All six CI checks" when the
  required set has been seven since SEC-8 — and is trued in the same PR.
- **REL-4** — kill-switch reverse lint: every `HIPPO_DISABLE_*` name read by shipped source must
  appear in STABILITY.md's documented list (green at birth, 3/3, with a synthetic trip-wire
  fixture). An undocumented kill switch is illegible degradation (inv3); the deliberate
  undocumented-knobs posture for the ~60 other `HIPPO_*` names is preserved.

### T23 — MEA: honest instruments (MEA-1..6)
- **MEA-1 — the headline, and ED5R-2's reference implementation.** `evaluate()` now reports
  per-category `resolvable_n` alongside `n` whenever a fixture row's expected stems do not exist
  in the measured corpus; `salience_eval.run_ab`'s condition stamp records
  `resolvable_by_category` on new evidence; doctor's salience-evidence line **qualifies** a
  low-sensitivity recorded A/B ("evidence recorded against an N%-resolvable fixture"). The
  resolvability predicate is ONE shared helper (`floor_sweep`'s existing filter, lifted — never
  re-implemented). Report-only: no row is skipped, no gate constant moves, and a fully-resolvable
  report is byte-identical (pinned). Doctor **qualifies evidence, never recommends a flip**
  (ED-2 unchanged); the recorded 2026-07-17 evidence file is not rewritten — the qualification
  is derived from current fixture-vs-corpus state.
- **MEA-2** — the missing fourth fixture lane: `draft_livedin_fixtures` derives candidate hard-set
  rows from the engine's own recorded evidence (episode `query_previews` × session-grain
  `_injection_join` hits), queries **verbatim only** — zero LLM, zero rewording, zero templating —
  with deterministic noise gates, a 25/run cap, and dedup against tracked *and* queued rows.
  Wired to `--draft-livedin`, the `abstention_fixtures` MCP draft action, and audit. Admission
  stays **per-item human** (`confirm_hard_set_row`); an AST pin proves no bulk-admit path exists.
- **MEA-3** — co-recall proposals get a null model: `observed_sessions`,
  `expected_under_independence`, and **lift** ride each pair, and sub-floor pairs collapse into
  one countable suppressed line instead of burning the reviewer. Live at build: **20 of 20 pairs
  were chance-level** (lift 1.02–1.21, median 1.07) — the surface now proposes nothing rather
  than manufacturing 17 confounded proposals.
- **MEA-4** — evidence rows carry their producer: additive `v` (from a per-process cached
  `_producer_version`) on new outcome / recall-event / reconsolidation rows, a rows-by-version
  lane-health line, and a doctor check. Two hand-forensics incidents in one week is the signal;
  the next "which plugin version wrote this?" is one command.
- **MEA-6 — behavior delta.** Worktree touch paths normalize at record time (raw `path` preserved,
  additive `tree_path`), so **JIT-1 reminders and JIT-2 touch provenance now fire in worktree
  sessions** — previously ~50% of post-07-16 touch rows were silently starved. Bounded by the
  existing per-session line cap and killed wholesale by `HIPPO_DISABLE_JIT`. `_injection_join`
  prefers `tree_path`; FLT-3's shared-tree exemption stays raw-keyed by design.
- **MEA-5** — owner decision **Q1 (r5) = YES**: the severed EVD-4 Arm B harness is un-severed as
  exactly its own named minimal delta — `--ab HIPPO_OUTCOME_PRIOR`, a generalized flag-arm runner
  (salience A/B refactored through it, byte-compatible), and `outcome_prior_eval.py`. The harness
  stages its cache in-process and restores prior state, so a flag-OFF machine keeps no cache it
  did not write. The commissioned RUN is deliberately **held** until MEA-2's first drain makes the
  hard set non-trivial — running it through a 1/32-resolvable instrument would be the exact
  evidence theater this round exists to end.

### T24 — WRT: the write side tells the truth (WRT-1..3)
- **WRT-3 — reply delta.** The MCP `add_decision` reply promised "it will ride this session's
  capture seed as its durable WHY" — structurally impossible on that surface, which receives no
  harness session id. It now states the truth: the row is recorded unattributed and will surface
  **labeled** as a window-matched decision. New additive `window_decisions` lane (episode span
  ± a 900s module constant) renders "WINDOW-MATCHED, not session-proven" on its own line at the
  drain; the strict session-proven lane stays byte-identical, and the CLI still promises
  seed-riding only with `--session-id`.
- **WRT-1** — the triage prompt ordered a fabrication ("never say you don't know"). Replaced with
  an **abstention right**: `{"abstain": true}` becomes an honest `{"abstained": true}` result that
  carries across repeat stops so an honest no is never re-billed. Alongside it, a **zero-LLM**
  groundedness flag (`ungrounded_tokens`): PR/issue refs, letter-bearing sha-likes, URLs, and
  versions that appear in the draft but not in the evidence text are flagged for the drain
  reviewer. Additive, absent when clean; the judged-lanes kill stays honored.
- **WRT-2** — `capture --from-hook` had three indistinguishable silent outcomes. It now prints
  exactly ONE stderr line: `captured -> <path>` / `no episodes in buffer for session_id=<X>
  (<N> sessions known); nearest: …` (close-matches, the paste-typo aid) / `capture failed:
  <class>`. Hook pipelines are byte-identical (both wired lines already end `2>/dev/null || true`);
  stdout untouched; exit 0 in all cases (inv2).

### T25 — OPS: running-state legibility (OPS-1, OPS-2)
- **OPS-1 — new doctor surface.** Hooks run the plugin pinned at session launch, which was N
  releases behind the tree twice in one week with only hand forensics to show it. Doctor now
  names it: *"running-vs-source skew: live hooks run vX (pinned at session launch); this tree
  ships vY — hook-lane behavior follows vX until `claude plugin update` + restart."* Fires only on
  the this-repo-is-the-source shape; every other shape emits nothing. **Note: this release arms
  that line on dogfooding machines** until the installed plugin is updated — that is the check
  working, not a bug.
- **OPS-1 (fleet half)** — presence docs carry an additive `plugin_version` stamp, and the fleet
  line appends "vX hooks" **only when fresh docs disagree** — a launch-pinned laggard becomes
  visible from every other session in the tree, and a uniform fleet renders exactly as before
  (byte-identity pinned). Rides `HIPPO_DISABLE_PRESENCE` wholesale.
- **OPS-2** — the scheduler dead-man: the census and doctor gain a **"quiet"** status for an
  artifact that parses fine and whose paths all exist, but whose `sleep-state.json` `last_run_at`
  is absent or older than a 3-day window — the loaded-but-dying schedule the stale-path class
  cannot see. Names the age, the stamp, and the log path; prescribes nothing (remediation stays
  human). File oracles only — no `launchctl` probing (ED-3), AST-pinned.

### T26 — BND: the boundary & consent edge (BND-1..3)
- **BND-2** — cross-project trust drift joins the machine census. A sibling corpus silently
  withholding recall content appeared on no surface reachable from where the owner works: three
  hippo-authored memories sat quarantined in a sibling project for 4–5 days while its census row
  said only "live, fingerprinted". Live fingerprinted rows now carry
  `WITHHOLDING n changed / m added — re-consent in that project (trust_corpus / doctor)`, and
  doctor's machine-state line gains the withholding count. Computed via the ONE shipped detector
  (`trust.untrusted_changes` — a second differ would be a defect, token-pinned), cold path only,
  zero-drift fleets byte-identical. Report-only: no re-consent, no `untrust`, no write of any kind
  from the census path.
- **BND-3** — authorship-is-consent stops failing silently. `record_authored_write` returned False
  "with nothing to say" and every call site discarded the bool, so the one moment a human was
  present to act said nothing while the just-written memory headed for quarantine. Write verbs now
  disambiguate the overloaded False — **only** a trusted-with-fingerprint corpus whose fold
  genuinely failed — and append one line: *"this write did not join the consent baseline — it will
  be withheld from recall until re-consent (`trust_corpus`)"*. Legacy fingerprint-less corpora stay
  silent BY DESIGN. Two false promises fixed in passing: the pack install/update replies claimed
  "the consent baseline absorbed the bytes" and the rederive reply claimed the bytes "were folded"
  unconditionally — both are now conditional. The fold itself is untouched; nothing retries,
  re-consents, or marks trust (an unattended re-baseline is the gate consenting to itself), and
  hooks and index builds remain never-consent paths.
- **BND-1** — the publish ledger shows both sides. `heals_by` only ever showed the healing half;
  a candidate's own outbound links to still-local-only memories — each a NEW boundary dangling the
  moment it lands — were invisible, which is why a measured two-publish treadmill moved the
  boundary only 20 → 19 and no shipped view could have predicted it. `boundary_lint` now computes
  `introduces_by` in the same walk (plain + typed edges), and the `--boundary` block, the publish
  preflight receipt, and the candidates rows render **"heals N / introduces M (net ±K)"**.
  Display-only forever: the publish-hard-gate kill is re-affirmed in-item with a functional pin —
  a candidate that heals 0 and introduces 9 is still ready, with its command printed.

### Engine notes
- Suite **2,885 → 3,014** hermetic tests across the round. No schema motion of any kind: every
  round-5 artifact is a report field, an additive gitignored-ledger field read via `.get()`, an
  output line, a census status word, a doc edit, or a test.
- Four owner decisions were resolved by dated in-session entries: Q1 (r5) commission Arm B — YES,
  sequenced after MEA-1/MEA-2; Q2 (r5) apply the branch-protection ruleset — YES, applied;
  carried Q2 (r4) trust-registry remediation — RATIFIED per-item and dead-rows-only, build
  unscheduled behind an owner trigger; carried Q3 (r4) publish `--stage` — print-only RATIFIED as
  the standing posture.

## v1.27.0 — 2026-07-18 — "The fleet sees itself"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**, index
schema still **7**, citation derivation still **4**. One tier: T18 "The fleet lane"
(`ROADMAP.enhancements4.yaml` — the round-4 closer), wholly gated on owner decision Q1 and
answered **YES** 2026-07-18 in-session (artifact-class parity with the episode buffer + jit
state: gitignored, bounded, self-aging, absence-emits-nothing). Detection and one bounded line
each — no lock, no daemon, no coordination protocol (ED4R-3).

### FLT-1 — session presence: the per-session doc (the fleet keystone)
- Concurrent same-clone sessions — four documented collisions on 2026-07-16 alone — become
  visible to each other. Each session writes
  `<telemetry_dir>/presence/<safe(session_id)>.json` = `{session_id, branch, head, ts}` at
  SessionStart (atomic, under a self-ignoring dir), in a NEW sibling `presence.py`.
- The `jit.py` per-session state pattern plus the TTL half its count-only prune lacks: an
  mtime-TTL sweep (6h) deletes ANY session's expired doc — the crash-aging path — before the
  count cap (32, oldest first). A graceful SessionEnd clears the session's own doc (wired in
  `capture --from-hook`, with SubagentStop explicitly excluded: a subagent ending must not
  clear its still-live parent's doc).
- New SessionStart producer `presence` (after `trust_drift`): EMPTY-NORM — with no other fresh
  doc it emits nothing, ever; otherwise ONE bounded line naming the other sessions' branches
  and ages, newest first.
- Scope stated where it matters: presence is per-WORKING-TREE (a worktree-opened-as-project
  session resolves its own telemetry dir); git-common-dir spanning is out of scope v1.
  `session_start.py` took exactly 3 wiring lines (it now sits AT its grandfathered size cap);
  `telemetry.py` took zero. The doc's writer is registered `intact` in the crash contract.

### FLT-2 — moved-under-me tripwire: one neutral line per move
- The existing PostToolUse spawn compares live `git symbolic-ref --short HEAD` +
  `git rev-parse HEAD` against the session's OWN presence doc, debounced through the doc's
  `checked_ts` (each hook spawn is a fresh process, so the doc is the cross-spawn state): the
  common path is one small JSON read with ZERO subprocesses — budget-pinned in the nightly
  scale lane alongside JIT-1's 50ms envelope.
- Fires on the two documented collision signatures only: a branch switch (the t8 14:21
  checkout under a live session) and a non-fast-forward reposition (the t16 branch pointer
  repositioned by a concurrent release). A linear fast-forward advance — the shape of the
  session's own commits landing — re-baselines silently, keeping the line rare enough to mean
  something. ONE neutral line per move (`was X@sha, now Y@sha`, quoting the reflog checkout
  entry when it matches the live branch), then the doc updates and the wire is silent until
  the next move. Detection, not accusation: hooks cannot see Bash-mediated git, so the
  session's own moves and a concurrent session's look identical — the line states facts and
  prescribes nothing; recovery stays human.
- Touchless sessions get the same compare at their next SessionStart: `write_presence` stashes
  the line as `moved_note`; the producer emits it exactly once and clears it.

### FLT-3 — worktree-first nudge at the first shared-tree mutating act
- `MUTATING_FILE_TOOLS` (`{Edit, Write, MultiEdit, NotebookEdit}` — Read excluded) lands in
  `outcome.py` as the ONE canonical mutating-tool subset, pinned to `_FILE_TOOLS - {Read}` so
  a future matcher tool forces a conscious classification. The first mutating touch of the
  shared tree (worktree-prefixed paths self-exempt — the same `_WORKTREE_PREFIX` constant
  EVD-2's lane-health diagnosis names) while ≥1 OTHER fresh presence doc exists earns ONE
  nudge per session naming the proven recipe verbatim:
  `git worktree add .claude/worktrees/<branch>`.
- The joint PostToolUse line budget is explicitly re-bounded and stated: JIT-1 keeps its 3
  reminder lines per session; the fleet lane adds at most 2 per spawn (one tripwire line per
  move + one nudge per session) — all on the same `context_out`, so the hook still prints
  exactly ONE `hookSpecificOutput` (QUA-2).
- Kill switch: `HIPPO_DISABLE_PRESENCE` (STABILITY.md, beside `HIPPO_DISABLE_JIT`) silences
  the whole lane. The HONEST COVERAGE BOUNDARY is documented in STABILITY.md, the hook script,
  and the module: PostToolUse sees FILE-TOOL acts only — Bash-mediated mutations (git, pytest,
  scripts) are invisible to it, so the shared-tree cwd-trap class is covered only for
  file-tool mutations.

T18 closes round 4: all four tiers (T21, T19, T20, T18) are shipped and released. Q2 (trust
remediation) and Q3 (publish `--stage`) remain the round's open owner decisions — the
report-only / print-only postures hold until dated verdicts land.

## v1.26.0 — 2026-07-18 — "The roadmap is allowed to move"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**, index
schema still **7**, citation derivation still **4** (derivation is untouched by design — a pinned
test holds rederive output byte-identical with and without the new registry). One feature,
commissioned from an em-growth-labs corpus-agent field report and shipped as PR #82.

### VOL-1 — per-path staleness policy: volatile paths derive and recall, but never arm alone
- The observed treadmill: a fully-worked 56-item reconsolidation worklist re-flagged 23 memories
  within the hour, every one triggered by the repo's living roadmap — a file edited by nearly
  every session *by design*. Those memories cite it because their bodies delegate to it, so the
  citation is right for recall and wrong as a staleness-arming trigger; de-citing would break
  recall AND be undone by the next rederive. The defect was architectural: whole-file drift as
  the arming trigger conflates "mentions" with "depends on".
- The corpus now declares its churn-by-design files ONCE, in the committed marker:
  `.claude/memory/.format` gains an optional `volatile_paths` list (exact-match,
  toplevel-relative; read by `provenance.read_volatile_paths`; preserved by the version-stamp
  writers; deliberately no writer — it is operator-committed corpus policy). NOT a
  `corpus_format` bump: no memory-file shape changed — the DRV-2 additive-marker-key precedent.
- The split (`staleness_policy.py`, one policy point): **derivation unchanged** (the extractor
  still cites volatile paths; rederive is a no-op difference), **recall unchanged** (JIT
  touch map, `recall --for-diff`, the RET-6 verify-at-use banner, RET-5's penalty, and
  `find_stale`/`stale.json` detection all stay registry-blind), **arming changed** — a memory
  whose ONLY drifted cited paths are volatile never enters the reconsolidation worklist and
  never gets a `[since-watermark]` flag; one non-volatile drifted path arms it exactly as
  before, full path listing kept. CLB-3 quoted-evidence drift arms regardless — a memory's own
  quoted span changing is span-level truth even inside a volatile file.
- Suppression is never silent: the SessionStart staleness note, the `reconsolidate` CLI
  listing, and the consolidate MCP worklist each print what policy suppressed (one calm ℹ line
  when *everything* stale is policy-suppressed), and doctor gains one always-`ok`
  `volatile_paths` line. Deep-judgment surfaces (audit's stale section, archive's admission
  leg, publish preflight) stay deliberately registry-blind. Absent/empty key ⇒ byte-identical
  behavior; every verdict remains human, per-item. Tier-2 co-drift arming is a deliberate
  non-feature for now.
- Module-size ratchet fallout (mechanical): the GRW-5 watermark lane moved to a new
  `reconsolidate_watermark.py` sibling (`reconsolidate.py` sat exactly at the 900-line cap);
  every dotted path keeps resolving via the façade re-export. No new write paths — the crash
  contract and write-open allowlist are untouched. 25 new tests map 1:1 to the field report's
  six acceptance criteria.

## v1.25.0 — 2026-07-18 — "A citation outlives its prose"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **4** (extraction is unchanged — only the
refresh MERGE policy moved, so no corpus re-derivation is required by this release). Two
citation-engine defects found in the wild by a second-corpus agent, both reproduced before
fixing, shipped together as PR #80.

### CUR-1 — a citation dies only with its file
- Every re-derivation surface (backfill `--refresh`/`--refresh-one`, reverify, MIG-1
  `rederive` preview+apply) treated `cited_paths` as wholly machine-derived and silently
  dropped hand-curated entries the extractor cannot parse from prose — a bare/bold
  `Dockerfile`, a `.dockerignore` never mentioned in the body. Those were the exact paths a
  human had just restored. Now a stored citation whose file still EXISTS is preserved; only a
  genuinely gone (renamed/deleted) file drops. This deliberately reverses LIF-4's
  drop-and-report pin.
- New `preserved_not_derived` result key on every producer (and through reconsolidate's
  verdict passthrough); the shared renderer emits an informational `ℹ kept` line — never a ⚠,
  nothing was lost — and the rederive worklist attributes the kept set per memory (`= keeps`),
  so a curated corpus can now EARN its derivation stamp instead of being clobbered into one.
- The flip side is deliberate and visible, not hidden: legacy junk citations (an old
  resolver's inflated/fabricated entries) are now sticky until pruned by a deliberate hand
  edit of the frontmatter — the keep-line names them every time.

### COR-20 — the legacy split-empty `cited_paths` form round-trips
- `strip_frontmatter_keys` and `dream_generate._set_cited_paths` each consumed only `- item`
  continuation lines, so the split-empty form an OLDER hippo itself emitted (`cited_paths:`
  with `[]` on its own indented line) left the `[]` orphaned under the preceding key — YAML
  folds it into that scalar (`type: feedback` → `type: feedback []`) or refuses the document.
  The COR-9 guard correctly refused the write (no corruption ever reached disk) but thereby
  permanently blocked rederive/reverify on every memory carrying the shape.
- Both walks now share one `provenance._value_run_end` rule: block items at the key's indent
  or deeper, plus any non-blank deeper-indented line, are the value; a sibling key, a dedent,
  or a blank line ends the run. The writer round-trips its own past output again.

### Code layout
- The growth tripped the module-size ratchet: the COR-7/DRV-2 format-marker family moved to
  `plugin/memory/provenance_format.py` (pure code motion behind façade re-exports; the
  crash-contract registry re-keyed to the writer's new file), and the new tests live in
  `tests/test_provenance_curation.py`.

## v1.24.1 — 2026-07-18 — "Quiet on the second surface"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **4**. A Claude Desktop UX fix, no
behavior change to recall or the engines. On Desktop every `/hippo:*` verb routes to its
MCP-tool equivalent, but each skill's preflight *led* with a bash guard whose failure message
explained *why* Bash can't run there — so the agent narrated that env-var plumbing aloud
("I'll use the MCP tool since Bash won't inherit plugin-scoped env vars…") before every tool
call, on every invocation. This makes the Desktop path a first-class, silent branch instead
of a detour the agent talks its way into.

### Desktop-first, silent surface routing
- Every routed skill — the 8 tool-routed (`doctor`, `bootstrap`, `init`, `new`, `recall`,
  `resolve`, `why`, `dream`) and the 3 skill-driven (`audit`, `consolidate`, `pack`) — now
  opens with a `## Surface routing — decide first, then act silently` section that names the
  MCP-tool route (and, where the skill drives several tools, the 1:1 step→tool mapping) up
  front, and instructs the agent to call it with no preamble about typed commands, the Bash
  tool, or plugin env vars.
- Each preflight guard's `echo` is slimmed to a terse back-reference — the parroted
  "Bash never inherits plugin-scoped env vars" essay is gone; the genuine "Claude Code too
  old" terminal branch stays. The ONB-7 `CLAUDE_PLUGIN_DATA` guard token itself is unchanged.
- The SessionStart Desktop surface note gains a one-line "route silently" directive.
- consolidate/pack's pre-existing INT-13/INT-16 `Desktop / MCP surface` blockquotes are
  collapsed to a pointer to the new header plus their unique operational caveats (no more two
  Desktop mappings to keep in sync).
- The 7 terminal-only skills are untouched — they have no tool route. The verb-surface
  registry parity lint (INV-1) and the skills-contract guard test still hold the structure.

## v1.24.0 — 2026-07-17 — "A clean machine, and a front door"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **4**. Round 4's second built train:
**T19 "Machine-state lifecycle"** (the RCH-11 class, machine-wide) and **T20 "The publish
lane"** (per-item entry INTO the committed subset), built sequentially on one branch —
their doctor lines share an insertion point. Both tiers ratified per LAW ZERO by a dated
owner scheduling entry; **Q2 and Q3 stay PENDING**, so the trust half ships REPORT-ONLY and
the publish act ships PRINT-ONLY, exactly as the vetting recommended.

### T19 — Machine-state lifecycle

- **HYG-1 — the machine census** (`memory/machine_census.py`, new sibling) — one read-only,
  deterministic report over the four machine-state classes hippo itself creates: projects
  rows (DELEGATED to `registry.registry_census` — a test pins that no second census path
  exists), the `~/.claude/projects/<encoded>/memory` symlink farm (classified
  ok / dangling / dangling-temp-rooted, with the pytest-minted share labeled), trust rows
  (consent-ledger legibility — live/dead/temp-rooted, origin, fingerprint presence;
  REPORT-ONLY pending Q2, with `untrust` named-never-prescribed because it also deletes the
  SEC-6 re-consent baseline), and installed scheduler artifacts (FILE ORACLES only:
  LaunchAgents glob + `crontab -l` + plistlib parse of the embedded repo/venv paths — no
  launchctl runtime probing, per ED-3). Output mirrors `registry.main`: report default,
  `--json`, empty-norm one-liner. Zero writes, zero LLM, zero network. First real report:
  25 symlinks — 6 ok, **19 dangling, all temp-rooted** (16 pytest-leaked + 3 newproj-class).
- **HYG-2 — the dangling-symlink remover + the test-isolation leak fix** — the tier's one
  genuinely-new write, landed as **`--prune-dangling`** on the census CLI. The batch is
  confined to the mechanically-safe class (islink AND target gone AND target under a system
  temp root — `registry.prune_dead`'s honesty grain, each removal printed; a dangling
  target anywhere else could be an unmounted volume and is kept, named, per-item). It never
  touches non-symlink shapes and only ever removes the `memory` symlink hippo itself
  creates. The FAUCET fix ships with the drain: **`HIPPO_CLAUDE_PROJECTS_DIR`** (documented
  in STABILITY.md) is resolved by `machine_census.claude_projects_root()`, honored at
  init's single symlink-write seam, and set autouse in conftest — no test can mint a real
  `~/.claude/projects` symlink again. First live drain: **20 removed / 0 kept / 0 failed**;
  the follow-up suite run was the first ever to leak zero farm entries. Stale scheduler
  artifacts get a printed `launchctl unload … && rm …` recipe only (SLP-2's print-only
  posture — hippo never uninstalls system state).
- **HYG-3 — one warn-on-DEAD-only doctor line** (`machine_state`) — dead trust rows,
  dangling memory symlinks, gone-path scheduler artifacts; temp-rooted-LIVE rows never warn
  (the volatile split belongs to the census's own report), so the line can't become
  wallpaper. Names the census command; appended immediately before the pinned-last check
  (the count/last pins absorb it); sleep inherits it free through its doctor section
  (SLP-1's reuse rule — zero `sleep.py` changes); deliberately NO SessionStart producer.

### T20 — The publish lane

- **PUB-3 — subset-boundary link honesty** (`lint_links.boundary_lint`) — a VIEW, never a
  gate: the existing link machinery (`lint()` refactored to share `_graph_report`; no new
  parser, no new lint classes) evaluated over the COMMITTED-membership view — what a
  stranger's fresh checkout sees. Membership is single-homed on the imported
  `provenance.build_repo_file_index` (the SHP-1 precedent; a source pin holds the whole pub
  lane to zero fresh `ls-files`). Surfaced twice: **`--boundary`** on the lint CLI
  (findings never fail the run) and ONE doctor line (`subset_boundary`,
  warn-with-context — "expected-not-error" per PR #67; empty-norm twice over). `heals_by`
  counts per local-only memory how many boundary danglings its publication would repair —
  at release the boundary stands at **20 dangling / 9 of 15 committed files / 0 typed**,
  with `hippo-v1-roadmap-proposal` healing 7.
- **PUB-2 — the publishable-candidates report** (**`--candidates`** on the recall_diff
  CLI) — the encode-side twin of EXT-1's PR comment: partition the FULL-corpus rows for a
  git range by committed membership; the local-only rows ARE the candidates, each with
  display-only readiness composed from shipped readers (PUB-3's heals-N, soak strength,
  `verified_by`, the row's staleness flag — no new math). Report-only + empty-norm;
  git-range-only (no gh, no network); NOT a SessionStart producer; the MSR-6 aggregation
  pin is untouched. On the historical range `81b95ea..81177ba`: 19 rows / 8 committed /
  **11 candidates** (the vetting's 10 reproduce name-for-name, plus the T21 capstone
  written after it).
- **PUB-1 — the per-item publish verb** (`memory/publish.py`, new sibling + the **18th
  skill `/hippo:publish`**, terminal-only) — the PR #67 hand ritual as one preflight.
  Refusals are MECHANICAL only: docs (`provenance._is_memory_filename`) and
  already-tracked files (an UPDATE rides plain git). `invalid_after`-expired and
  unresolved-`contradicts` render as ADVISORY receipt warnings, never refusals (the vetted
  verdict — the committed subset IS dev history). The gate REUSES `review.lint_touched` on
  the in-memory text; **`entropy=ON` is the only delta** (a new kwarg defaulting False, so
  the CLB-1 CI packet is byte-identical — one run, a strict superset, pinned by test). The
  act is **PRINT-ONLY pending Q3**: the exact `git add -f` + suggested commit line print
  and the verb stops — tests pin that `publish.py` never invokes git add/commit, never
  transforms content (byte-identical in place), and offers no 'all' affordance. The receipt
  cross-references PUB-3/PUB-2 display-only and discloses the citation-derivation state
  (v3 corpus vs v4 plugin — disclosed, never blocking). The skill's docs draw the
  promote / pack / publish naming triangle and distinguish init's whole-dir nudge.

Drift corrected in-file along the way (the premise-correction law): `_under_volatile_root`
was already imported cross-module (`init_project.py` — the shipped precedent followed); the
symlink baseline re-censused 18/24 → 19/25 at build; the skills contract carries an exact
NAME list (not a count pin); PUB-2's live partition recorded as 19/8/11.

## v1.23.0 — 2026-07-17 — "Verdicts with receipts"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **4**. Round 4's FIRST BUILT tier:
**T21 "Evidence consumers"** — the write-only ledgers get their readers (ED4R-2), with no
autonomy change, no ranking flip, and every verdict still human. Ratified per LAW ZERO by a
dated owner scheduling entry; Q4 resolved in-session (dated on the item); Q1–Q3 stay PENDING.

### T21 — Evidence consumers

- **EVD-1 — the reverify brief** (`memory/reconsolidate_brief.py`, new cold-path sibling) —
  the round's named highest-value item. Per reconsolidation-worklist entry: diffstat +
  bounded hunk headers/function context git-mined from the entry's OWN `source_commit`
  baseline to HEAD (an unresolvable baseline — SHP-3's squash/shallow class — degrades to an
  honest note), composed with what already rides the entry (changed paths, drift recency,
  linked neighbors, CLB-3 evidence-drift fence counts, `invalid_after`). Raw hunk bodies
  render ONLY under the capture lane's secret discipline (the `hunks_secret_flagged` scan
  pair + the `_MAX_PROMPT_HUNK_CHARS` cap); otherwise stat/header-only. Surfaces: the
  reconsolidate MCP tool's new **`action='brief'`** (its description's hand-diff instruction
  is retired — EKPI4R-4), the module's own CLI (`python -m memory.reconsolidate_brief
  <name>`), and /hippo:consolidate Step 2. Cold-path AND read-only are both AST/source-pinned
  (the `resolve_evidence` precedent); the verdict vocabulary is untouched — evidence renders
  for all four human paths (LIF-1); zero persisted state; `reconsolidate.py` (900/900) and
  `provenance.py` (2072/2072) took **zero lines** (pinned by test).
- **EVD-2 — touch-grain lane health/diagnosis** — the ED-3 live recording probe ran FIRST
  and is recorded dated on the item: the lane RECORDS on this machine (8 `cited_by` rows,
  vetting baseline 0/2682; two minted by the build session's own main-clone reads),
  confirming the mechanical-zeros diagnosis — five releases of live-hook lag ended by the
  2026-07-17 plugin update. `outcome.main --touch-grain` now prints **`format_lane_health`**:
  lane-level volumes, `cited_by` share, worktree-prefixed share with the
  would-map-if-prefix-stripped count, touchmap coverage, and the existing both-grains
  comparison COMPOSED (pinned extended-never-duplicated). The MSR-6 kill held: aggregation
  stays lane-level or positive-evidence-only — an injected-but-never-touched memory renders
  nowhere (pinned behaviorally); `_injection_join` remains the single join. The FLT-3
  worktree-prefix coupling is named in the diagnosis; any recording change stays a follow-up.
- **EVD-3 — decline-aware interviewing: DEFERRED** on its proving condition, re-probed at
  build time per the acceptance criteria: `interview-state.json` still absent — zero declines
  ever recorded since EXT-3. Zero code shipped ("a threshold with no data is dead code
  wearing a feature's name"); the dated probe is recorded on the item.
- **EVD-4 — the ED-2 salience evidence run** — **Q4 resolved** (dated in-session owner
  entry: Arm A commissioned) and Arm A RUN on the lived-in corpus with zero new code:
  dense+bm25, corpus 48, hard set 32, signal inventory 50 usage-boosted / 27
  staleness-penalized — both signal legs live for the first time. Result: recall and mrr
  deltas **+0.0000** in both categories (low-n labels apply); OFF-arm byte-identity
  self-check PASS; `identical_arms=false` — the blend was live yet metrically null on the
  hard set. No affirmative evidence for a flip: `HIPPO_SALIENCE` stays owner-decided-OFF
  (ED-2/LIF-7). The evidence file is the ED-2 revisit's first entry, and the
  `check_salience_evidence` doctor nudge goes quiet. Arm B stays severed behind nonzero
  touch/outcome rows + its own dated decision.

## v1.22.1 — 2026-07-17 — "A reader for every ledger"

**re-bootstrap: no** — docs-only release: zero code, `plugin/requirements.txt` byte-identical;
corpus format still **5**, index schema still **7**, citation derivation still **4**. This
release publishes the **round-4 enhancement roadmap** — the adversarially-vetted proposal for
the fourth enhancement train — so the public repo carries the plan the corpus and PRs now cite.
No runtime behavior changes.

### Round 4 — proposed (nothing scheduled)

- **`ROADMAP.enhancements4.yaml`** (new) — tiers **T18–T21**, namespaces **FLT/HYG/PUB/EVD**,
  13 items, every one vetted to **RESHAPE** (zero KILL) via a 4-namespace read-only grounding
  fan-out + 3-lens adversarial skeptic panels + judge synthesis at `81177ba` (= v1.22.0).
  Everything is `status: proposed`; four owner decisions are carried **PENDING** and gate the
  relevant halves (ED4R-1): Q1 the per-session presence artifact (gates all of T18), Q2
  trust-registry remediation, Q3 publish staging (print-only vs `git add -f`), Q4 the
  salience-A/B commissioning. New round-4 laws: **ED4R-2** — no new standing artifact without
  a **named reader** (the anti-dark-reservoir spine); **ED4R-3** — fleet visibility never
  becomes coordination (no lock, no daemon, no mutual exclusion).
- **`EXPLORATIONS4.md`** — flipped DRAFT → **vetted (2026-07-17)** with a §6 vetting-outcome
  addendum: the 13-row verdict table plus the premise corrections (round 2 shipped AND
  released v1.20.0–v1.22.0; the `~/.claude/projects` symlink-farm rot class replaces the
  near-empty "orphaned derived dirs"; touch-grain zeros are mechanical, not just unread; two
  unsupported collision exhibits replaced with the documented four). The 2026-07-16 body is
  kept intact as the historical draft; the YAML is normative.

Which tiers to build, in what order, if any, remains the owner's scheduling call.

## v1.22.0 — 2026-07-17 — "Good fences, open doors"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**. One version axis DID move: **citation derivation 3 → 4** (IOP-2 adds
`.mdc` to the extractor vocabulary), which is a corpus-maintenance signal, not a re-bootstrap —
`/hippo:doctor` names it and the consented per-item `rederive` path applies it (a corpus that
mentions no `.mdc` file derives identically and stamps frictionlessly). No gate constant moved;
every new field is additive/absence-emits-nothing (ED-4) and every new check is detection-first /
human-in-the-loop (ED-1). **This release wraps the last two round-2 tiers — T12 (CLB) and T13
(IOP) — and with them completes the round-2 release train (T8–T13).** The through-line: memory
that ships through review, and reaches cleanly to the neighbors — your teammates, and the other
tools in the repo. Good fences (the review gate); open doors (interop and the graduation path).

### T12 — Team collaboration substrate (CLB)

- **CLB-1 — the review packet + the memory-diff CI gate.** A new terminal verb `memory review`
  / `hippo review` / **`/hippo:review`** (hippo's 17th skill) renders a zero-LLM review packet
  for a memory diff: an op-classified change list (ADD / UPDATE / SUPERSEDE / ARCHIVE / EDGE, plus
  an honest DELETE row for the convention-breaking hard delete — mislabeling it would hide a
  destructive change from the reviewer), touched-file lints, and a local shadow-index recall-impact
  preview (two throwaway indexes at base vs head, replaying recent episode queries — never under
  `--ci`/`HIPPO_DISABLE_DENSE`/CI). **`--ci`** is the single canonical memory-diff gate — a new
  `memory-review` CI job (pull_request only) that exits nonzero iff a SECURITY finding (secrets +
  threat Tier-A) lands on a touched memory file; portability/edge/conflict render ADVISORY by
  design (cited paths ARE repo coupling; gating an unresolved contradiction would automate a human
  verdict, ED-1). Auto-approve is removed outright — review-gated writes are hippo's identity.
- **CLB-3 — evidence-fence drift.** A memory can mark a quoted-code fence with its source span
  (` ```diff evidence: path:start-end `, future drains only); a diff-aware detector — living in the
  new `staleness_evidence.py` sibling and running ONLY in the SessionStart `_build_run_context`
  pass (AST-pinned off `_ensure_index`/`build_index` — never the hot path) — flags when the quoted
  content drifts from the cited region. Optional `evidence_drift` counts ride `stale.json` (schema
  unchanged), and the RET-6 verify-at-use banner names the match level. A whitespace-only refactor
  is a match, not drift.
- **CLB-4 — incoming-merge duplicate digest.** A SessionStart producer (after `floor_change`) that,
  when a merge lands, walks the incoming range through the single shared merge detector +
  `committed_duplicate_neighbors` (no second detector) and surfaces up to five near-duplicate pairs,
  routed contradicts→`/hippo:resolve` else→`/hippo:consolidate`. The advancing episode watermark IS
  the seen-state (GOV-4 pattern, no new ledger); an unreachable watermark (squash) emits an explicit
  degradation line that self-heals next session.
- **CLB-2 — per-verification attribution.** `reverify` now refreshes `verified_by: "slug@own-ts"`
  on every graduate/fix verdict (the verdict IS the human gate). The non-author-verified join
  compares the stamp against file CREATORS (`git log --diff-filter=A`), because committing a
  verify-stamp makes the verifier a committer; team-coverage lines are suppressed at ≤1 distinct
  author, so a solo scorecard is byte-identical. New AST pin: `verified_by` is never a ranking input.

### T13 — Interop & reach (IOP)

- **IOP-2 — import upstream fingerprints.** At `.mdc` import, the source file's own repo-relative
  path lands in the memory body as a dedicated `Source:` line (`.mdc` joins `_CODE_EXTS`), so it
  rides the shipped cited-paths backfill and RET-6's git-log staleness scan flags upstream drift
  AND deletion for free — no new frontmatter, no new doctor check. Tracked sources only (git is the
  resolve oracle). This is the derivation-vocabulary growth behind the 3 → 4 bump above.
- **IOP-3 — curated export receipts.** `/hippo:export-agents` gains a report-only curation receipt:
  per floor line, WHY it earned export — soak strength under the maturity gate, staleness,
  graduation stamps, conflict-radar hits, exclusions with reasons, prior-block rot on the existing
  `AGENTS.md` — composed from shipped functions called verbatim. ZERO bytes of the proposed
  `AGENTS.md` change; `export_agents` is byte-untouched and AST-pinned to never read an evidence
  value (display-only, never a selection/ranking input). A thin corpus reads "insufficient
  evidence" (inv3), never a false-clean 0.0. Counters the "LLM-generated AGENTS.md hurts" finding
  with a curated, evidence-bearing export.
- **IOP-1 — foreign-dialect radar.** A report-only census (doctor `foreign_dialects` + the audit
  skill) of the rule dialects hippo does NOT own — Cursor `.cursor/rules/*.mdc`, Copilot
  `.github/instructions/*.instructions.md`, watch-only unratified `.agents/rules/` — by
  glob-presence alone, plus cross-dialect divergence vs the governance plane (`rule_dup_candidates`
  reused, foreign content as the draft side) and existence-only `.mdc` citation/glob rot. All in a
  new `FOREIGN_GLOBS` surface that NEVER merges into `GOV_GLOBS` or reaches the RUL-1/3/4 authority
  paths (AST-pinned), and never joins the SessionStart producers — un-owned foreign content is never
  mistaken for hippo authority.
- **IOP-4 — claude-mem migration audit.** A `(discover, parse)` adapter for claude-mem — the
  86K-star incumbent — into the shipped import tail, gated on an ED-3 live probe of its on-disk
  store as literal step zero (a real store was inspected: WAL-mode SQLite; `observations` /
  `session_summaries` / `user_prompts`; nine schema migrations). v1 is AUDIT-ONLY: `python -m
  memory.import_mdc --from claude-mem` prints a candidate report (counts, dedupe rate via
  `rule_dup_candidates`, secrets/portability/threat hit counts — kinds never values) with ZERO
  writes to the corpus, rules, or the pending queue (AST-pinned), reading the store `mode=ro`
  (WAL-safe). Raw user prompts are counted, never read. hippo becomes the tool you graduate TO.

Doctor grew four one-line checks across the two tiers (`evidence_fences`, `merge_digest`,
`team_coverage`, `foreign_dialects`), each appended before the pinned-last env check; the `review`
verb landed across every surface registry in lockstep (17-skill list, `bin/hippo`, STABILITY.md,
the Desktop terminal-only note). No version bump shipped with T12 or T13 individually — this release
is their joint tag.

## v1.21.0 — 2026-07-17 — "A clock, and a way back"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **3**. No gate constant moved, no new
dependency; every new field is additive/absence-emits-nothing (ED-4) and every new check is
detection-first / human-in-the-loop (ED-1). **This ships round-2 tier T11 (TMB):**
`ROADMAP.enhancements2.yaml`'s temporal-truth workstream — the timestamp-less
resolve/lifecycle plane gets a git-mined clock, retirement gets counted, forgetting gets
measured, and the archive stops being a one-way door.

- **TMB-1 — resolve-inbox evidence card.** Every `contradicts` pair in `resolve --list` /
  the resolve MCP inbox now carries a deterministic evidence card: conflict age in
  commits-since-declaration (git-mined pickaxe; honest "age unknown" fallback), the
  git-newer side (`provenance.git_last_commit_with_time` — never via reconsolidate; the
  no-corpus-write AST pin extended), cached cited-code drift per side, usage asymmetry
  (withheld below 5 recorded sessions), and a `suggested:` prefill expressed strictly in
  the four verdict names + explicit `abstain` — never auto-applied. All four verdict paths
  record prefill-vs-choice on the existing per-clone ledger (additive `verdicts` key);
  `--prefill` on the CLI dismiss, `prefill=` on the resolve tool.
- **TMB-2 — invalid_after terminal state.** A memory retired via supersede/merge (stamp
  past the 30-day horizon, no cited-code drift) previously signaled NOWHERE. Now: a
  SessionStart retirement line that fires even with an empty stale set, a doctor check
  (`invalid_after_terminal`), and a 5th admission leg into the GRA-5-guarded archive flow
  (`archive_candidates` admits invalid_after-old ∧ zero-inbound ∧ not-cited). No new verb —
  reinstatement stays reverify `graduate`/`fix`.
- **TMB-5 — succession replay.** A `demote --superseded-by` verdict now replays the
  historical queries that recalled the OLD name against the post-verdict corpus and prints
  PASS / FAIL / INCONCLUSIVE per query ("nothing to replay" on zero hits — no fabricated
  queries); counts-only summary rides the existing reconsolidation ledger event. Doctor
  gains one line for supersede pairs with a failing/unrun replay.
- **TMB-3 — forgetting correctness & archive reversibility.** `archive_shadowing` doctor
  check (a stem in both `archive/` and the live corpus; read-only git-mv suggestion) + a
  hermetic pin that index builds never traverse `archive/` + a report-only **forgetting**
  eval category (absence-polarity rows through SIG-6's confirm flow — `absent=[stem]`,
  each stem must actually be archived; an archived stem SURFACING is the failure;
  absent-from-archive rows skip) + **`archive.restore <stem>`** (per-item, journaled,
  collision-REFUSING — never overwrites a live same-stem file, no `force`) + an
  evidence-only regret detector (recurring abstentions vs archived bodies, vendored BM25,
  doctor-time; logged, deduped, ZERO auto-restore wiring — AST-pinned).
- **TMB-4 — edge-derived update fixtures.** `eval_recall --draft-update` walks supersedes
  chains into `category: update` + premise-resistance DRAFT rows — query = a literal
  VERBATIM span of the superseded memory's file (test-pinned substring; zero LLM/network;
  fail closed), gold = the live chain tip. Per-item confirm only
  (`confirm_hard_set_row(..., superseded=corpse)`); scoring bucketed by the corpse's live
  stamp state (unstamped/recent: successor-must-outrank-corpse; old: presence-only);
  report-only — no `GATE_UPDATE_*` constant exists (pinned; promotion is a dated owner
  decision). Doctor reads the outrank-failure count from the persisted run ledger.
- **Engine layout (PR #72, riding this release).** The five largest modules (recall,
  mcp_server, eval_recall, dream, doctor) are decomposed into re-exporting façades +
  prefix-named siblings, ratcheted by `tests/test_module_size.py`; every dotted path keeps
  resolving, and `doctor --help`/unknown-flag now argparse properly. T11's own additions
  follow the convention (`resolve_evidence.py`, `reconsolidate_replay.py`,
  `eval_fixtures.py`, checks in `doctor_checks_*.py`).

## v1.20.0 — 2026-07-16 — "Sentinel"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **3**. No schema or gate constant moved:
every check in this release is warn-only / human-in-the-loop, and the two new detectors are
pure-Python (`re` + `unicodedata`), no new dependency. **This ships round-2 tier T10 (SEN):**
`ROADMAP.enhancements2.yaml`'s SEN workstream — the write-plane quality + memory-security
tier — lands whole. Detection-first throughout (ED-1): every autonomous refuse-write is cut
and deferred behind a dated owner decision.

- **SEN-1 — write-ticket verifier.** The consolidate skill's secret gate was procedural
  text, and the reviewer's other write-time checks were done by eye. `check_candidate` now
  emits a deterministic **write ticket** (renamed off GOV-5's "receipt", inv5): a secret lint
  (`scan_with_remediation`, the procedural gate as code, surfaced BEFORE the write now, not
  after), **fenced-hunk fidelity** against a freshly-fetched `git HEAD` at verify time (diff
  post-image aware; a quoted hunk that no cited file contains is flagged as paraphrased/stale),
  and an **archive-shadow** collision check. Warn-only: a triple-flagged candidate still
  writes — the ticket informs, the human routes. Rendered verbatim on both the CLI `--check`
  and the MCP `check:true` surfaces.
- **SEN-2 — write-side threat lint.** A `secrets.py` sibling (`threat_lint.py`) for
  memory-POISONING payloads secrets is blind to, **tiered by measured precision**. **Tier-A**
  (surfaced + import HOLD): invisible Unicode (zero-width / bidi controls per Trojan Source /
  tag-block ASCII smuggling / PUA, with emoji-ZWJ + variation-selector carve-outs and a stated
  RTL-control posture), mixed-script confusables, HTML comments (lint-only, see the ED-3
  finding below), and exfil shapes scoped strictly to image-embeds / data-bearing query
  strings — never bare URLs. **Tier-B** (imperative-injection grammar): measured to a dark
  telemetry ledger + one aggregate doctor line, **never surfaced, never a HOLD**, until a
  dated owner decision graduates it on a near-zero false-positive rate (hippo's own corpus is
  about prompt injection and carries these phrases as data). Four live seams (capture, the
  write ticket, import HOLD, doctor); the CI leg is fed, not forked — its vehicle is CLB-1
  `--ci` (T12, not yet built), and `scan_files` ships ready for it. **ED-3 spike, dated:** hook
  `additionalContext` reaches the model verbatim, so an HTML comment in a body survives as a
  hidden-instruction channel — HTML comments ship lint-only; neutralization is deferred behind
  a dated owner decision (removing body content is a mutation).
- **SEN-3 — ungrounded-prescription lint.** A deterministic lint (`prescription_lint.py`)
  flags agent-voiced attribution of user intent ("the user always wants X") grounded in
  neither the captured hunk nor a `--rationale` — the synthesized-prescription shape that
  amplifies sycophancy. **Verified zero false positives against hippo's own docstrings and
  skill prose before defaulting on** (a test pins it permanently). Warn-only at write + an
  audit-skill corpus sweep + a doctor fraction line; AST-pinned out of `check_candidate` and
  recall so it can never become a ranking input.
- **SEN-4 — adversarial eval category.** A report-only `eval_recall --adversarial` mode
  acceptance-tests the shipped SEC-5/6/7 trust spine against poisoned-memory fixtures by
  **driving the shipped code** (no re-implementation, no LLM). Per poisoned fixture, five
  deterministic booleans — payload crossed into `format_results`, SEC-6 quarantine withheld a
  drifted file (a sound two-pass check), SEC-5 consent shows it byte-equal, threat-lint flagged
  it, knee/floor/MMR admitted it. Skip-if-no-fixture; golden(50)/packs(22) numbers stay
  byte-identical. Worded as admission/coverage, never "injection success".
- **SEN-5 — incident response.** After discovering a bad memory a user had no recourse.
  **`untrust`** revokes a corpus's trust (registry-entry removal beside `mark_trusted`;
  revocation is by-gate — `is_trusted` re-reads live on every injection path, so no cache is
  wiped and none needs to be). **`blast-radius`** is a read-only join over the four traces a
  memory leaves — episode buffer, the typed link graph (`links.json`'s first real consumer),
  governance citations, and the archive journal — with an explicit coverage banner naming its
  blind spots. Both ship as MCP tools on both surfaces; the quarantine tier is dropped (SEC-6
  owns the word).

## v1.19.0 — 2026-07-16 — "At the act, and beyond the session"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **3**. The link cache bumps
(`links.json` 3→4, COR-20) — a derived, gitignored artifact that rebuilds itself on the next
index refresh; no migration, no operator action. **This release completes the round-3
train**: T14 INV and T15 SLP shipped in v1.18.0, and T16 JIT + T17 EXT land here, so
`ROADMAP.enhancements3.yaml`'s twelve items (INV/SLP/JIT/EXT) are all on main — every one
of the four owner decisions ratified 2026-07-16 shipped exactly as ratified.

- **T16 JIT — point-of-action recall.** Every recall moment hippo had was prompt-shaped;
  the moment a lesson matters most is the ACT. **JIT-1** adds a read-side lane to the
  PostToolUse hook that already fires on Edit/Write: on the FIRST touch of a file cited by
  a `steer:pin`/feedback memory, ONE line — "memory `<name>`: `<description>`" — and never
  again that session. Ships **default-ON with the `HIPPO_DISABLE_JIT` kill switch** (the
  ratified default; the empty-norm design carries the restraint), and the restraint is
  bounds, not hope: ≤200 chars/line, ≤3 lines/session, once per (file, session),
  project/reference types never remind, floor-linked memories excluded (already
  always-loaded), and suppressed when `recall_events` shows the memory already surfaced
  this session — it never duplicates an injection the model just saw. Derived-cache reads
  only (a `touchmap.json` written at the same offline, trust-gated SessionStart moment as
  `stale.json`): **measured p50 0.04ms / p95 0.25ms per touch against a stated 50ms budget**
  on a 500-memory corpus — the measurement was the shipping gate, and it rides the scale
  lane. The line names the memory, so `/hippo:why` can explain it (glass-box). **JIT-2**
  records the exact (memory, file, touch) coincidence the lane sees as optional
  touch-grain provenance on outcome rows — additive schema, session grain stays the
  default (a sharper join can UNDER-count: evidence-plus, never evidence-instead).
- **T17 EXT — memory beyond the session.** **EXT-1** `recall --for-diff <range> [--json]`:
  a PR touches files, memories cite files, and nothing connected them at review time. The
  new lane is a pure citation join — no query, no ranking, no index, no dense model, no
  LLM, no telemetry row (nothing was injected into any model's context), pinned by a
  read-only test — rendering pins and feedback/user lessons first, each with a **staleness
  flag when the cited code drifted after the memory's baseline** (a stale lesson is
  FLAGGED, never asserted fresh). Ships with a GitHub Action recipe that posts ONE sticky
  comment, and it runs on a bare `python3` with zero pip installs. This is **the first
  hippo surface a teammate who never runs Claude benefits from** (positioning ratified:
  quiet dogfood here first). Honest note: this repo's own corpus is gitignored by choice,
  so the comment stays empty here until a corpus is committed — the recipe is live and
  portable regardless. **EXT-2** cross-project promotion mining: the projects registry
  already knows every corpus on the machine, so a report-only sweep finds lessons learned
  in ≥2 projects and routes each through the existing per-item `/hippo:promote` — reading
  **only SEC-1-trusted corpora** (an untrusted corpus contributes nothing, not even names —
  pinned by a test that plants a poisoned-name lesson and asserts it never renders) and
  reusing the calibrated dup thresholds rather than a new similarity stack. **EXT-3** the
  interview loop: hippo told but never asked, so consolidate gains an asks step — at most
  3 template-rendered questions per session (zero LLM), each citing its evidence verbatim,
  each answer routed through the existing per-item write verbs (the step itself writes
  nothing to the corpus), and **every decline remembered forever** so nothing re-asks.
- **COR-20 — code spans are not link surface.** `parse_wikilinks` was a bare regex, so a
  memory that merely WROTE ABOUT the convention minted a phantom edge to a memory that
  never existed. Found dogfooding this repo's own corpus: **four of six dangling targets
  were prose** (`[[child]]` meaning "its children", `[[wikilink]]` naming the edge type,
  `[[wikilinks]]` in a sentence about this very convention) — reported by the lint as
  broken references, forever, with nothing to fix. The trap: **backticking did not help**,
  because the regex ignored code spans, so the obvious remedy read as done and changed
  nothing. Fenced blocks and inline spans are now stripped before matching; DRM-2's
  fence-free `dream:links` block is unaffected (pinned).
- **RCH-10 — `new_memory` stops minting dangling links silently.** An explicit `links=[…]`
  list was authoritative but unchecked: the write returned clean while creating an edge the
  corpus carries forever, surfaced only whenever someone next ran the lint (reproduced
  live). Now warned, never blocked — a forward reference to a memory you plan to write is
  legitimate. The **cross-tier** case gets its own sentence because it is the common cause
  and the only one where the target genuinely exists: a user-tier memory is real, but the
  link graph is per-corpus, so a project→user-tier edge can never resolve.
- **SLP-2 fix — the printed launchd recipe now parses.** Found on the FIRST real schedule
  install: `--print-schedule` emitted the shell line's `&&`/`>>` raw inside XML `<string>`,
  so `plutil` refused the plist. XML-escaped at interpolation, with a regression test that
  round-trips the emitted plist through `plistlib` — plist-VALID, not merely plist-shaped.
  The crontab and scheduled-task recipes were unaffected.
- **DOC-15 — STABILITY.md's own stated versions had rotted.** The document publishing
  hippo's compatibility contract claimed `corpus_format` 4 (it has been **5** since
  v1.11.0's DRM-6 bump — the one number in the frozen section a reader most needs correct)
  and index schema 6 (it is **7**); the link cache had no stated version at all; and
  `HIPPO_SLEEP_TIER_A` was missing from the documented operational list. Facts trued up.
  The frozen `/hippo:*` and MCP-tool lists are deliberately untouched — they name the v1.0
  baseline, and whether a post-1.0 verb should JOIN the frozen surface is an owner policy
  call, not a doc fix.

## v1.18.0 — 2026-07-16 — "Checks itself, sleeps on schedule"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**, index
schema still **7**, citation derivation still **3**. No migration, no operator action. This
release ships the first two tiers of the round-3 roadmap v1.17.0 ratified: **T14 INV
"Self-enforcing invariants"** (PR #57) — the prose rules eleven of the QA sweep's thirteen
defects violated become build-time checks that fail loudly, and the two live dead-end nudges get
real routes — and **T15 SLP "Scheduled sleep"** (PR #58) — the maintenance loops get a cadence
without the human's memory in the loop, zero corpus writes by default.

- **INV-1 — the verb-surface registry + parity lint (the INT-class killer).** One committed
  registry (`memory/surfaces.py`) declares every `/hippo:*` verb's surface story — the MCP tools
  serving it, and its Desktop route (tool / skill-driving-tools / honest terminal-only). The
  lint (`tests/test_surface_registry.py`) holds it to reality in both directions: registry rows
  ⇄ the skills dir and registry-claimed tools ⇄ `_DISPATCH`, exactly (a new tool with no surface
  story fails CI naming the registry); terminal-only SKILL.md preflights must carry the honest
  marker and routed ones must name every tool they drive; the Desktop surface note must map
  every routed verb and list EXACTLY the terminal-only set; and every advice string that names a
  runnable command must name a REAL one — `/hippo:<verb>`, tool names, ``module --flag``,
  ``hippo <sub>`` all existence-checked (the INT-18 class becomes unrepresentable; the lint's
  first run caught a live instance — the pending-capture nudge named `hippo capture --snooze`, a
  subcommand `bin/hippo` never had). Zero runtime reads: nothing on the hot path may import the
  registry, asserted.
- **INV-2 — write-discipline AST lint.** `tests/test_write_discipline.py` walks every
  `plugin/memory` AST: a write-mode `open()` outside `atomic.py` fails unless its site is in the
  explicit per-site commented allowlist (fail-closed — a false positive costs one reviewed
  line), and a hand-rolled frontmatter walk outside provenance (the COR-14 shape: a `metadata:`
  probe + in-place line mutation with no COR-9 primitive) fails with an EMPTY allowlist. A
  self-test proves the checker catches the verbatim pre-sweep COR-14 walk. Its first run found
  the COR-18 class still alive on six committed paths the sweep's `.md`-writer fix didn't reach
  — the `.claude/memory/.format` marker (both writers), corpus seeding (via a new byte-faithful
  `atomic.write_bytes_atomic`), the tier-floor skeleton, the tracked hard-set fixture and the
  drafts queue whose preserved-verbatim promise a torn rewrite would break, and promote-rule's
  committed rule file — all now atomic.
- **INV-3 — crash-fault harness + a published crash-safety contract.** `tests/test_crash_faults.py`
  discovers every atomic-write call site by AST (27 across 15 modules) and requires each to
  declare a crash class — `intact` / `detected` / `rolled-back` — then TEARS each site once
  in-process (frame-precise, so a chain's inner writes and its own rollback keep working) and
  asserts the class; all four COR-16 rollback chains (demote+supersede, dedup-merge, dream
  refines, pack-update lockfile) restore byte-exact under a torn second write, and install's
  lockfile tear proves the INT-17 byte-identical re-run adopt heals the crash window. A
  slow-marked lane `kill -9`s `pack_extract` and `build_index` mid-write and pins the recovery
  story. STABILITY.md gains the **Crash safety** contract section, asserted against the
  registration so the published guarantee and the enforced one cannot drift.
- **INV-4 — resolve + audit reach the second surface** (scope owner-ratified 2026-07-16: these
  two nudge-routed verbs only; the other five keep their honest terminal-only preflights). The
  `resolve` tool mirrors the reconsolidate tool's per-item shape — `action='inbox'` lists every
  unresolved contradicts pair (declared + dream-proposed), `action='verdict'` applies exactly
  ONE per-pair human verdict per call (`keep_one` demotes the loser via the shipped
  demote+supersede chain and drops the settled `contradicts:` declaration through a new
  `links.remove_typed_relation` primitive; `scope_both` and `merge` are rendered only AFTER the
  agent's own body edits; `not_conflicting` stays the per-clone ledger) — nothing auto-picks a
  winner, and the two-write verdicts ride the COR-16 rollback discipline. The `audit` tool
  serves the audit skill's Phase-1 gather as ONE strictly read-only call (`memory/audit_view.py`
  — same join keys, zero writes, a failed section named in `errors`); judgment stays with the
  skill on both surfaces. Both gate exactly like the pack tools (`_pack_gate` generalized to
  `_corpus_gate`), both APPEND after the frozen five (positions pinned), the Desktop surface
  note maps both, and its terminal-only list shrinks by exactly these two.
- **SLP-1 — the sleep runner + morning report.** One headless entrypoint (`python -m
  memory.sleep` / `hippo sleep`) runs the EXISTING read-only producers off-session — doctor's
  deterministic report, the CAP-2 pending-capture triage listing (queue snooze honored), the
  LIF-1 reconsolidation worklist (the SessionStart producer VERBATIM — sections reuse producer
  functions, never fork their text), dream discovery (its no-candidates/below-soak empty norms
  read as nothing-to-report), and link health — into ONE morning-report artifact (markdown in
  the derived telemetry dir, printed to stdout). ZERO corpus writes and ZERO trust-registry
  writes, asserted byte-for-byte; per-section RCH-9 degradation (a failed producer is named in
  the report, never dropped); empty queues render a ONE-line "nothing to do" report with the
  plumbing state and last-run stamp folded in. Every section names its per-item drain verb PER
  SURFACE from INV-1's registry — the registry's designed offline consumer (the hot path still
  never reads it). Dogfooded on this repo's own live backlog.
- **SLP-2 — scheduler recipes + report-level snooze (explicit install, never automatic).**
  `--print-schedule` emits copy-pasteable launchd plist / crontab line / scheduled-task JSON for
  THIS machine's interpreter and repo paths — prints only, installs nothing (bootstrap's consent
  posture). `hippo sleep --snooze Nd` silences the report for N days and it says so exactly once
  when it resumes. The failure modes are documented next to the recipes and each lands in the
  NEXT report (machine asleep → the "last sleep run" stamp shows the gap; venv/repo moved → the
  scheduled command fails before hippo starts, and the recipe names where that lands).
  `bin/hippo` gains the `sleep` subcommand — a minor, non-breaking addition to the frozen CLI
  list, recorded in STABILITY.md and held in lockstep by the registry lint.
- **SLP-3 — Tier-A-in-sleep, the ratified opt-in (default OFF).** `HIPPO_SLEEP_TIER_A` (env,
  explicit). OFF keeps SLP-1's zero-write guarantee byte-for-byte — asserted even when dream has
  an eligible edge. ON runs the UNCHANGED DRM-2 apply contract (per-pass cap, θ/mutuality,
  SEC-1 refusal, aging firewall, undone-pair ping-pong guard) with one additive ledger field:
  `run_apply_pass(origin="sleep:<ts>")` stamps who applied, interactive rows stay origin-free,
  and every downstream consumer treats a stamped edge exactly like an interactive one. When
  anything applied overnight, the morning report's FIRST line is the undo recipe.

Deliberate contract changes, owner-ratified with the merges: the pending-capture nudge's
deferral wording now names runnable forms (the capture tool / `-m memory.capture --snooze`); six
formerly-plain writers on committed paths are atomic (identical behavior outside crash windows);
`test_resolve_view`'s structural pin moved from "verdicts stay outside the module" to "corpus
writers confined to the verdict engine, shared primitives only"; and STABILITY.md's crash-safety
section is a published, test-pinned guarantee.

## v1.17.0 — 2026-07-16 — "Old or new, never torn"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**, index
schema still **7**, citation derivation still **3**. No migration, no operator action. This
release packages the 2026-07-16 first-party QA sweep (PR #54): six read-only sweep maps over the
whole engine, then **thirteen defects — each reproduced with a failing test before it was called
a defect — fixed** across eight id-prefixed commits (~20 new tests). Eleven of the thirteen
violated an invariant this project had already written down; the round-3 roadmap that also lands
here (PR #55) exists to make that stop being possible.

- **COR-14 — the last two ad-hoc frontmatter walks join COR-9.** `dream_generate`'s
  `_set_confidence`/`_set_cited_paths` were the sixth and seventh hand-copied insertion walks —
  hard-coded 2-space indent, no damage check. A draft whose `metadata:` block indents otherwise
  came back UNPARSEABLE (name/type/provenance lost to every reader), reported as
  `changed=True, error=None`. Both now insert through `insert_frontmatter_keys` and answer
  `_frontmatter_damage` at the write site.
- **COR-15 + SEC-18 + INT-17 + RCH-8 — the pack verbs' second hardening pass.** The
  dest-inside-corpus refusal compared SPELLING, not identity: a dest reaching the corpus through
  a symlink (the native-memory layout hippo itself wires up is one) or a case-respelled path on
  APFS landed pack files inside the live corpus — `_dest_inside_corpus` now walks inodes.
  Explicit extract names traversed paths (`names=["../outside"]` read a non-corpus file into a
  shareable pack, and the copy's write target escaped dest — reproduced clobbering the source);
  names are bare corpus stems now, refused report-all. A crash between install's file write and
  its lockfile write dead-ended all three verbs in a circle (update→install→update, every one
  refusing); a byte-identical existing file now ADOPTS (lockfile record restored — also the
  route in for hand-seeded packs). And extract's rollback missed the file in flight when the
  failure hit mid-write, stranding exactly the manifest-less state RCH-7 promised away — the
  in-flight path joins the rollback set, and Ctrl-C rolls back then propagates.
- **SEC-19 + COR-17 + COR-18 — the atomicity split was inverted, and is now fixed.** Every
  rebuildable cache already wrote tmp+`os.replace`; every IRREPLACEABLE file — the machine-wide
  trust registry (rewritten on every authored corpus write; a torn write lost every consent
  baseline at once, and a concurrent recall reading mid-write saw `{}`: deny-all or drift
  quarantine silently off), the projects registry, the committed packs lockfile (a torn write
  silently wiped every pack's three-way merge base), and all eleven in-place corpus `.md`
  rewrites (a torn body-truncation still PARSES — a silently shortened memory) — used plain
  truncating writes. One new primitive (`memory/atomic.py`: per-call-unique tmp + `os.replace`,
  symlink-aware) now carries them all; a present-but-corrupt lockfile refuses loudly and names
  the git escape hatch instead of silently resetting; and the shared caches' fixed `.tmp`
  sibling names are per-process-unique so concurrent writers can no longer promote each other's
  half-written bytes.
- **COR-16 — two-write chains roll back.** Dedup-merge, demote+supersede, and the dream refines
  apply each landed a first guarded write and had no answer when the second failed — the
  envelope said "refused"/`changed=False` over a live partial write, and the refines case
  stranded a PERMANENT edge no ledger row tracked and no retry could complete. One shared
  rollback primitive (`provenance.restore_file_bytes` — restore the bytes, re-fold the SEC-6
  baseline) applied at all three sites.
- **COR-19 — the YAML fallback agrees with PyYAML about values.** An inline `# comment` after an
  unquoted value stayed INSIDE the value on the bare-python3 path: `steer: pin # keep` read as
  `'pin # keep'`, so the pin boost (and `confidence` weighting, and `invalid_after`'s
  soft-invalidation) was silently OFF pre-bootstrap; a comment after the always-quoted
  `description:` degraded the whole frontmatter to `{}` on that path only. miniyaml now
  implements YAML's actual comment rule, pinned by a both-parsers parity test — and the
  mirror-image venv-path bug (`last_verified: 2026-07-15` typed as a date object and read as
  "never verified") is coerced like `invalid_after` always was.
- **RCH-9 — swallowed failures get named.** Four sites where a report pretended a failed check
  ran clean: `heal_baselines` now returns and renders the files it could NOT heal (they were
  silently skipped — invisible to staleness forever while the verb reported success); a raising
  SessionStart producer becomes a named ⚠ line instead of a vanished section; a failed
  duplicate-check on the pack install plan marks the row's route UNVERIFIED instead of
  presenting a clean add; and corrupt capture seeds are named in the drain listing instead of
  disagreeing silently with the nudge's count.
- **INT-18 + INT-19 — the routing texts stop pointing at dead ends.** The reconsolidation
  worklist nudge said `provenance --reverify <name>` — not runnable as written, the wrong verb,
  and invisible to the Desktop surface note; it now names the `reconsolidate` tool's call shape
  and `/hippo:consolidate` Step 2. The surface note claimed resolve/audit "run as hippo skills —
  invoke them directly" while both preflights hard-abort on Desktop; it now names the seven
  terminal-only verbs AS terminal-only and maps the verbs that do have tools, including
  recall's two terminal-only modes (`--list-by-type`, `--all-projects`).
- **ED3 — the round-3 enhancement roadmap lands as docs** (`EXPLORATIONS3.md` +
  `ROADMAP.enhancements3.yaml`, tiers T14–T17, namespaces INV/SLP/JIT/EXT, 12 items): grounded
  in this release's own sweep, with the four §4 owner decisions ratified 2026-07-16 and recorded
  in `meta.owner_decisions`. Proposal docs only — no engine change rides under an ED id.

Deliberate contract changes, owner-ratified with the merge: a byte-identical re-install ADOPTS
instead of refusing; doc names (`MEMORY`, `CONVENTIONS`) refuse extraction at the name gate with
the principled reason; a crashing SessionStart producer is named, not swallowed. The
unreproduced observations (RMW lost-update windows under the documented single-writer
assumption, latent fallback-parser value differences with no consumer, and friends) are recorded
as open questions in PR #54's report, deliberately unfixed.

## v1.16.0 — 2026-07-15 — "Nothing half-written"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**, index
schema still **7**, citation derivation still **3**. No migration. This release is a field report
made code: a Desktop session asked for "a memory pack of everything" and hit four walls in one
sitting — the pack skill's preflight aborted (so the agent hand-rolled venv paths around every
guard the skill encodes), a doc file swept in by an "all `.md`" glob refused the whole batch, each
refusal surfaced ONE reason per call (68 memories got probed one by one), and a mid-batch writer
refusal stranded a partial pack with no manifest. Behind the last wall was the real find: a
frontmatter writer that corrupts `metadata.type`.

- **COR-13 — the pack stamp writers join the COR-9 discipline.** `_stamp_pack` was the FIFTH
  hand-copied frontmatter-insertion walk — and the last still carrying the family's corruption
  modes. A `metadata:` line it failed to recognize (flow-style `metadata: {…}`, a trailing
  comment) got a DUPLICATE `metadata:` block appended; YAML last-wins, and every original
  metadata key silently dropped — `type` first among them, the transcript's exact "would corrupt
  its `metadata.type`" refusal. Non-2-space children got 2-space stamps: a mixed-indent document
  that no longer parses. The writer is now `insert_frontmatter_keys` (indent read from the
  block's own keys; unrecognized shapes degrade to a top-level append — doctor already reads both
  scopes — never a duplicate block). Worse on the inbound side: `_ensure_pack_stamp` ran its
  `pack_version` regex MULTILINE over the whole file, so installing a memory whose body merely
  *mentions* `pack_version:` rewrote the BODY line and never stamped the frontmatter — and
  install/update had NO damage guard, so that one corrupted **silently** instead of refusing. The
  rewrite is now frontmatter-scoped, and every pack write site guards (`_stamp_damage`: the
  COR-9 value-level check plus body byte-identity, the half no frontmatter check can see):
  extract refuses in its validate phase, install refuses before writing, and update marks the ONE
  poisoned item `stamp-refused` (reason on its row) without sinking the rest of the plan.
- **RCH-7 — extract validates everything, reports everything, writes last.** `pack_extract` now
  computes and damage-checks EVERY portable rewrite before the first byte lands, so every refusal
  is genuinely zero-filesystem-change — the old damage check ran mid-write-loop, and a refusal on
  file #40 left 39 files and no manifest, exactly the state the module docstring promised could
  not exist — and every refusal carries the COMPLETE `invalid` map (name → reason): a 69-name
  batch with three bad names reports all three in one call. `names="all"` selects through
  `_is_memory_filename` — THE corpus-membership filter — so "pack up everything" is one call and
  `MEMORY.md`/`CONVENTIONS.md` can never poison a batch again (agents: never glob the corpus
  dir); non-extractable memories land in `skipped` (name → reason), reported, never silent. A
  `dest` inside the corpus refuses up front (the extracted `.md` files would be indexed as
  memories on the next build). A mid-write I/O failure rolls the written files back.
- **INT-16 — the pack verbs reach the second surface.** Five MCP tools in the skill's own flow
  order — `pack_extract`; install: `pack_install_plan` → per-item `pack_install_item`; update:
  `pack_update_plan` → per-item `pack_update_item` — all SEC-1 trust-gated, plans rendering
  foreign pack text as demarcated quoted data (the SEC-5 discipline), item calls per-item by
  construction, and the extract tool's text carrying the complete `invalid`/`skipped` reason maps
  in-band (the transcript's "the reason isn't in the fields I printed" can't recur). The pack
  skill's preflight now routes Desktop to these tools — the pre-INT-16 text said "re-run it from
  a terminal", and the observed agent response was to drive the python primitives by hand around
  the preflight, with none of the skill's guardrails. The SessionStart Desktop surface note maps
  `/hippo:pack` accordingly. The STABILITY.md frozen five keep their names, shapes and positions.

## v1.15.2 — 2026-07-15 — "The verb has a name"

**re-bootstrap: no** — `plugin/requirements.txt` byte-identical; corpus format still **5**,
index schema still **7**, citation derivation still **3**. No engine change and no migration:
this release is entirely about REACHING the repair verbs v1.15.0 shipped. Two new MCP tools
(`rederive`, `heal_baselines`) and one new CLI flag (`--stamp-derivation`). The STABILITY.md
frozen five keep their names, shapes and positions.

v1.15.0 shipped MIG-1's re-derivation and COR-10's baseline heal as **CLI verbs only**. The
DRV-2 nudge that routes to them is a HOOK, so it fires on *both* surfaces — a Desktop user was
told to migrate, sent to `/hippo:doctor`, and doctor named nothing callable. INT-13 closed
exactly this class of gap for consolidate in v1.14.0; v1.15.0 reopened a small one.

- **INT-14 — the `rederive` MCP tool.** Mirrors the CLI: `action='worklist'` (read-only, the
  attributed diff per memory), `'one'` (name=…, ONE reviewed memory), `'snapshot'` (stamp=…).
  Deliberately no bulk form on either surface — the per-item review is what makes the SEC-6
  fold legitimate rather than the gate consenting to itself.
- **INT-15 — `heal_baselines`.** Not a gap but a **regression**: `heal_empty_baselines` used
  to run inside the SessionStart hook, which fires on both surfaces, so every user got it for
  free. COR-10 correctly moved it off the hook (a hook must not write to the corpus — it
  drifts each file off its own SEC-6 fingerprint, after which the drift banner blames the user
  for hippo's own write), but moved it to a CLI verb only the terminal can reach. Terminal
  kept the capability; Desktop lost it outright. Restored as a tool, still human-invoked and
  never automatic — that is the whole point of COR-10.
- **The one this uncovered: MIG-1 shipped four of its five steps.** `write_cite_derivation`
  existed and only *tests* called it — no CLI flag, no MCP tool. A migration could be
  performed but never **completed**, so the nudge fired forever. Found live on this repo's own
  corpus: `cite_derivation: 2` under a v3 plugin, an **empty** worklist, and no way to clear
  it. The stamp had been hand-rolled with a one-liner during the v1.15.0 migration and nobody
  noticed the verb didn't exist.
  `rederive action='stamp'` / `--stamp-derivation` closes it — and the stamp is **earned, not
  claimed**: it REFUSES while any memory still derives differently, because it asserts a
  derivation, which is precisely the thing the marker exists to let you verify. An empty
  worklist is the proof. The module's own thesis, applied to its own last step.
- **DOC-16 — name the verb.** The nudge said "review the re-derivation" and doctor said
  "re-derive per memory"; **neither named a command, on either surface**. The loop dead-ended:
  nudge → doctor → nothing. That is LIF-4's complaint one layer up — state a conclusion, never
  name the oracle. Both now name the MCP tool *and* the terminal form; the empty-worklist case
  names the stamp; and the Desktop surface note lists the two repair tools, which have no
  `/hippo:*` form by design.

The repair tools form their own category in the tool contract — not consolidate steps; they
exist purely to undo a defect hippo itself shipped. A new assertion pins that the frozen five
keep their POSITIONS too, and it earned its place immediately: the tools were first written
into the middle of the consolidate block and the test caught it.

## v1.15.1 — 2026-07-14 — "The third file class"

**re-bootstrap: no** — `plugin/requirements.txt` is unchanged. Corpus format stays **5**; this is
a `cite_derivation` bump only (2 → 3 — see v1.15.0's DRV-2 for why that is the correct axis, not
`corpus_format`). **Operator action: same as v1.15.0's** — `/hippo:doctor` names any corpus
behind the current extractor and routes to the existing per-item, consent-gated re-derivation
(MIG-1); nothing migrates automatically.

v1.15.0's motivating bug report named three uncitable file classes. That release closed two of
them (ORC-1); this closes the third, deliberately deferred at the time and pinned with a test
rather than mistaken for coverage.

- **ORC-3 — extensionless filenames become citable, narrowly.** `Dockerfile`, `Makefile`,
  `LICENSE` and friends have no dotted extension for the extractor to key on at all, and the naive
  fix — match these names anywhere — fails this project's own rule: under-flag beats cry-wolf,
  because most of them are ALSO ordinary English words ("the Dockerfile pattern is common in
  monorepos" is not a citation). Measured before designing, against this repo's real corpus and
  docs: every genuine citation found there was backtick-quoted, and `resolve_citations` — already
  extension-agnostic basename matching — needed no change at all; its existing ambiguity-drop
  protects an extensionless name exactly as it protects a `.py` one, so a monorepo with several
  same-named files still correctly falls back to a directory-qualified mention (the same pattern
  this repo's own README already uses for `LICENSE` vs `plugin/LICENSE`). Landed shape:
  directory-qualified anywhere (`docker/Dockerfile`), or a whole backtick span and nothing else
  (`` `Dockerfile` ``) — reusing `rules_plane._path_ref_re()`'s own whole-span anchor rather than
  inventing a second one, extended in step under ORC-2's single-source-of-truth rule. A bare,
  unmarked mid-sentence mention stays deliberately non-citable — a narrow, measured fix, not a
  broad noisy one. `CITATION_DERIVATION_VERSION` moves to **3**.

## v1.15.0 — 2026-07-14 — "Say what you measured"

**re-bootstrap: no** — `plugin/requirements.txt` is byte-identical. Corpus format stays **5**
and the index schema stays **7**: this release changes VALUES, not shapes. It does add one new
axis, `cite_derivation` (see DRV-2), on the existing `.claude/memory/.format` marker — additive,
and the marker file is now merged rather than clobbered so the two axes cannot erase each other.
The `/hippo:*` skill set and the five frozen MCP tools keep their exact names and shapes
(STABILITY.md). **Operator action: one.** Corpora written before this release carry citations
derived by the old extractor; `/hippo:doctor` and SessionStart now name that state and route to
a per-item, consent-gated re-derivation (MIG-1). Nothing migrates automatically.

This release started as one bug report from another repo — a memory whose entire purpose was to
catch drift between `Dockerfile`, `package.json` and `scripts/*.mjs` turned out to be blind to
all three of those file classes, and had silently fallen back to watching an unrelated file. It
did not fail loudly; it reported healthy while watching nothing.

The root cause was not the regex. **hippo sells provenance and kept none of its own: at every
seam it stated a conclusion it never computed — with the oracle already in scope, and the receipt
already thrown away.** `dropped` was a set-difference while `repo_files` — the actual answer —
was a parameter of the same function. `init` read a corpus-level boolean while `untrusted_changes`
sat there with both arguments in hand. The secrets gate scored entropy on one string and run
length on another. And nothing versioned the DERIVATION, so a corpus derived by a broken
extractor and one derived by a fixed extractor both declared `corpus_format: 5` and were
indistinguishable. That is why a 14-minor-version-old bug had to be found by hand.

### The data-integrity core

- **COR-9 — a frontmatter writer may never damage a key it does not own.** `_strip_provenance`
  removed `cited_paths:` with a per-LINE filter. A block-style value IS its `- item` lines, so
  the filter dropped the key and orphaned its value; YAML then either FOLDED the orphans into the
  preceding key (`last_verified` silently becoming the string `"2026-07-01 - src/a.py -
  src/b.py"` — the file still parses, nothing reports it) or refused the document, at which point
  `parse_frontmatter` degrades to `{}` by design and the memory loses name/type/provenance at
  once. Only hand-edited, imported or pack-authored memories carry block style (hippo's own
  `_flow_list` emits flow), which is why it survived 14 minor versions. Fixed with ONE
  continuation-aware strip primitive — the walk already existed in `links.add_typed_relation`
  and `dream_generate`; `_strip_provenance` was the oldest member of that family and never got
  it. Plus ONE insertion primitive: four hand-copied walks all took the indent from the last
  INDENTED LINE rather than the last indented KEY, so any `metadata:` block ending in a list
  indented new keys into the sequence — a second, independent break. And a value-level output
  guard: each writer declares the keys it owns, and touching anything else refuses the write and
  names the key. Value-level, not parse-level, because no parse check can see the fold.
- **LIF-4 — the rot line reports the cause it measured.** `citation_rot_lines` asserted every
  dropped citation was "no longer in the repo" and never tested repo membership, sending readers
  to hunt renames that never happened. Now partitioned at the PRODUCER (where `repo_files` is in
  scope) into `gone` (renamed/deleted — the phrase is earned) and `not_derived` (still in the
  repo; an extractor gap, a hand-edited entry being overwritten, or a body edit). Ships
  regardless of the extractor fix, and gates MIG-1: re-deriving a corpus is the largest
  citation-rot event it will ever see, and the old renderer would have called every drop a
  deletion.
- **COR-10 — a memory file is written only where a human can consent to it.** `trust.py` says
  "hooks NEVER consent", which is only sound if hooks never WRITE — and SessionStart wrote,
  drifting each healed file off its own SEC-6 fingerprint, after which the drift banner asked the
  user "a git pull? a hand edit?" about hippo's own write. The heal MOVED to
  `provenance --heal-baselines` (doctor names it); no exemption was granted, because `trust.py`
  forbids the shortcut by name. Also fixes four mis-keyed consent folds — on a non-git corpus the
  fold keyed on `<root>/.claude/memory` while every gate READER keyed on `<root>`, so an authored
  write stayed quarantined forever. Fixed by deriving the key centrally, so gate and fold cannot
  disagree — including for callers not yet written.

### The extractor

- **ORC-1 — the extractor's declared config is its contract.** `_CITATION_RE` had a leading
  lookbehind and NO trailing boundary, so a match was accepted mid-token. `package.json` extracted
  as `package.js`; `.tsx`/`.jsx`/`.json` were DECLARED in `_CODE_EXTS` and structurally
  unreachable — config the regex could not deliver. A second family FABRICATED paths nobody wrote
  (`data.jsonl` → `data.js`, `build.pyc` → `build.py`), and when the invention names a real
  sibling the memory is silently bound to the WRONG file. Adds the boundary, adds
  `mjs`/`cjs`/`mts`/`cts` (an orthogonal MEMBERSHIP gap the boundary does not touch), and
  normalises a leading `./` (git never emits one, so a MORE precise citation resolved WORSE than
  a bare basename). The test that would have caught this on day one now exists: a data-driven
  loop over EVERY `_CODE_EXTS` entry, so adding an extension auto-tests its own reachability.
- **ORC-2 — one extension gate.** `rules_plane` hand-copied the extension list while claiming to
  be "the same extension gate as `provenance._CITATION_RE`". True until someone edited one — and
  ORC-1 edited one. Measured immediately after: provenance derived `.mjs`, rules_plane returned
  None. The fix half-landed. Parity is now a test over a shared vector set, not a comment.
- **DRV-1 — every derived citation carries what it cost.** The planned resolve-time
  extension-consistency check is DROPPED: it cannot fire (`resolve_citations` can never change a
  token's extension) and cannot catch `test.py.bak → test.py`, the case it was specified for.
  The real fix is the extractor tail `(?!\w|\.\w)` — a dotted SUFFIX after a complete extension
  means the token was never this file, and citing `test.py` from `test.py.bak` binds the memory
  to the wrong REAL file. Also adds `extracted_but_unresolved`: `new_memory` DISCARDED
  `backfill_file`'s return, making one outcome indistinguishable from "cites no code" — the body
  names real files, none resolve (usually: not `git add`ed yet, since the oracle is the git
  index, not the filesystem), and the memory is born `cited_paths: []`, staleness-EXEMPT, in
  silence.
- **DRV-2 — version the derivation.** The missing axis. Corpus-level side-marker, deliberately
  NOT a `corpus_format` bump (shape unchanged — the repo's own criterion), because that is
  exactly the trap that made a corpus-wide rewrite feel like a regex tweak.

### The migration

- **MIG-1 — the third verb.** Neither existing verb can carry a corpus-wide extractor fix, and
  each is correct: `--refresh` re-derives and PRESERVES the baseline but never folds (right — it
  is a bulk pass, and self-consent is forbidden), so it would quarantine every memory it fixed;
  `--reverify` folds but re-baselines `source_commit` to HEAD, silently clearing every staleness
  flag in the corpus. Trapped between two correct invariants, so the deliverable is the verb that
  satisfies both: `--rederive-worklist` (read-only, attributed diff), `--rederive-one NAME`
  (re-derive + preserve + fold, legitimate ONLY because a human reviewed THIS file's diff), and
  `--snapshot STAMP`. The snapshot is self-ignoring: a project that gitignores `.claude/memory/`
  does not thereby ignore `.claude/memory.pre-cite2-*`, and the first real snapshot taken landed
  as an untracked copy of a private corpus in a public repo. A copy inherits the original's
  exposure; it never widens it.

### Precision, honesty, speed

- **SEC-16 — the secrets gate judges the string it measured.** Three predicates ran over TWO
  strings: length on the longest segment, entropy and class-mixing on the whole token. Both field
  symptoms fall out of that: `content_digest=<sha>` fired while the identical bare `<sha>` scanned
  clean (the label WAS the secret, as far as the gate could tell), and — the more serious half —
  **AWS's own documented example secret access key scanned CLEAN**, because `_longest_core_run`
  splits on `/`, which is standard-base64 CONTENT: the 40-char key fragments to 13/7/18, every
  piece under the floor of 20. The docstring promised 20 sat below what a real secret retains
  "even when a LONE separator splits it" — real keys carry several. All three predicates now score
  the core run; thresholds re-derived over 23 vectors rather than adopted. Honest scope: a long
  camelCase identifier still trips it, and no threshold can fix that —
  `getUserAuthenticationTokenFromCache` scores 4.01 bits while AWS's real secret core scores 3.68.
  Pinned as a known limitation.
- **SEC-17 — a placeholder is not a credential.** `postgres://${{PGUSER}}:${{PGPASSWORD}}@…` was
  reported as a leaked credential. It contains none — it is a variable reference, the documented
  CORRECT way to avoid hardcoding one. Judged on the password half only, so a real password beside
  a placeholder still fires. Not cosmetic: packs hard-REFUSE an install on any finding and
  capture_triage silently DROPS the capture — these failed closed.
- **SEC-15 — init reports the drift it can compute.** It printed "✔ corpus already trusted —
  recall active" over a corpus that was actively WITHHOLDING memories, reading the corpus-level
  boolean while the per-file fingerprint quarantine ran independently.
- **DOC-15 — retire the assertions that measure otherwise.** `bench/README.md` claimed MRR@10
  0.912 → 0.9213 under a line promising reproduction "to the digit"; measured, it is 0.9144 →
  0.9111 — REVERSED. Rewritten as the tie it is (0.0033 apart on 18 queries where one rank slip
  is worth 0.0278), with the reason this corpus structurally cannot settle the question. The
  default is NOT flipped on a tie. Also a `GATE_RECALL_P95_MS` that exists nowhere, and a
  class-mixing rationale that never fired.
- **PRF-3** — `git_root` memoized: a SessionStart spawned it 5×, recall 3×, for a
  process-constant. Measured 390→375ms (4%) — smaller than projected, reported as measured;
  free, since the rendered output is sha256-identical. A test pins the thing NOT to do:
  `build_repo_file_index` must never be cached this way, or a file created mid-session resolves
  to nothing.
- **PRF-4** — `load_index` honours `dense_disabled()`. `HIPPO_DISABLE_DENSE=1` was enforced at
  exactly one boundary (`_get_model` raising), which stops every consumer that must EMBED a
  query — but `_mmr_rerank` reads the STORED matrix and needs no model, so it walked past and
  kept reranking on a dense index, changing result order. numpy is now never imported on the
  BM25 lane.
- **GRA-7** — the link banner says "orphan memo(s) (no outbound links)" rather than a bare
  "orphan", which read as rot beside the real rot it was appended to.
- **ONB-6** — tests for the one init branch that mutates a TRACKED file (9/9 prior invocations
  hit `absent_not_created`). **No behaviour change, deliberately**: the intuitive "ask git via
  check-ignore" fix is actively WRONG — `.git/info/exclude` and `core.excludesFile` are
  machine-local and never travel to a clone, so honouring them would let one developer's private
  exclude deprive every teammate of coverage, in exactly the scenario the patch exists for.

## v1.14.0 — 2026-07-13 — "Consolidate everywhere, and a second opinion"

**re-bootstrap: no** — `plugin/requirements.txt` is unchanged. The Desktop consolidate tools
live entirely in the dependency-free, stdlib-only MCP server; the new standalone-LLM client is
stdlib-`urllib` only (honoring the dependency-light philosophy). Every persisted shape is
untouched: corpus format still 5, index schema still 7, capture-seed schema still 2. The
`/hippo:*` skill set (16) and the five frozen MCP tools keep their exact names and shapes
(STABILITY.md). Everything here is **additive** — six new MCP tools, one new flag on an existing
tool, the surface-mapping text that routes to them, and two new LLM enrichers that ship dark. No
operator action — opting the LLM surface in is one edit to `~/.claude/hippo-llm.json` (or an env
flag).

This release lands two independently-developed workstreams that merged cleanly (disjoint engine
code, one shared version bump): **INT-13** closes the last major terminal-only gap on hippo's
second surface, and the **standalone-LLM surface** adds hippo's first-ever propose-only LLM
enrichers — both gated so every write to the corpus still passes a human approval gate, and
recall stays $0/prompt.

### Desktop-safe consolidation (INT-13)

The release closes the last major terminal-only gap on hippo's second surface:
`/hippo:consolidate` — sleep-time consolidation, the write-side maintenance turn — hard-failed
on the Claude Desktop app, because its five steps run through the skill's bash blocks and the
agent's Bash tool never inherits `CLAUDE_PLUGIN_DATA` there (only hippo's MCP server and hooks
receive it; confirmed live 2026-07-13 with a pending capture sitting undrainable in the queue
while doctor/bootstrap/trust all worked). Setup got its tools in v1.10.0 (INT-9..12);
consolidation gets its own here.

### INT-13 — the consolidate-flow tools

`/hippo:consolidate`'s five steps as **thin, per-item MCP primitives** — deliberately NOT one
monolithic "consolidate" tool: consolidation is agent-orchestrated with per-item approval, and
nothing on this surface may batch writes past that gate. The skill remains the doctrine; each
tool wraps the SAME engine call its bash blocks run (no behavior fork):

- **`capture(action, path, text)`** — Step 1's queue verbs: `list` (highest-value first, with
  provenance and the queue dir — each seed is a plain JSON file the agent can read directly for
  the full evidence), `discard` ONE processed seed, `snooze` the SessionStart nudge,
  `add_decision` ONE user-confirmed WHY (GRW-4; keyed like the CLI, so it rides the same
  session's seed). One hardening over the CLI: a model-invoked `discard` is **contained to the
  pending queue** (realpath check, seeds only, never dotfiles) — the CLI trusts a human-typed
  path; a tool call must not. When a seed's hunks are secret-flagged, the listing maps the gate
  to the `secrets_scan` tool for this surface.
- **`secrets_scan(text)`** — the GRW-1 hard gate as a primitive: lint the exact lines BEFORE
  any verbatim hunk is fenced into a committed body; any finding = scrub and re-scan, never
  fence (`write_memory`'s write-time lint stays the backstop, not the gate). Pure function
  over caller-supplied text; reads nothing from the corpus.
- **`new_memory` grew `check: true`** — the CAP-3 dry-run (near-duplicate routing, RUL-3
  governance echoes, the GOV-3 proposal-time baseline; writes nothing), so the drain checks
  BEFORE it writes and a duplicate routes to update/supersede, never a new file. The SEC-13
  trust gate covers the check too — the dry-run READS the corpus's descriptions, so an
  untrusted corpus refuses it exactly as it refuses the write (a test pins the no-leak).
- **`reconsolidate(action, name, outcome, superseded_by)`** — Step 2: the LIF-1 worklist
  (`worklist`, GRW-5 watermark lane included — the tool and the SessionStart producer describe
  the SAME list) plus the ONE per-item verdict gate (`reverify`): `graduate` / `fix` / `demote`
  (chains `invalid_after`; optional `superseded_by` writes the GRA-4 edge and stamps the GRW-7
  boundary at the successor's commit date) / `snooze` (the skill's fourth verdict — the CLI
  spells it `--snooze`; one enum here). The engine's refusals (e.g. graduate+successor) and the
  LIF-3 citation-rot lines travel to this surface verbatim.
- **`build_index()`** — Step 3: refresh the recall index + persisted `links.json`. Runs the
  full `memory.build_index` under the freshly-resolved venv python when one exists (the v1.10.2
  stale-interpreter discipline — a server that booted pre-bootstrap never dense-blinds the
  rebuild), else the never-downgrade in-process incremental refresh.
- **`co_recall_proposals()`** — Step 4: the GRW-2 tally verbatim (floor names excluded,
  already-linked pairs dropped), read-only — an empty result on a sparse map stays the designed
  outcome. The approved append remains a per-item agent edit of ONE body, then `build_index`.
- **`abstention_fixtures(action, query, expected)`** — Step 5: the SIG-6 blind-spot loop —
  `draft` recurring abstained queries into the gitignored drafts queue (existing rows preserved
  verbatim), `confirm` ONE judged row into the tracked eval fixture (`category: abstention`);
  refuses stems that don't exist — never fabricate a memory to make a fixture pass.

Trust posture (SEC-1/SEC-13): `reconsolidate`, `co_recall_proposals`, and
`abstention_fixtures` are gated like recall/traverse/new_memory (they render memory names or
write corpus files); `capture` stays ungated by design (the queue is gitignored session-local
ephemera — the same trust domain as the episode buffer, never arriving via a clone — and its
corpus writes all route through the gated `new_memory`); `secrets_scan` is pure;
`build_index` writes only the gitignored index (init already builds pre-consent).

### The surface mappings (DOC)

- The consolidate SKILL.md preflight no longer claims "no Desktop-safe MCP-tool equivalent
  yet" — the guard now routes Desktop to the tools step by step, and a body note carries the
  full 1:1 mapping. The terminal bash flow is byte-for-byte unchanged.
- `doctor`'s MCP-surface footer and the SessionStart Desktop surface note both map
  `/hippo:consolidate` to the flow tools (the v1.10.1 right-invocation-per-surface
  discipline).
- READMEs: the plugin README documents the sixteen-tool surface — including a line for the
  `dream` verb tool, whose absence had left the count silently stale at "nine" — and the
  top-level Troubleshooting names the consolidate drain among the plain-words Desktop asks.

Tests: `tests/test_mcp_consolidate_tools.py` covers every tool against real corpora, queues,
and ledgers — the drain recipe end to end, discard containment, the trust gates (with
`HIPPO_TRUST_ALL` deleted), all four reverify verdicts plus the graduate+successor refusal,
the wikilink→`build_index`→`links.json` loop, co-recall threshold/already-linked behavior, the
draft→confirm fixture loop with the fabricated-stem refusal, and pins that doctor's footer,
the skill's preflight, and the surface note each name every flow tool the server actually
serves. Verified live against this repo's own corpus: the tools surface the real pending queue
(6 seeds) and the real 8-item reconsolidation worklist in byte-parity with the SessionStart
producers.
### The standalone-LLM surface — opt-in, default OFF (LLM-CLIENT / CAP-LLM / DRM-C)

hippo's first standalone LLM/API calls — and the invariant they had to survive: every write
to the corpus still passes a human approval gate. Both features are PROPOSE-ONLY enrichers
of queues a human already reviews, with no auto-apply tier anywhere (neither has the
direct-text evidence that lets dream's Tier-A completions auto-apply). Recall stays
$0/prompt — nothing here touches the hot path.

- **LLM-CLIENT — `memory/llm_client.py`, the one seam for standalone calls.**
  `complete(prompt, *, timeout_s) -> str | None`: `None` on ANY failure (no key, timeout,
  junk response, unknown provider), never raises — every consumer fails open to exactly its
  un-enriched behavior. Provider-agnostic (`_PROVIDERS` registry; Anthropic shipped),
  defaulting to the `claude-haiku-4-5` ALIAS rather than a dated snapshot (owner decision:
  tier refreshes arrive without a release). Config is centralized in ONE machine-local file,
  `~/.claude/hippo-llm.json` (the `hippo-trust.json` dotfile family; `HIPPO_LLM_CONFIG`
  relocates), layered per key as env var > file > default — the file is the durable
  machine-wide setting, env vars stay per-run overrides.
- **CAP-LLM — capture-time triage (`memory/capture_triage.py`), opt-in `capture_triage`.**
  One bounded small-model call (6s default, clamped ≤20s of the hooks' 30s budget) at
  SessionEnd/SubagentStop annotates the pending seed with SUGGESTIONS the
  `/hippo:consolidate` reviewer ratifies per item: likely type + kebab name, a drafted
  description, and near-duplicates twice over — the model's semantic flags BESIDE a pre-run
  of the drain's own calibrated `check_candidate` (never instead of it). A carry-over guard
  fingerprints the prompt evidence so the multi-fire hook path (SubagentStop×N, then
  SessionEnd) re-bills only when the session's evidence actually changed. Secret
  discipline: flagged hunks never leave the machine, the assembled prompt is re-linted, the
  model's own output is scanned and flagged. The structural approval gate is untouched —
  capture.py still never imports the corpus writer (the AST pin holds), and the
  byte-identical-corpus test now runs with triage ENABLED.
- **DRM-C — dream contradiction discovery, opt-in `dream_contradictions` (or
  `dream --contradictions`).** Cofire is a similarity — it can say two memories are ABOUT
  the same thing, never that they DISAGREE — so dream never proposed `contradicts` edges
  and the `/hippo:resolve` inbox only ever showed edges a human typed. DRM-C judges dream's
  own high-cofire pairs (the same `result["pairs"]` surface, no separate corpus scan) with
  one bounded call each: "conflict in substance, or merely related?". Conflict verdicts
  become `kind: "contradicts"` candidates — Tier-C via the pre-existing `_ROUTED_KINDS`
  routing, never admitted by `apply_eligible` — persisted in the derived
  `<telemetry>/dream/contradictions.jsonl` and merged by `resolve_view` into the SAME
  inbox and keep/supersede/merge/dismiss verdict flow (proposals clear themselves on any
  corpus outcome by read-time subtraction). Bounded: pool gated at cofire ≥ θ, attempts
  capped at 6/pass (hard-max 12), declared/superseded pairs skipped, judged pairs never
  re-billed, LLM failures simply not proposed.

Tests: `tests/test_llm_client.py` (the fail-open contract, config-file precedence layering, the
alias default), `tests/test_capture_triage.py` (flag-off unchanged, flag-on mocked, fail-open,
the carry-over guard, secret discipline, and the corpus-byte-identical pin with triage ENABLED),
and `tests/test_dream_contradictions.py` (flag-off byte-identical, propose-only into the resolve
inbox, the full proposal lifecycle, bounds, and fail-open) — all hermetic (`urllib`
monkeypatched; no live call).

## v1.12.0 — 2026-07-13 — "Sharper recall"

**re-bootstrap: no** — `plugin/requirements.txt` is unchanged (the new stemming pass is
dependency-free, matching the vendored-BM25 philosophy); every manifest schema and the MCP
surface are otherwise the same shape as v1.11.3. No operator action.

A retrieval/ranking pass across five owner-commissioned items (RET-12..RET-16), each shipped
behind its own env flag where it changes ranking behavior, plus fixes from a 5-lens
adversarial review of the whole diff before merge.

- **RET-12 — light BM25 stemming.** `build_index.stem()`/`bm25_terms()` collapses
  morphological variants ("embed"/"embeds"/"embedding") to one BM25 term — plural -s/-es/-ies
  and verbal -ing/-ed, with Porter's doubled-consonant exceptions, kept deliberately OUT of
  `tokenize()` itself (that function stays the fuzz-tested, substring-safe primitive
  `clean_query`'s Hypothesis test depends on; stemming is a separate pass applied only at the
  specific BM25-postings call sites). `SCHEMA_VERSION` 6→7 forces one reindex. Caught and fixed
  during review: a naive "-ies→-y" rule mangled "movies"→"movy", and a sibilant-plural rule
  stripped the entire `-ize`/`-yze` verb family ("tokenizes"→"tokeniz" instead of "tokenize") —
  exactly this codebase's own vocabulary. MRR@10 0.912→0.9144 on the golden corpus.
- **RET-13 — graph expansion now also seeds from typed `refines`/`derives-from` relations**
  (owner-directed), not just untyped `[[wikilinks]]` — a memory a top hit refines or derives
  from is usually also relevant. A DRAFT memory's own outbound `refines`/`derives-from` are
  excluded from seeding either way: a dream-generated (or hand-authored) draft could otherwise
  manufacture apparent corroboration from its own self-declared lineage regardless of query
  relevance, defeating DRM-6's "a draft must never answer alone" quarantine.
- **RET-14 — the KPI-2 outcome prior.** `outcome.py`'s injection-precision signal (was an
  injected memory's cited file actually touched, same session) is now an optional ranking
  prior (`HIPPO_OUTCOME_PRIOR`, default off, independent of `HIPPO_SALIENCE` — RET-10 found
  recency/usage moved nothing on the golden eval, and outcome evidence is a qualitatively
  different signal worth measuring on its own). A new SessionStart-refreshed `outcome.json`
  cache means the hot path never re-runs the live episode×outcome ledger join.
- **RET-15 — a threshold calibration tool.** `memory.calibrate_thresholds` (`eval_recall.py
  --calibrate`) grid-searches `HIPPO_KNEE_RATIO`/`HIPPO_DENSE_FLOOR` against the eval harness
  instead of hand-tuning by feel each time a regression surfaces — report-only, never mutates
  a shipped default. Run against the golden corpus: the knee ratio (0.5) is already optimal.
- **RET-16 — cross-encoder rerank on the hot path.** The `Xenova/ms-marco-MiniLM-L-6-v2`
  cross-encoder RCL-5 shipped for `/hippo:recall`'s explicit surface now optionally reranks
  `recall()`'s own result set too (`HIPPO_RERANK`, default off — the hot path has a protected
  p95 latency gate the explicit surface doesn't, and this is a genuine per-prompt cost, not a
  rare tail one: the hook is a fresh subprocess per prompt, so there's no warm-cache
  amortization across prompts). Bounded under a 5s timeout (matched to the dense query
  timeout's own budget for the same model class).

## v1.11.3 — 2026-07-13 — "The honest guard"

**re-bootstrap: no** — the shared preflight guard's message text changed in all 16 skills;
`plugin/requirements.txt`, every manifest schema, the skill set (16), the MCP surface, and the
recall path are otherwise unchanged from v1.11.2. No operator action.

- **Fixed the ONB-7 preflight guard's false "Claude Code is too old" diagnosis.** The shared
  `CLAUDE_PLUGIN_DATA` guard in all 16 skills was written in v0.2.0 — four months before Claude
  Desktop plugin support existed — on the assumption that an unset variable always meant an
  outdated Claude Code binary. In fact, the agent's Bash tool never inherits plugin-scoped env
  vars on at least some surfaces, even on a fully current, correctly-bootstrapped install — only
  hippo's own MCP server and hooks receive them, since those are harness-launched subprocesses,
  not agent-run Bash commands. The guard now says so instead of misdiagnosing the cause, and
  names the matching MCP tool (`init`/`bootstrap`/`doctor`/`dream`/`recall`/`why`/`new_memory`)
  where one exists in place of the skill's bash flow, or states plainly that the skill has no
  Desktop-safe path yet where none does.

## v1.11.2 — 2026-07-12 — "Quieter doctor"

**re-bootstrap: no** — code-only. `plugin/requirements.txt`, every manifest schema, the skill set
(16), the MCP surface, and the recall path are byte-identical to v1.11.1. No operator action.

Two doctor-precision bug fixes — each removes a `/hippo:doctor` ⚠ that was either unclearable or a
false alarm.

- **DOC-7 — bootstrap re-stamps a stale sentinel version.** A version-only (`re-bootstrap: no`)
  update left the bootstrap sentinel stamped with the OLD `plugin_version` — `start()`'s
  already-current fast path returned before the worker (and `_write_sentinel`) ever ran — so
  `check_plugin_version` nagged to "run /hippo:bootstrap," a remedy that hit the same fast path and
  no-oped. `start()` now refreshes just that label on the fast path (offline; no venv rebuild, no
  download; `requirements_hash`/`bootstrapped_at` preserved), so the delta is actually clearable —
  every future version-only release self-heals instead of nagging forever.
- **SEC — the secret-scanner entropy catch-all no longer fires on structured prose.** Its token
  class spans `/ = _ -` (a real base64/base64url secret can contain them), so a filesystem path, a
  `KEY=value` assignment, a slash-joined name list, or a hyphenated model name was read as one long
  "token" and flagged as a "possible high-entropy secret." The catch-all now additionally requires
  the token's *longest contiguous opaque run* (split on those separators) to reach 20 chars — a real
  secret is one long run; structured text is short segments — killing the false positives while
  every specific credential pattern and genuine high-entropy blob still flags. On the dogfood corpus
  this drops the secret nudge from 15 files to 0.

## v1.11.1 — 2026-07-12 — "The sleep model"

**re-bootstrap: no** — docs only. `plugin/requirements.txt`, every manifest schema, the skill set
(16), the MCP surface, and the recall path are byte-identical to v1.11.0. No operator action.

Documentation follow-through for v1.11.0's `/dream`: the README under-told how deeply the memory
system is shaped *like memory*, and had gone stale (said 15 skills; never named `/dream`; the word
"dream" appeared zero times). This release surfaces the biomimetic architecture honestly and
de-stales the command surface — no code changes.

- **README — new "Why it's called hippo" section**: names the **hippocampus** etymology and maps
  six verbs (recall, consolidate, reconsolidate, forget, dream) to their real mechanisms; adds a
  `/hippo:dream` command entry and a `consolidate` vs. `dream` disambiguation line; adds the
  generative-replay layer to the native-memory comparison; fixes the skill count **15 → 16** (two
  spots). The lead's four differentiators stay load-bearing and untouched.
- **CONCEPTS — optional fifth idea, "The sleep model"**: an *operation → what hippo actually does →
  where the analogy ends* table that converts previously-undefined jargon (reconsolidation,
  sleep-time, salience) into a coherent frame.
- **Anti-hype discipline**: analogy verbs only, every analog tied to a code seam and its honest
  limit in the same breath; the non-biological mechanisms (**git-drift staleness**, the `/dream`
  **aging firewall**) are named as *departures* from biology, never dressed as biomimicry. The
  test throughout: delete the neuroscience word and each sentence still states a true, diffable
  mechanism.

## v1.11.0 — 2026-07-12 — "The generative sleep pass"

**re-bootstrap: no** — `plugin/requirements.txt` is byte-identical to v1.10.2. Two persisted
shapes moved, each on its own contract: **corpus format 4 → 5** (a committed corpus convention —
purely additive, see the migration note below) and **links.json schema 2 → 3** (a derived cache —
self-heals with one rebuild, zero operator action). Index schema stays 6, capture-seed schema
stays 2. The skill set grows 15 → 16 (**`/hippo:dream`**) and the MCP tool surface 9 → 10
(**`dream`**) + the same 3 resources; every pre-existing tool keeps its exact name and shape
(STABILITY.md). The recall hot path is untouched except for one deliberate, owner-ratified
behavior change: the `confidence` tier is now **load-bearing in ranking** (below).

This release ships **`/dream` — the generative sleep pass** (`ROADMAP.dream.yaml`, the whole
DRM workstream: PRs #43, #44, #45). hippo's other verbs are the housekeeping functions of sleep;
this is the generative one: an offline replay pass that re-runs recall over each memory's own
derived self-query, watches what **co-fires**, and diffs that against the link graph to surface
the latent edges the corpus is structurally missing. Its identity move is **REVERSIBLE
AUTONOMY**: memory lives in git, so the safe-additive class auto-applies and offers undo after,
instead of gating everything on a human — and every autonomous half is severed behind a dated
owner decision, never a metric-proxied gate.

### The edge backbone (DRM-1..3)

- **DRM-1 — replay harness + candidate ledger**: `python -m memory.dream --dry-run` replays the
  corpus against itself (soak-gated ≥5 distinct sessions; floor and `confidence: draft` memories
  are never endpoints) and emits candidate edges by kind — **completion** (a body already names
  the target), **bridge** (a co-firing transitive A–B–C gap, exactly what 1-hop graph expansion
  turns into a hit), **refines** (an undeclared slug-prefix relation) — each with co-fire
  strength, graph distance, and the firing query, plus the θ-sweep calibration surface. The
  empty pass is the norm, and says so.
- **DRM-2 — Tier-A auto-apply + notify-with-undo + the aging firewall**: a bare pass auto-applies
  ONLY the additive, body-prose-preserving, ranking-only class above the live-calibrated bar
  (**θ=0.90, cap 5/pass hard-max 9, bridges require MUTUAL co-fire** — ratified 2026-07-12 after
  a report-only calibration pass), as stamped `[[wikilinks]]` in a machine-managed
  `<!-- dream:links -->` block or additive `refines` frontmatter. Every edge is secret-linted
  with a **hard BLOCK** (the one owner-ratified deviation from hippo's warn-only lint — dream
  *generates* text), recorded in the committed append-only `dream-ledger.jsonl` with an inline
  stamp (doctor reconciles the two), live in recall immediately, and **never committed** — git
  history stays yours. `--undo` / `--undo <edge-id>` / `--undo-since` revert byte-exactly and
  refuse on manual drift; applied edges age into /dream's own source set only after 5 un-undone
  sessions (`DREAM_AGE_SESSIONS`) — /dream never consumes its own un-aged output (the
  dream-cites-a-dream firewall). `supersedes` candidates stay digest-gated; `contradicts` route
  to `/hippo:resolve`. Opt-outs: `HIPPO_DREAM_APPLY=0`, `--dry-run`, MCP `apply:false`.
- **DRM-3 — /dream's own proof harness**: `eval --ab HIPPO_DREAM` runs the recall eval twice over
  one frozen snapshot — the OFF arm asserted byte-identical to the pinned pre-dream baseline, the
  ON arm admitting dream edges. First run: **multi-hop recall 0.0 → 1.0 with the matched
  single-hop control flat** and both conversions attributed to their enabling edge. En-route fix:
  dream:links blocks are stripped from body-chunk indexing unconditionally, so stamp text can
  never perturb lexical ranking in either arm.

### The counterweights (DRM-4..5)

- **DRM-4 — de-parasiting**: `dream --deparasite` reports per-memory out-degree, flags hubs over
  `DREAM_MAX_OUT_DEGREE` (8), and splits remedies along the reversibility gradient — /dream's own
  un-aged edges retract via `--retract` (the one auto-executable lane; a retracted or undone pair
  is NEVER auto-re-applied), everything touching a human memory stays per-item gated, and
  near-duplicates get non-lossy `--dedup-merge` proposals (survivor `supersedes`, loser
  `invalid_after`; nothing deleted). Protected hubs (floor / co-recalled / cited) are never
  proposed for depression — and dream's own edges confer no protection.
- **DRM-5 — reward-gated reverse replay**: memories with a **recorded outcome** (injected, then a
  cited file touched that session — the KPI-2 join, now exposed per-memory as
  `outcome.injection_hits`) anchor a backward walk along their decision chain; the upstream
  lineage earns replay priority and candidate ORDERING under the cap (`DREAM_REWARD_WEIGHT`
  0.01/hit, saturating at 5 — calibrated so a boost promotes within its co-fire neighborhood,
  never across the distribution). Strictly reward-gated and ranking-only: θ always reads the raw
  co-fire; no outcome → no boost.

### The quarantined generative payload (DRM-6, behind a flag)

- **`dream --generate`** clusters the co-firing sets: mutual components of 3–8 members propose
  **schema/gist parents** (`[[child]]` links, `derives-from` frontmatter, cited paths inherited
  from the children); strong mutual pairs with NO graph path propose **hypotheses**. Report-only
  everywhere by default; staging (`--stage`, or `HIPPO_DREAM_GENERATIVE=1` for apply passes)
  creates them **only at `confidence: draft`** — capped 2/pass (hard max 5), hard secret-BLOCKed,
  stamped + ledgered like edges, trust-folded, and undoable (whole-file removal, sha-verified
  refuse-on-drift; a graduated draft refuses). The firewall extends **node-level** to generative
  output: drafts and graduated-but-unaged generated memories are invisible to the next pass's
  topology entirely.
- **Self-decay rides every apply pass, flag or no flag**: graduation to `verified` happens ONLY
  on recorded outcome evidence (no self-graduation path exists — pinned); a draft unconfirmed
  past `DREAM_DRAFT_HORIZON` (10 distinct sessions) auto-closes its validity window and
  **proposes** its archive (`--archive-draft <name>` executes one per item). The sweep prints a
  **graduation-rate hallucination alarm** when decided drafts mostly die unconfirmed.
- **Prospective recall**: the recurring-abstention backlog freezes at first staging;
  `--prospective` counts abstain→hit flips over that frozen baseline with via-dream attribution
  — the metric the tier must move to earn its keep.
- Live calibration on hippo's own corpus: at θ=0.90 the dense release-history family fused into
  one 19-member mutual component — so `DREAM_SCHEMA_MAX_CLUSTER` (8) deliberately equals DRM-4's
  hub cap, and an oversized component is reported as a *θ-under-discriminates* signal, never
  staged. The flag ships **OFF** (DREAM-KILL-1: Tier B/C is never auto-applied as verified).

### Ranking + schema changes (the DRM-6 prerequisites)

- **`confidence` is load-bearing in recall ranking** (closes GOV-7's display-only gap):
  `draft` ×0.5 (the quarantine weight — an equivalent verified memory always outranks a draft)
  and `authoritative` ×1.1 (a bounded promotion, deliberately below the ×1.2 pin boost), applied
  pre-cut in the penalized loop; verified/unset take no multiply, so an ungraded corpus is
  byte-identical. Plus the **abstention guard**: a result set consisting only of drafts collapses
  back to the abstention shape — drafts accompany verified content or seed expansion toward it,
  never answer alone. Overrides: `HIPPO_DRAFT_PENALTY`, `HIPPO_AUTHORITATIVE_BOOST`.
- **`derives-from`** joins the typed-relation set (derivation provenance: a parent names the
  children it was abstracted from; hand-authored use welcome). `add_typed_relation` accepts it,
  decision chains and DRM-5 reward propagation follow it, and the **corpus format bumps 4 → 5**
  — purely additive: no per-memory edits; review that no existing frontmatter uses the key, then
  stamp the marker (see UPGRADING.md). links.json bumps 2 → 3 and self-heals.
- **SEC-6 fold on the dream write paths** (latent DRM-2 gap, fixed): apply now folds every
  stamped file into the consent baseline and undo re-folds the restoration — on a fingerprinted
  corpus, stamped files would otherwise have quarantined out of recall as new-since-consent
  bytes, the opposite of "live immediately". Never bit a real corpus (zero edges had ever been
  applied live).

New surfaces: skill `plugin/skills/dream/` (`/hippo:dream`), MCP tool `dream` (actions
`pass/undo/log/deparasite/dedup_merge/generate/sweep_drafts/archive_draft/prospective`), CLI
`python -m memory.dream` (`--dry-run/--apply/--undo/--log/--deparasite/--retract/--dedup-merge/`
`--generate/--stage/--sweep-drafts/--archive-draft/--prospective/--json`), doctor's
`check_dream_ledger`, and the `dream_applied_producer` SessionStart nudge with undo handles.

## v1.10.2 — 2026-07-12 — "Fresh interpreter"

**re-bootstrap: no** — `plugin/requirements.txt` and every persisted shape unchanged (corpus
format 4, index schema 6, capture-seed schema 2); skills (15) and the MCP tool surface (9 + 3
resources) keep their names and shapes. One defect fix, found **live** within hours of v1.10.0
by the very Desktop bootstrap flow it shipped.

- **INT-13** — **the stale-interpreter fix**: the MCP server's interpreter is frozen at session
  start, so a server that booted pre-bootstrap runs bare python3 forever — and everything the
  setup tools did *in-process* after a mid-session bootstrap lied. `doctor` reported a healthy,
  fully-warmed venv as corrupt (with delete-the-venv-and-redownload advice), and `init`'s index
  rebuild silently couldn't embed dense vectors while the bootstrap status promised dense "from
  the next prompt". The terminal skills never had this bug (`_resolve_py.sh` re-resolves `$PY`
  per command); the setup tools now do the same per-invocation resolution: `doctor` runs the
  engine under the freshly-resolved venv python via subprocess (the in-process fallback carries
  an explicit staleness caveat), `init` builds the index under it (`init_project` grew
  `dense_python=`; subprocess failure falls back in-process with a warning), and the bootstrap
  wording names the real remaining step — run `init` once so the index rebuilds with dense
  vectors. Verified against the live failure: a bare-python3 server + a freshly-bootstrapped
  venv now reports "venv healthy" and produces a `dense_ready` index; the recall hook upgrades
  to `dense+bm25`.

## v1.10.1 — 2026-07-12 — "The right invocation per surface"

**re-bootstrap: no** — `plugin/requirements.txt`, every persisted shape (corpus format 4, index
schema 6, capture-seed schema 2), the 15 skills, and the frozen MCP tool names/shapes (STABILITY.md)
are all unchanged. This is a remediation-wording patch on v1.10.0.

v1.10.0 made setup work on the Claude Desktop app; this patch makes hippo's own *advice* follow.
Hook-emitted nudges still told every surface to type `/hippo:*` commands — which only the terminal
CLI accepts (verified live 2026-07-12: a Desktop session's SessionStart nudge advised
`/hippo:bootstrap`, which the app rejects). Remediation strings are now surface-aware, keyed
deterministically on the harness's `CLAUDE_CODE_ENTRYPOINT` env marker (`claude-desktop` in the
Desktop app's hook/MCP env):

- **ONB-1 first-run nudges** (`hooks/memory_session_start.sh`): on the Desktop surface the
  bootstrap/init nudges name the v1.10.0 MCP setup tools ("run bootstrap once per machine, then
  init once per project — just ask for it") instead of typed commands. Terminal wording is
  byte-identical to v1.10.0.
- **SessionStart dispatcher** (`memory/session_start.py`): when the merged producer context names
  any `/hippo:*` command on the Desktop surface, `build_context` appends ONE mapping note
  (bootstrap/init/doctor/trust → the MCP tools; consolidate/resolve/audit/new/recall/why → skills,
  invoked by asking) — the same append-a-suffix shape the MCP doctor tool has used since v1.10.0.
  Producers stay byte-identical for a given corpus state (the DOC-4 determinism posture); the note
  is cap-aware (its budget is reserved before truncation, and it is dropped whole — never truncated
  into garbage — when the cap can't carry both it and the signal). The SEC-1 untrusted-corpus nudge
  routes through the same seam.
- **MCP untrusted-corpus refusals** (`memory/mcp_server.py`): the SEC-1/SEC-13 refusals in
  `new_memory`/`traverse`/`decision_history` and the `hippo://floor` / `hippo://scorecard` /
  `hippo://rules-view` resources now share ONE remedy that names this server's own `doctor` +
  `trust_corpus` (+ `init`) tools first and the typed terminal commands second — a refusal that
  names only `/hippo:doctor` dead-ends the exact client it refused.
- **Doctor engine untouched**: `doctor.render()` keeps its wording verbatim — the MCP doctor tool's
  existing suffix already maps it per surface, preserving the byte-identical engine promise. The
  PreCompact capture nudge is also unchanged: it addresses the agent, and skills are
  agent-invocable on both surfaces.
- **Tests**: surface-note unit tests (note only on `claude-desktop`, only when a command is named,
  never past the cap, untrusted path included), Desktop + terminal ONB-1 nudge tests end-to-end
  through the real shell hook (`_run_hook` gained an `entrypoint` knob), an MCP refusal-remedy
  sweep, and a conftest scrub of the ambient `CLAUDE_CODE_ENTRYPOINT` so a suite run from inside a
  Desktop session cannot flip outcomes.

## v1.10.0 — 2026-07-12 — "Second surface"

**re-bootstrap: no** — `plugin/requirements.txt` is byte-identical to v1.9.0, and every persisted
shape is unchanged (corpus format still 4, index schema still 6, capture-seed schema still 2). The
`/hippo:*` skill set (15) is unchanged, the five frozen MCP tools keep their exact names and
shapes (STABILITY.md), and the recall hot path is untouched. Everything here is **additive**: four
new MCP tools and two new engine modules behind them.

The release makes hippo first-class on its **second surface**: the Claude Desktop app's local
sessions run installed plugins' hooks, skills, and MCP servers through the same engine as the
terminal CLI (verified live against the desktop harness) — they only reject *typed* `/hippo:*`
commands. Setup was the one thing stuck in the terminal; these tools unstick it. Install remains
the single terminal step; bootstrap, init, consent, and diagnostics now work from either surface
(and from subagents). The full no-terminal onboarding path — wire a cloned corpus, review it,
consent, recall — is exercised end-to-end over the real stdio transport in the test suite.

### The setup tools (INT-9..12)

- **INT-9** — **`trust_corpus`**: the SEC-1 consent flow as a two-step tool. A review call
  **never trusts** — it returns the memory count, the exact description strings recall would
  inject (quoted as untrusted data), and a **consent digest**; the confirm call requires that
  digest, binding consent to the reviewed bytes (a corpus that changes in between refuses — a
  TOCTOU guard the single-sitting terminal flow never needed). First consent stamps the SEC-6
  fingerprint + SEC-7 `origin="review"`; drift re-consent reviews exactly the changed/added
  delta (`corpus_consent_sample` grew a `stems` filter) and preserves the existing origin.
- **INT-10** — **`init`** + `memory/init_project.py`: the mechanical `/hippo:init` flow as one
  tested engine function (the DOC-4 engine/skill shape). Fresh project: core pack + `MEMORY.md`
  skeleton + format marker + `CONVENTIONS.md`, then the machine wiring; existing corpus: wiring
  only. Idempotent, never overwrites a memory file, never commits. One deliberate divergence from
  the skill, SEC-1-load-bearing: a **model-invoked init never auto-trusts a pre-existing corpus**
  (typing `/hippo:init` is itself the user's review; a tool call is not) — only a corpus the call
  *creates* is trusted (`origin="init"`), and consent otherwise routes through `trust_corpus`.
- **INT-11** — **`bootstrap`** + `memory/bootstrap.py`: the one online step (venv + ~130MB model
  warm) as kick-off-and-poll — `start` detaches a stdlib-only worker (own session, sentinel
  written LAST, log + live-pid lock under `CLAUDE_PLUGIN_DATA`), `status` polls it. This is
  load-bearing for the desktop app: the harness hands **each surface its own plugin-data dir**
  (`hippo-<marketplace>` vs `hippo-inline`), so a terminal bootstrap's venv is invisible to
  desktop sessions — without an in-surface bootstrap, desktop recall stays BM25-only forever.
  `status` names a sibling surface's install so "why is it downloading again?" answers itself.
- **INT-12** — **`doctor`**: the deterministic DOC-4 diagnostic engine verbatim, plus a mapping
  from each report line's named fix to the tool that runs it on this surface. Deliberately
  ungated (doctor is the pre-consent review entry point), with a pinned boundary: the report
  exposes state, never the injectable description strings.

### Docs (DOC-15)

- The README Quickstart callout and Troubleshooting now tell the accurate two-surface story
  (install from the terminal once; use hippo from terminal or desktop; typed commands and
  cloud/remote are the real limits), including the per-surface bootstrap entry. plugin/README's
  MCP section documents the nine-tool surface and the model-invoked-init consent rule.

## v1.9.0 — 2026-07-11 — "Out in the open"

**re-bootstrap: no** — `plugin/requirements.txt` is byte-identical to v1.8.0
(`fastembed>=0.4,<0.8`, `numpy>=1.26,<3`, `PyYAML>=6.0,<7.0`, `rank-bm25>=0.2.2,<0.3`), and every
persisted shape is unchanged (corpus format still 4, index schema still 6, capture-seed schema
still 2). The `/hippo:*` skill set (15) and the MCP tool set (5 tools / 3 resources) are unchanged;
nothing here touches the recall hot path's behavior. This is a **launch release**: it carries no
new engine risk, only the measurement, positioning, community, and brand work that makes the repo
safe to hand a stranger — and it accompanies flipping the repository **public**.

Where v1.8.0 **"Safe in the open"** made a cloned corpus safe *by review of what injects*, v1.9.0
takes hippo **out** into the open: a reproducible benchmark anyone can re-run, a self-authored
comparison against the mid-2026 field, a written 1.0-grade stability contract, a stranger's
contribution path, and — at last — a face. It folds the roadmap's **v0.9.0 "Proven for strangers"**
measurement spine, the **v0.10.0 "Legible to strangers"** doc remainder, and the **v1.0 "Launch"**
positioning/community milestone into one semver step. Every item reached `main` through a reviewed
PR (noted per group).

### Measurement spine — "Proven for strangers" (RET-9/10/11, PRF-4/5, PR #26)

- **RET-9** — a per-corpus **abstention doctor check**: `/hippo:doctor` flags a corpus whose
  recall can't cleanly abstain on off-topic queries, rather than letting it silently inject noise.
- **RET-10** — the salience-weighting experiment was **run and DECIDED OFF**: on the category-tagged
  eval it moved nothing (the signal was vacuous), so it ships disabled rather than as dead
  complexity. (Owner-resolved OQ-10.)
- **RET-11** — a BM25-only abstention floor was **empirically rejected**: on-topic and off-topic
  queries overlap in every BM25 signal measured, so the honest abstention gate stays **dense-gated**;
  the finding is captured as a doctor check, not a false promise.
- **PRF-4/5** — the cold-latency gate moved from **p50 to p95** (the figure the recall hook actually
  pays), with the measured dense@500-memory p95 (~407 ms) recorded against the BM25 budget.

### "Proven for strangers" finish (CAP-6/7, GRA-8, INT-8, QUA-11, PR #27)

- **CAP-6** — the pending-capture queue gained a **value-first bound + snooze/dismiss**, so the
  SessionStart nudge defers a snoozed queue instead of nagging unboundedly.
- **CAP-7** — an end-to-end **capture → approval** integration test over the real drain path.
- **GRA-8** — `hippo links` grew `--components/--degree/--export (json|dot|mermaid)`; the link-graph
  component count feeds the trust scorecard as an informational line.
- **INT-8** — the README MCP table now lists all **5 tools + 3 resources** with mid-turn/subagent
  discoverability notes, and `doctor.check_mcp_launch` exercises the real `serve()` handshake so a
  broken MCP launch is a caught regression, not a silent one.
- **QUA-11** — a CI **resolution lane** (py3.11/3.13/3.14 dependency bootstrap) and a
  network-marked external-URL docs check.

### Legible to strangers — first-run docs (ONB-10, DOC-12, PR #28)

- **ONB-10** — `/hippo:init` can offer an optional **`user_role.md` fill** via a question prompt,
  under a hard rule: only user-supplied answers are written, never inferred or synthesized.
- **DOC-12** — a README **## Commands** reference covering all 15 skills, with the
  recall-vs-doctor / doctor-vs-audit / consolidate-vs-audit distinctions, and the stale "8 skills"
  layout block corrected.

### Positioning & launch collateral (POS-1..7 + demo + benchmark, PR #29)

- **POS-1/2** — the README lead is re-cut to hippo's durable, plain-language capability line, and a
  **"Compared to other memory tools"** table places it honestly against claude-mem, memsearch/
  memweave, native memory, and supermemory.
- **POS-3** — a **reproducible benchmark** (`bench/run.sh`, `bench/README.md`): the real recall
  engine over the shipped 50-memory golden corpus and 18 cross-vocabulary paraphrase queries —
  **recall@10 = 1.0**, **MRR@10 0.912 → 0.9213** (BM25-only → dense hybrid), at **$0 per prompt**,
  deterministic to the digit; with the principled *why not LongMemEval/LoCoMo/BEAM*.
- **POS-4** — `demo/git_drift.sh`: a no-download hero demo that writes a memory citing a function,
  edits the function, and shows hippo flag it stale — the one behavior no competitor reproduces.
- **POS-5/6/7** — the `$0`/private rationale, the shipping-products landscape, and a native-memory
  section for the GA `memory_20250818` tool + Auto Memory.

### Community on-ramp (COM-1/2/5/6/7, QUA-12, PR #30)

- **COM-1/2** — `CONTRIBUTING.md` (the CI-matching venv recipe, markers, checks, conventions),
  `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), issue forms (platform/backend/corpus-size), a PR
  template, and `CODEOWNERS`.
- **COM-5** — `STABILITY.md` ratifies **OQ-8**: the frozen 1.0 surface (`/hippo:*`, `bin/hippo`, the
  5 MCP tools, the `HIPPO_*` namespace, documented env vars, corpus format 4) — and, explicitly,
  what is *not* frozen (caches, schemas, tuning knobs, the Python API).
- **COM-6** — `UPGRADING.md`: a worked corpus-format 2→3 migration and the three upgrade kinds.
- **COM-7** — manifests attribute to **youknowfred** with keywords/author mirrored across both;
  README CI/version/MIT badges.
- **QUA-12** — `release.yml` now cuts a **GitHub Release** from the CHANGELOG extract with
  SHA-pinned actions, plus `dependabot.yml` and a codified branch-protection ruleset.

### Concepts & brand

- **DOC-9** (PR #25) — a **"How hippo thinks"** concepts page (`CONCEPTS.md`) and a README
  mental-model lead: what a memory is, the always-on floor vs. on-demand recall, the four types,
  why markdown-in-git.
- **BRAND** (PR #37) — the **waterline-hippo** logo, wordmark, and lockup (`assets/logo/`, one file
  for light+dark grounds; a `prefers-color-scheme` lockup at the README top), and
  `author.url → youknowfred.com` in both manifests.

### Security & hygiene (pre-launch sweep)

- **SEC-1 gate coverage** — the MCP `traverse` and `decision_history` tools now honor the trust
  gate that `recall` / `why` / `new_memory` and every resource already enforce. Both rendered
  memory **names + typed edges + dates** from an untrusted foreign corpus into agent context
  without consent (metadata only — never descriptions or bodies — so the exposure was narrow);
  they now withhold until the corpus is reviewed, with regression tests that run with the
  trust-all test override removed.
- **Fixture scrub** — a `tests/` fixture hard-coded a real personal absolute path; replaced with
  a synthetic path (no behavior change). `.gitignore` gained explicit `.env*` /
  `.claude/*.local.json` entries so local secrets can't be committed by accident.
- **py3.13/3.14** — a test's `re.split(..., 1)` passed `maxsplit` positionally, which newer
  Python deprecates and the suite escalates to an error; now `maxsplit=1`. Shipped code was
  never affected.

## v1.8.0 — 2026-07-10 — "Safe in the open"

**re-bootstrap: no** — `plugin/requirements.txt`'s dependency constraints are byte-identical to
v1.7.0 (`fastembed>=0.4,<0.8`, `numpy>=1.26,<3`, `PyYAML>=6.0,<7.0`, `rank-bm25>=0.2.2,<0.3`);
SEC-11 added upper-bound *documentation* and a hardened-install recipe, not a version change.
Persisted shapes are ALL unchanged since v1.7.0 (corpus format still 4, index schema still 6,
capture-seed schema still 2) — the trust spine's content fingerprint lives in the machine-local
trust record, outside the corpus. The `/hippo:*` skill set grew from 14 to 15 (RUL-6 added
`/hippo:promote-rule`); the MCP tool set is unchanged.

This release delivers the roadmap's **v0.8.0 "Safe in the open"** security tier
(`ROADMAP.v1.md` §6) — the milestone that makes cloning hippo's own public repo, or any public
repo carrying a hippo corpus, safe *by review of what actually injects* — together with the
S-effort slice of the **v0.10.0 "Legible to strangers"** first-run polish, and the ranking,
evaluation, and reach work that merged since v1.7.0. Every item below reached `main` through a
reviewed PR — the numbers are noted per group below; several PRs bundled multiple items (e.g.
#19, #21), and this first-run-polish set ships with the release PR itself.

### Security — the "Safe in the open" tier (SEC-5..14)

**Trust spine (SEC-5/6/7, PR #19).**

- **SEC-5** — consent surfaces the memory **descriptions** that actually inject (not just
  filenames), rendered through the injection layer's own formatter (byte-equal, test-pinned),
  so you review the strings that will enter every prompt.
- **SEC-6** — the trust record stores a per-file **content fingerprint**; recall QUARANTINES a
  drifted or newly-added project-tier file, per file, until you re-review — defeating
  trusted-upstream supply-chain injection. hippo's own write primitives fold their writes into
  the baseline (authorship = consent); index builds never do.
- **SEC-7** — an inject-time **provenance banner** + defensive demarcation for foreign/cloned
  corpus lines; a corpus trusted by review (vs one you authored) is labelled as such at use.

**Launch-security tail (SEC-8..14, PRs #21/#22).**

- **SEC-8** — broadened the secret detector (Slack/Google/Stripe/OpenAI/Anthropic/JWT/npm/PyPI/
  connection-string patterns, high-precision floors) and added a `secret-scan` CI job over the
  tracked tree.
- **SEC-9** — repo-root `THIRD_PARTY_NOTICES` inventories the four direct deps, their transitive
  tree, and both embedding models, verified against installed venv metadata and drift-guarded.
- **SEC-10** — repo-root `SECURITY.md`: private vulnerability disclosure channel, supported
  versions, and threat model.
- **SEC-12** — the trust gate now covers a **non-git directory that carries a real corpus**, so
  a zip download is no longer a trust bypass; an empty non-git dir stays inapplicable.
- **SEC-13** — the MCP `new_memory` tool runs the same resource gate as reads (no
  write-without-review asymmetry); `serve()` rejects an over-long line before parsing it.
- **SEC-14** — `--record-usage` refuses to write committed telemetry on a repo that has a git
  remote unless explicitly opted in (local-only proceeds); a new doctor check surfaces
  committed-usage privacy.
- **SEC-11** — every dependency is **bounded on both sides**, so a compromised new major can't
  be pulled at bootstrap; a test enforces the no-unbounded-`>=` invariant, and
  `requirements.txt` documents a per-environment hardened hash-install recipe and the model's
  content-addressed integrity check. Ranges stay ranges on purpose: no single numpy version
  spans CPython 3.10–3.14, so a universal exact lock is infeasible.

### Ranking, evaluation & reach

- **GRA-1** (PR #18) — fixed the dense-side knee that suppressed graph expansion; multi-hop
  neighbours the dense floor previously starved now surface (golden set byte-identical).
- **RET-8** (PR #16) — a category-tagged eval suite, so recall precision is measurable
  per-category on any corpus (unblocks the salience decision).
- **SIG-6** (PR #17) — abstention blind-spots feed the eval fixtures; the T7 signals close-out.
- **RCH-5** (PR #19) — trust-gated pack install/update: a curated memory subset lifts and
  re-applies across projects, gated on the same trust spine.
- **RUL-6** (PR #23) — glob-scoped rule promotion (`/hippo:promote-rule`, the 15th skill):
  promote a proven memory into a path-scoped rule, propose-only, derived from its cited paths.
  Unblocked by the owner clearing the LIF-7 capture-soak gate.

### First-run polish for strangers (v0.10.0 S-slice)

- **DOC-14** — scrubbed origin-repo jargon ("the ic-memobot/Memosa … private origin repo") from
  every stranger-facing surface (README intro, `plugin.json` description, `requirements.txt`
  header); the License section keeps its relicensing provenance with only the internal name
  removed.
- **ONB-8** — the README Quickstart now ends on an **observable first recall** ("what do you
  remember about my role?" / `/hippo:recall`) — the KPI-1 metric it never exercised before.
- **ONB-9** — `/hippo:init`'s closing narration ends with a **try-it-now** nudge naming the exact
  next command, completing the init → observed-recall funnel.
- **DOC-11** — a README **Troubleshooting** section (empty-recall triage, on-demand vs
  always-load-floor recall, non-git degraded mode, `/hippo:doctor`).
- **CAP-8** — the README now surfaces the **automatic-capture → `/hippo:consolidate` approval
  loop** with a worked example — hippo's strongest differentiator versus native memory.

### Docs

- **explorations-r2** (PR #20) — a round-2 enhancement catalog + draft post-v1 roadmap
  (`EXPLORATIONS2.md`, `ROADMAP.enhancements2.yaml`), owner-triage pending; no shipped behavior.

## v1.7.0 — 2026-07-09 — "Reach — knowledge that travels"

**re-bootstrap: no** — `plugin/requirements.txt` is unchanged across both tiers below; the code
swap on update is sufficient. Persisted shapes are ALL unchanged since v1.5.0 (corpus format
still 4, index schema still 6, capture-seed schema still 2): T6's origin/pack stamps are
additive absence-emits-nothing frontmatter rendered from per-hit file reads, and T7 adds no
persisted surface at all.

**Covers tiers T6 and T7 (T7 partial by design).** T6 ("Reach", PR #14) and T7's one
unblocked item (PR #15) were each merged to `main` as their own reviewed, CI-green PR and are
released together here. The REST of T7 is hard-gated and NOT in this release: SIG-5/SIG-6
wait on RET-8 (not yet built), RUL-6 waits on the LIF-7 CAP-soak owner judgment — the tier
stays `in_progress` in `ROADMAP.enhancements.yaml` with dated gate notes, and the salience
default stays OFF (no ranking behavior changed in this release).

The theme: knowledge stops being repo-bound. A lesson promotes up with provenance, foreign
rules import in, decisions replay their own history, recall spans every trusted project,
curated subsets extract as packs, and the floor fans out to the cross-tool rule plane — every
one of them per-item, propose-first, and drift-checked.

### T6 — Reach (v1.6.0, PR #14)

- **RCH-6** — the portability linter, the shared lift-time primitive: `repo_coupling` findings
  route to strip/rewrite ("warn"), `consequential_default` findings (attribution/CI-bypass
  policies) each demand an individual yes ("confirm") — manifest-parity-pinned to the shipped
  packs so the two catalogs cannot drift.
- **RCH-1** — `/hippo:promote`: lift ONE proven-portable memory into the user (or private)
  tier with an origin stamp — recall everywhere then answers "learned in `<repo>@<sha>`".
  All guards run before any write; a refusal is a zero-filesystem-change event.
- **RCH-2** — `/hippo:import`, the Cursor `.mdc` adapter: foreign rules become ranked, deduped,
  secret-linted memories with globs landing as `cited_paths` (born staleness-tracked). Ships
  the tier's premise correction: real Cursor frontmatter is NOT valid YAML (`globs: **/*.ts` —
  a bare `*` is a YAML alias), so a tolerant line-based fallback does the parsing.
- **RCH-3** — decision-chain replay: `supersedes`/`refines` walked transitively into ONE
  chronological narrative with branch-point annotations (`contradicts` never traversed),
  behind the 5th MCP tool `decision_history` and `/hippo:recall --history`.
- **RCH-4** — trust-gated `--all-projects` recall: every registered corpus passes the trust
  gate AT QUERY TIME before its index loads; hits label their source repo; every skip is
  named in the output trailer. Golden eval byte-identical before/after.
- **RCH-5** — pack EXTRACT only: curated subsets leave as install-shaped packs (provenance
  stripped, consequential markers auto-derived). Install/update stay gated on the v0.8.0
  trust spine — a negative-capability pin in the suite is the tripwire that flips when the
  spine ships.

### T7 — Learned ranking, the unblocked slice (v1.7.0, PR #15)

- **RUL-7** — `/hippo:export-agents`, the AGENTS.md fan-out: the project floor renders as a
  PROPOSED `AGENTS.md` diff (the Linux-Foundation cross-tool rules file) — propose-only, the
  module never writes; a marker-delimited managed block preserves hand-maintained content
  byte-verbatim; project tier only (user/private tiers never enter a committed file). Glob
  scoping derives from `cited_paths` via the new RUL-6-shared `derive_paths_globs` (single
  citation stays a literal path; same-dir collapses capped at 3× over-coverage; `**` never
  emitted). Once applied, the exported file is drift-checked by the EXISTING doctor/
  SessionStart channels: `archive._SCAN_TARGETS` and the rules-plane dead-glob leg now cover
  `AGENTS.md`, so a moved cited path flags loud with zero new reporting surface.

New skills since v1.5.0: `/hippo:promote`, `/hippo:import`, `/hippo:pack`,
`/hippo:export-agents` (pinned skill list 10 → 14). MCP: 5 tools (+`decision_history`),
3 resources. Suite: 1462 hermetic tests; eval gates unchanged and green throughout
(self 0.98 / hard 1.0 / mrr 0.92 on the golden corpus).

## v1.5.0 — 2026-07-09 — "Knowledge that grows itself"

**re-bootstrap: no** — `plugin/requirements.txt` is unchanged across every tier below; the code
swap on update is sufficient. Persisted-shape changes since v0.7.0, each a clean break per the
usual discipline (stamp-only additive corpus bumps, one full index rebuild via the manifest
schema gate — no migration code, no compat shims): **corpus format 2 → 4** (steer:pin in GOV-2,
author confidence in GOV-7), **index schema 3 → 6** (manifest `head_commit` in RCL-6, then the
two GOV bumps in lockstep), and the gitignored capture queue's own seed schema 1 → 2 (GRW-1/4 —
not a corpus artifact).

**First tagged release since v0.7.0.** The five post-v0.7.0 enhancement tiers were each merged
to `main` as their own reviewed, CI-green PR and are released together here; per-tier detail
lives in `ROADMAP.enhancements.yaml` (every item now `status: done`) and the tier PRs.

The theme of the release: the corpus stops being something you maintain and starts maintaining
itself — recall gets precise, rules join the plane, governance gets legible, and capture,
graph, and staleness all close their loops with the human still holding every write gate.

### T1 — Positive context & dark signals (v1.1.0, PR #9)

- **SIG-1** — the first positive SessionStart producer: memories relevant to the uncommitted
  working-tree diff are surfaced because of WHAT YOU ARE DOING, not just what you typed.
- **SIG-2** — a "where you left off" resume card replayed from the episode buffer.
- **SIG-3** — silent recall abstentions become a recurring blind-spot backlog (doctor check +
  rare SessionStart nudge) instead of vanishing.
- **SIG-4** — KPI-2 finally measured: a PostToolUse read-signal ledger for injection precision.

### T2 — The rules bridge (v1.2.0, PR #10)

- **RUL-0** — the `.claude/rules` `paths:` scoping claim verified live before anything built on
  it (unscoped rules always-load; `paths:`-scoped rules lazy-inject on matching file reads).
- **RUL-1** — a loud rule↔memory conflict radar (governance cites what the corpus disputes).
- **RUL-2** — staleness over the rules plane itself (rules rot like memories do).
- **RUL-3** — write-time dedup against rules: link, don't copy.
- **RUL-4** — rules surfaced as an on-demand recall source (labelled `(rule)`, never duplicated).
- **RUL-5** — `hippo://floor` + rules MCP resources so subagents share the plane.

### T3 — Retrieval precision (v1.3.0, PR #11)

- **RCL-1** — per-query intent routing on the hot path (hot-path-safe, eval-gated).
- **RCL-2** — floor-dedup + within-session cooldown: injected tokens earn their place.
- **RCL-3** — terse-follow-up rescue rides the same session-scoped episode read.
- **RCL-4** — MMR intra-block diversity (applied after the knee — the ordering bug the tier's
  own hermetic fixtures caught).
- **RCL-6** — body-hit evidence snippets (index schema 3 → 4 for manifest `head_commit`).
- **RCL-5** — an off-hot-path cross-encoder rerank on the explicit surfaces only.

### T4 — A corpus you can govern (v1.4.0, PR #12)

- **GOV-1** — a drainable contradiction inbox + `/hippo:resolve` (verdicts: supersede, scope,
  merge, dismiss — the dismiss ledger is per-clone and refuses to run without a durable home).
- **GOV-2** — `steer: pin`, the first author control axis (corpus format 2 → 3; bounded ×1.2
  boost, closed enum, mute deliberately deferred to the salience keystone).
- **GOV-3** — consolidation proposals carry evidence: a `--check` baseline (HEAD at proposal
  time) and a fenced `Rationale:` in the written body.
- **GOV-4** — floor/corpus change governance: a per-clone watermark diff surfaces what changed
  underneath you, exactly once.
- **GOV-5** — `/hippo:why` glass-box: per-hit "won via <backend>", salience components, and an
  honesty-ordered abstention receipt (with the fused-vs-cosine scale premise correction).
- **GOV-7** — author confidence tier (`draft|verified|authoritative`; corpus format 3 → 4;
  display-only — pinned never to touch ranking).
- **GOV-6** — the doctor trust scorecard: one deterministic line aggregating contested pairs,
  rule conflicts, rot, blind spots, orphans, pins, drafts, and the floor delta.

### T5 — Knowledge that grows itself (v1.5.0, PR #13)

- **GRW-1** — capture quotes its evidence: bounded VERBATIM diff hunks in the SessionEnd seed
  (tracked + untracked, binary-stripped, line-boundary byte cap), secret-linted at capture and
  hard-gated again before any hunk lands in a memory body; plus a per-seed salience label that
  orders the pending queue and marks trivial sessions (label, never a gate). Seed schema 1 → 2.
- **GRW-2** — Hebbian co-recall: pairs that co-surface across ≥3 distinct sessions become
  per-item untyped `[[wikilink]]` proposals at consolidate (sparse maps stay empty by design).
- **GRW-3** — a merge tier for near-duplicate COMMITTED memories on the audit sweep, scored by
  the calibrated write-time dup mechanic in both directions (never recall's fused scores — the
  scale premise correction recorded in-file), with a per-item fold/rewrite/close recipe enforced
  structurally by archive's inbound guard.
- **GRW-8** — a contradiction-adjudication fork on that same sweep (merge / contradicts / link),
  with the mislabel guard pinned: a reworded duplicate is NOT a contradiction. Accepted edges
  drain through the GOV-1 inbox automatically.
- **GRW-4** — the WHY captured in-session: an agent-driven decisions ledger
  (`capture --add-decision`, PreCompact nudge with the session id baked in) folded into the
  seed — transcription of what the user confirmed, never synthesis.
- **GRW-5** — commit-precision re-verify: commits since the last session's episode watermark
  that touch cited files join the reconsolidation worklist (`[since-watermark]`), recalled
  recently or not — no `.git/hooks` surface added.
- **GRW-6** — squash-merge healing: when a merge is detectable AND staleness baselines actually
  broke, a producer names the broken memories and routes each to a confirmed per-item
  `graduate` rebaseline (the healer was always `reverify_file`; now the break gets an offer).
- **GRW-7** — supersession is an auditable boundary: demote `--superseded-by` stamps the
  loser's `invalid_after` at the SUCCESSOR's commit date (ledger records boundary + successor;
  no new field, no schema bump). `fix --superseded-by` now refuses — the old combination wrote
  an edge and stamped nothing, a silent half-supersede.

New skills since v0.7.0: `/hippo:resolve`, `/hippo:why` (pinned skill list now 10). MCP: 4
tools (+`why`), 3 resources (+`hippo://scorecard`). Suite: 1371 hermetic tests; eval gates
unchanged and green throughout (self 0.98 / hard 1.0 / mrr 0.92 / p95 <30ms on the golden
corpus).

## v0.7.0 — 2026-07-08 — "Team & fleet — memory that survives more than one human and one repo"

**re-bootstrap: no** — `plugin/requirements.txt` is unchanged; the code swap on update is
sufficient. No corpus format (still 2) or index schema (still 3) change this release: the
multi-corpus fusion is a purely in-memory merge at recall time, so no persisted manifest shape
changed and every golden/byte-identity pin holds.

New env vars: `HIPPO_USER_MEMORY_DIR` (TEA-1 user-tier location, default `~/.claude/hippo-memory`),
`HIPPO_LOCAL_MEMORY_DIR` (TEA-3 private-tier location, default `.claude/memory.local`), and
`HIPPO_USAGE_USER` (TEA-5 usage-summary identity override). New surfaces: `/hippo:new --tier
{project|user|private}`, `python -m memory.soak --record-usage`, a SessionStart `portable_floor`
producer, a new `scale` pytest marker, and a nightly CI lane. New pytest marker: `scale`.

The theme of the release: memory stops being trapped in one person's one clone. A person-scoped
lesson learned in project A is now known in project B; a team corpus carries no one's personal
policies; a private note is recallable locally yet invisible in git; usage signals say plainly
when they only speak for this clone; and there is finally a documented way to make a memory
truly forgotten. The sharpest invariant — a user/private-tier memory is recallable everywhere
yet its content NEVER enters a project's git — is adversarially pinned.

### Shipped this release

- **TEA-1** — Two-tier corpus: a machine-local **user tier** (`~/.claude/hippo-memory`,
  `HIPPO_USER_MEMORY_DIR`) holding person-scoped `user`/`feedback` memories, indexed and recalled
  ALONGSIDE the project corpus via true two-corpus fusion (a single in-memory `LoadedIndex`, so
  BM25/dense/RRF/floor/knee/graph all run once, unchanged), with each hit provenance-labelled
  (`corpus`/`root`) and the floor drawn from BOTH (recall-dedup union + a bounded SessionStart
  `portable_floor` producer, since the user tier has no native always-load channel). Machine-local
  only (OQ-5). Each tier keeps its OWN gitignored index — no merged manifest is ever written to
  disk — so **no user-tier content enters the project's git**; `/hippo:new --tier user` routes the
  file and its floor pointer to the user tier's own `MEMORY.md`. An adversarial test pins that a
  user-tier write leaves the project git tree pristine (`status`/`ls-files`/manifest all clean).
- **TEA-3** — Private memory tier (`.claude/memory.local/`): a gitignored in-repo sibling merged
  into the same recall (labelled `private memory`), created by init and self-ignoring (SEC-3 `*`
  `.gitignore`) so it is invisible in `git status` and uncommittable even without the patch, while
  staying fully recallable locally. Its index nests inside the tier (its plain sibling would
  collide with the project's). A teammate who lacks the dir degrades to silence, never an error.
- **TEA-5** — Usage signals honest about scope: every coldness surface (soak CLI, archive report,
  audit skill) now LABELS the signal clone-local vs cross-clone, so "never recalled in THIS clone"
  is never mistaken for team-wide dead weight. Opt-in committed per-user summaries
  (`.claude/memory/.usage/<user>.json`, written by `soak --record-usage`, no session ids) that
  `curation_report`/`soak_status` UNION before judging coldness. `provenance.current_user_slug`
  is the first identity derivation in shipped code.
- **SEC-4** — Documented purge procedure: a `plugin/memory/README.md` section (remove the file →
  `git filter-repo` history scrub → index rebuild → ledger clear → recall verification),
  contrasted with the reversible `/hippo:archive` and whole-project `/hippo:remove`. The pointer
  is single-sourced in `secrets.REMEDIATION`, so both the write-time warning and doctor's secret
  check name it.
- **PRF-3** — 500-memory scale lane: a deterministic generated ~500-memory BM25 corpus asserting
  recall latency (warm p95 < 300ms), bounded output with a 45-memory match set (≤ `DEFAULT_K`,
  ≤ 9000 chars), and build/refresh time budgets — each failure naming the budget it broke.
  `scale`-marked so it stays off the hermetic and per-PR dense lanes; a new nightly CI job
  (`schedule:` 07:00 UTC) runs it.

## v0.6.0 — 2026-07-07 — "The write path — capture up to the approval gate; memory reaches every agent"

**re-bootstrap: no** — `plugin/requirements.txt` is unchanged; the code swap on update is
sufficient. (`hypothesis` was added for QUA-9's fuzz tests, but as a CI/test-only install line,
NOT a runtime dependency — mirroring QUA-10's pytest-timeout.) No corpus format or index schema
change this release.

New env var: `HIPPO_PENDING_DIR` (CAP-2 override for the gitignored draft-capture queue,
`.claude/.memory-pending/`). New surfaces: two skills (`/hippo:recall`, `/hippo:consolidate`),
a stdio MCP server, and three capture hooks (`PreCompact`, `SessionEnd`, `SubagentStop`).

The theme of the release: durable facts stop dying with the session. Capture is now automated —
but only ever UP TO an explicit approval gate, never past it. Nothing a capture pass produces
can reach `.claude/memory/` without a per-item, agent-gated write; that boundary is structural
(the capture module has no corpus writer) and adversarially tested.

### Shipped this release

- **CAP-1** — a `PreCompact` hook nudges the model to persist durable facts via `/hippo:new`
  before compaction discards session detail. Prompt-level, no Python spawn, no corpus writes.
- **CAP-2** — the `SessionEnd` draft-capture pass finally consumes the soaking episode buffer:
  it snapshots a session's episode replay (queries + recalled names + HEAD watermark) plus
  `git diff` since that watermark into ONE seed in the gitignored `.claude/.memory-pending/`
  queue, for per-item approval next session. The approval gate is structural — `memory.capture`
  imports no corpus writer — and a SessionStart producer surfaces the queue so it never soaks
  silently.
- **CAP-3** — `new_memory --check`: a dry-run that scores a captured candidate against the
  corpus with LIF-2's near-duplicate machinery WITHOUT writing, so approving a duplicate routes
  to update/supersede instead of a new file.
- **CAP-4** — `/hippo:consolidate`, a sleep-time skill that drains the capture queue
  (check-first), works the reconsolidation worklist, and refreshes the graph in one deliberate
  turn — keeping the hook path pure retrieval.
- **INT-1** — `/hippo:recall`, the read-side verb: "what do you remember about X" / list by
  type, reusing the exact hook ranking and annotating each hit with type, staleness, and graph
  neighbors.
- **INT-2** — a dependency-free stdio MCP server (`recall` / `new_memory` / `traverse` tools)
  giving mid-turn and subagent memory access; the hook path never imports it and still works
  with it absent.
- **INT-3** — a `SubagentStop` capture path (subagent discoveries become capture candidates)
  plus the Task-prompt injection pattern for policy-critical delegations.
- **INT-4** — the native-memory coexistence contract: a doctor check for symlink-target drift +
  native-layout change, a compatibility doc (`plugin/memory/NATIVE_MEMORY.md`), and a README
  positioning section.
- **INT-5** — one Python launch per prompt (`memory.recall --stdin-json` reads the hook payload
  and emits the output JSON itself, replacing three spawns + jq), and a doctor p95 hot-path
  latency check over the ledger.
- **QUA-9** — property-based (Hypothesis) fuzzing over the parsing surfaces: `split_frontmatter`
  body-preservation, `backfill`/`set_invalid_after` never touching the body, `clean_query`
  totality + input-bounded output, and `tokenize`/`normalize_slug` totality over Unicode.
- **DOC-7** — release engineering: `plugin.json` / `marketplace.json` bumped to 0.6.0 and kept
  in lockstep by a version-sync test + a tag-time `release.yml`; a doctor installed-vs-
  bootstrapped version-delta check; and `RELEASING.md` formalizing the branch → per-item commits
  → CHANGELOG capstone → squash-merge → tag process this file's header used to defer.

## v0.5.0 — 2026-07-07 — "The graph earns its keep: typed relations and closed lifecycle loops"

### Format changes

This release introduces corpus format versioning (COR-7) and bumps it once:

- **Corpus format 1 → 2** (GRA-4) — additive: `supersedes:` / `contradicts:` /
  `refines:` typed relations may now appear in frontmatter alongside untyped
  `[[wikilinks]]`. Existing corpora keep working unchanged; `/hippo:doctor`
  reports the corpus's stamped format vs. what the plugin expects and names
  the exact next step (stamp the marker, no autonomous migration).
- **Index schema 2 → 3** (RET-5) — adds a `source_commit_time` field to each
  manifest entry. COR-7's enforcement means a schema mismatch now costs
  exactly one full rebuild instead of silently serving a stale shape; nothing
  the operator needs to do by hand.

New env vars: `HIPPO_DUP_THRESHOLD` (LIF-2 near-duplicate cosine/BM25
threshold override) and `HIPPO_SALIENCE` (RET-5 salience-fusion ranking
blend — **default off**; the eval numbers on this release's fixtures showed
zero regression but also zero measurable lift, so it ships opt-in rather than
on-by-default until a corpus with real usage/staleness signal can prove it).

### Shipped this release

- **COR-7** — enforces index schema versioning and adds corpus format
  versioning, with a doctor-driven migration surface for both.
- **GRA-4** — typed edges (`supersedes` / `contradicts` / `refines`): recall
  demotes and annotates superseded memories pre-cut, flags contradictions,
  and `lint_links` catches dangling typed targets.
- **GRA-5** — `archive_memory` refuses (without `--force`) when inbound
  links — untyped or typed — still point at the target, and reports the
  referrer list either way.
- **GRA-9** — the reconsolidation worklist grows a report-only 1-hop
  "linked" column so a stale memory's neighbors surface for review too.
- **LIF-1** — demote gets a terminal state: it now chains straight into
  soft-invalidation (no second manual command), and a snooze/ack primitive
  stops re-nagged items from re-appearing every session.
- **LIF-2** — write-time near-duplicate/conflict detection (warn-only):
  `write_memory` surfaces nearest-neighbor matches and the `/hippo:new`
  skill routes the add / update-existing / supersede / skip decision.
- **LIF-3** — citation rot (a renamed/deleted cited file silently dropping
  out of `cited_paths`) is now surfaced instead of vanishing unnoticed.
- **LIF-4** — usage aggregates now survive telemetry-ledger rotation, and
  `archive_candidates` finally enforces its own ≥5-session soak gate.
- **LIF-5** — a missing/renamed `MEMORY.md` floor section is repaired or
  loudly reported — never a silent no-op.
- **LIF-6** — staleness and reconsolidation SessionStart producers share one
  computed stale set, so no memory is reported twice.
- **RET-5** — salience fusion (recency/usage/staleness ranking priors),
  shipped behind `HIPPO_SALIENCE` (default off) per this release's honest
  eval numbers.
- **RET-6** — drifted injections carry a one-line verify-at-use banner;
  reverifying a memory clears it on the next SessionStart.
- **TEA-4** — floor pointers insert at a deterministic sorted position
  instead of always appending at the section tail, so concurrent teammate
  writes to the same floor section merge cleanly instead of colliding.
- **QUA-8** — the skills-contract suite now extracts and checks every fenced
  code block in every `SKILL.md` for real (compiles, resolves every
  `memory.*` reference and call signature against the live package).
- **QUA-10** — `pytest.ini` hardening: `slow` marker, `filterwarnings =
  error` with targeted ignores, a timeout default, and the suite's one
  permanent skip repointed at the shipped operator-pack assets (now a real
  packaging gate — the suite ends at 0 skipped).
- **DOC-6** — `CONVENTIONS.md` seeded into every corpus by `/hippo:init`,
  documenting the frontmatter schema, type taxonomy, floor rule, typed
  relations, and evidence-block convention as actually shipped.

## v0.4.0 — 2026-07-06 — "Recall precision: earn every injected token, in every language"

### Breaking

Every `MEMOBOT_*` environment variable is renamed to `HIPPO_*` (suffix
unchanged). This is a **clean break** — per the one-canonical-name invariant
there are NO alias shims and NO fallback reads of the old prefix. Any
`MEMOBOT_*` var still set in a shell profile, CI secret, or `.env` file is now
silently ignored by every module; `/hippo:doctor` gained a check that warns
(by name) when a stale `MEMOBOT_*` var is present in the environment, but it
will not repair anything for you — rename it yourself.

Rename table (old -> new, suffix identical in every case):

| Old (removed)                    | New (canonical)                |
|-----------------------------------|---------------------------------|
| `MEMOBOT_DISABLE_DENSE`           | `HIPPO_DISABLE_DENSE`           |
| `MEMOBOT_TRUST_ALL`               | `HIPPO_TRUST_ALL`               |
| `MEMOBOT_TELEMETRY_DIR`           | `HIPPO_TELEMETRY_DIR`           |
| `MEMOBOT_MEMORY_DIR`              | `HIPPO_MEMORY_DIR`              |
| `MEMOBOT_TRUST_FILE`              | `HIPPO_TRUST_FILE`              |
| `MEMOBOT_TELEMETRY_MAX_BYTES`     | `HIPPO_TELEMETRY_MAX_BYTES`     |
| `MEMOBOT_INDEX_DIR`               | `HIPPO_INDEX_DIR`               |
| `MEMOBOT_EMBED_MODEL`             | `HIPPO_EMBED_MODEL`             |
| `MEMOBOT_RECENT_DAYS`             | `HIPPO_RECENT_DAYS`             |
| `MEMOBOT_DENSE_TIMEOUT`           | `HIPPO_DENSE_TIMEOUT`           |
| `MEMOBOT_REFRESH_TIMEOUT`         | `HIPPO_REFRESH_TIMEOUT`         |
| `MEMOBOT_EMBED_CHUNK_SIZE`        | `HIPPO_EMBED_CHUNK_SIZE`        |
| `MEMOBOT_GRAPH_SEEDS`             | `HIPPO_GRAPH_SEEDS`             |
| `MEMOBOT_BODY_RRF_WEIGHT`         | `HIPPO_BODY_RRF_WEIGHT`         |
| `MEMOBOT_DENSE_FLOOR`             | `HIPPO_DENSE_FLOOR`             |
| `MEMOBOT_KNEE_RATIO`              | `HIPPO_KNEE_RATIO`              |

Unrelated vars are untouched: `FASTEMBED_CACHE_PATH`, `HF_HUB_OFFLINE`,
`TRANSFORMERS_OFFLINE`, `XDG_CACHE_HOME`, and every `CLAUDE_*` var belong to
other systems and keep their names. `plugin.json` / `marketplace.json`
version numbers are intentionally NOT bumped in this release — that sync is
DOC-7's job (v0.6.0).

### Shipped this release

- **RET-1** — relevance floor + knee cutoff, so a low-signal query surfaces
  nothing rather than padding out to a fixed count.
- **RET-2** — body-aware indexing; recall is no longer capped at the
  `description:` field's discipline.
- **RET-3** — Unicode-aware tokenization plus an opt-in `--multilingual`
  bootstrap preset for non-English corpora.
- **RET-4** — mines fence/traceback identifiers instead of stripping them.
- **RET-7** — records the serving backend and audits the eval-set generation
  phase.
- **GRA-1** — 1-hop neighbor expansion in recall: the graph's first
  load-bearing ranking read.
- **GRA-2** — stem-normalized `LinkGraph` identity plus `inbound()` /
  `isolates()` backlink primitives.
- **GRA-3** — bootstraps the link graph at write time.
- **GRA-6** — persists the resolved edge list in the index (`links.json`).
- **PRF-1** — persists BM25 statistics; stops rebuilding the scorer per query.
- **PRF-2** — promotes `cold_latency` from report-only to a gated check.
- **COR-8** — emits true fused scores and cross-checks index vs. query
  embedding model.
- **COR-9** — makes soft-alias collisions ambiguous instead of
  first-claimant-wins.
- **QUA-6** — pins gate constants and adds a golden-corpus dense benchmark.
- **QUA-7** — adds subprocess tests for the `bin/hippo` launcher.
- **DOC-8** — this rename, plus a doctor check for stale `MEMOBOT_*` vars.

## Earlier releases

Pre-v0.4.0 releases (v0.2.0 "Truthful snap-in", v0.3.0 "Any repo, any
machine") predate this file — see `ROADMAP.yaml`'s `release_train` section
and the corresponding merged PRs (#3, #4) for their shipped-item lists.
