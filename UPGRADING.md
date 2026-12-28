# Upgrading hippo

hippo upgrades are **forward-only** (marketplace = latest-only; see [STABILITY.md](STABILITY.md))
and, where your committed data is involved, **agent-gated and per-item** — hippo never rewrites your
corpus autonomously. `/hippo:doctor` detects when something is behind and names the exact next step.
There are three kinds of "upgrade", in increasing order of involvement.

## 1. Update the plugin (usually nothing else)

Update via the marketplace (`/plugin`). Most releases need nothing more. When a release changes the
Python dependencies, the CHANGELOG entry says **re-bootstrap: yes** — run `/hippo:bootstrap` again to
rebuild the venv. `/hippo:doctor`'s `plugin_version` / `bootstrap` checks flag a stale bootstrap.

### v1.50.2: the `high` daemon's crash loop, and a shipped memory the default branch deleted

**On `high`, restart every open session.** The shared daemon could not reach Metal's compiler and
was restarted without limit, so recall was served `lean` while the GPU reloaded the model over and
over. A session opened before the update keeps the old code and keeps that loop going. Afterwards:

- A `high/` index that a failed build emptied rebuilds in the background the first time a warm
  server runs on each project, at about a second per memory. Until then recall serves `lean`.
- `/hippo:doctor`'s retrieval-profile line says so if the model still cannot run, with the last
  error and when it is tried again.
- Once every old session is closed, old `*.log` files in `${CLAUDE_PLUGIN_DATA}/embedd/` can be
  deleted; one had grown to 197 MB.

**On any profile, nothing to run for the second fix.** On a corpus that saves to the outbox, a memory you shipped that a later
commit deleted on the default branch (a fold, a retire) now shows as `stale` in `hippo ship`'s
preview. Before this fix it showed as `new`, and `--yes` would have shipped it back. Clear each
one with `hippo ship --drop <name>`.

### v1.50.1: the shared daemon drops an idle model instead of exiting

**Nothing to run.** On `high`, restart open sessions. The daemon now stays while a session on
`high` is open, drops a model unused for 30 minutes and keeps listening, and leaves a minute after
the last session closes. **If you set `HIPPO_EMBED_DAEMON_IDLE_S`**, it now sets when a model is
dropped (default 1,800 s), not when the process exits. A corpus with `fold_digests` builds its
`high/` index faster, and old `sections.*` files under `high/` go at that index's next build.

### v1.50.0: on `high`, one copy of the models per machine

**Nothing to run.** On `high`, restart open sessions. The first warm prompt starts one background
process that holds the embedder (and the reranker, when it is used) for every session; until it
has loaded, prompts are served `lean`, as during any model load. It leaves by itself after 15
idle minutes and comes back on the next prompt. `/hippo:doctor`'s retrieval-profile line names it.

### v1.49.1: `high` is served on projects with an empty private tier

**Nothing to run.** On `high`, restart open sessions. Before this fix a project whose
`.claude/memory.local` holds no memory (the state `hippo init` leaves it in) was served `lean`
on every prompt, however long its `high/` index had been ready. `/hippo:doctor`'s
retrieval-profile line reads "serving high" once it works.

### v1.49.0: `high` embeds whole memories; the diversity re-cut is rescaled

**Nothing to run.** The index schema is unchanged (still 8) and no `lean` row is re-embedded.

- **On `lean` (every machine that set no profile):** the first session after the update
  rewrites the index manifest once, to add one key per memory, with every embedding row reused.
  Ranking changes slightly: the diversity re-cut no longer pushes right answers out of the top
  10 (see the CHANGELOG for the measurement). No setting restores the old order, which came
  from a scaling fault. `HIPPO_MMR_LAMBDA=1.0` turns the re-cut off.
- **On `high`:** the `high/` index rebuilds itself in the background the first time a warm
  server runs on each project, because its rows now embed whole memories. Until it finishes,
  recall serves `lean`, as during any catch-up. Expect about a second per memory (most of an
  hour for 1,000 memories) plus the body rows it reuses. One session builds a project's index
  at a time and the others wait for it; a session that ends mid-build loses at most 256 rows of
  work and the next one resumes. `/hippo:doctor`'s retrieval-profile line says "serving lean
  while the high index catches up" until it is done.
- **If you set `HIPPO_MMR_LAMBDA`:** the number now weighs a relevance score scaled from 0 to 1
  across the candidates, where it weighed a raw score near 0.02. The default is 0.4. A value you
  tuned against the old scale no longer means what it did; unset it unless you want the re-cut
  off (`1.0`).
- **If you run the 8B** (`HIPPO_HIGH_EMBED_MODEL=Qwen/Qwen3-Embedding-8B`): nothing changes for
  it. It keeps description rows and its calibration; only the 4B was re-measured.
- The MLX buffer cache cap from the unreleased fix (512 MB, `HIPPO_MLX_CACHE_MB`) ships in this
  release. A machine that left `high` because an index build exhausted its memory can go back.

### v1.48.0: retrieval profiles (opt-in)

**Nothing rebuilds.** The index schema is unchanged, and a machine that sets no profile is on
`lean`, as before.

- To see what your machine serves: `hippo setup --profile`.
- `high` is for an Apple Silicon Mac with memory to spare (the offer appears at 64 GiB). It
  needs the MLX extra, about 5 GB of weights, and warm recall; the four commands are in the
  README under "Retrieval profiles". It builds a second index beside the first and never
  rewrites the first, so `hippo setup --profile --off --yes` goes back with nothing to undo.
- If you set `HIPPO_HIGH_EMBED_DIM`, unset it: no truncated width is calibrated, and
  `/hippo:doctor` warns while one is set.

### v1.47.0: the floor diet can be reviewed as one list

**Nothing rebuilds.** The index schema is unchanged.

**Only a corpus that declares `"budgets": {"floor_bytes": N}` sees a change.** The verdict on
one line at a time still works as it did.

- A long diet no longer needs one yes per line. `hippo tend diet` prints every demotion as one
  list with a digest and demotes nothing; `hippo tend apply floor:diet --verdict demote
  --digest <digest>` then demotes exactly the lines it showed (`--except <name>,<name>` leaves
  some out). Each line is judged again at its turn, so the answer may name lines it skipped,
  and says what the diet proposes next. `hippo doctor` now starts the diet there.
- A line that points at more than one memory is never in that list: it takes its own
  `hippo tend apply floor:diet:<name> --verdict demote`, and its evidence names the other
  memories that leave the floor with it.
- To keep a line on the floor whatever its use: `hippo tend hold floor:diet:<name> --reason
  "<why>"`. From this release the diet proposes the next line in its place. If you held a diet
  line before and `hippo tend` then showed no floor item while the floor was over its target,
  it will show one now.

### v1.46.2: the floor diet waits for new memories and leaves room under the budget

**Nothing rebuilds.** The index schema is unchanged.

**Only a corpus that declares `"budgets": {"floor_bytes": N}` sees a change.**

- The diet now runs to a target under the budget: the budget less a sixteenth of it (7,680
  bytes for 8,192). A floor that an earlier diet left just under its budget is inside that
  room, so `hippo tend` proposes a few more demotions. That room is what lets the next save's
  floor pointer through `hippo ship --yes`. To choose the room yourself, add
  `"floor_headroom_bytes": N` beside `floor_bytes`; `0` stops the diet at the budget, as
  before.
- A floor item that says "wait: too new" names a memory younger than the window its use is
  counted over. Leave it; it is weighed with the rest once it is old enough.

### v1.46.1: two fixes; the conventions refresh follows your write path

**Nothing rebuilds.** The index schema is unchanged.

**If doctor reports a dream edge whose source memory is deleted**, run `hippo dream` once. The
pass retires that edge in `dream-ledger.jsonl` (one added line in a tracked file; commit it
the way you commit the corpus). Run from a linked worktree, the pass writes the main
checkout's ledger: a linked worktree's corpus is the main tree's.

**`hippo setup --conventions --yes` now lands where your saves land.** On a corpus whose
`write_path` is `outbox`, the refreshed `CONVENTIONS.md` goes to the outbox and the next
`hippo ship` carries it; nothing is moved by hand. From a linked worktree with a direct write
path, the worktree's own `.claude/memory/` is written. The command's last line names the
place.

### v1.46.0: a shorter hook block, and an opt-in for your own sessions' memory writes

**Nothing rebuilds.** The index schema is unchanged.

**The prompt hook's block is shorter.** Later rows' descriptions are cut at a word boundary
and the collapse lines name fewer memories; the rows served are the same. `hippo recall` and
the recall tool are unchanged. `HIPPO_HOOK_COMPACT=0` restores the longer block.

**A journal may appear without being named** on a corpus that declares `journals`, when it is
the best answer to the prompt. `HIPPO_JOURNAL_SIGNAL=0` turns that off.

**To stop withholding what your own sessions write**, add to `.claude/memory/hippo.json`:
`"consent": {"session_writes": true}`, then run `hippo trust policy --accept` on each machine.
From then on a memory file a session writes or edits with a file tool joins recall without a
review, when its bytes are exactly what the tool wrote and pass the secret and threat lints.
It does not grant what is already withheld: `hippo trust review` and `hippo trust grant` do
that, once. Doctor's new line says how many memories are withheld and by which route.

### v1.45.0: fewer rows per prompt, and nothing to re-index

**Nothing rebuilds.** The index schema is unchanged. Three derived files may appear beside the
index over the first few sessions; each is gitignored and rebuilt from the corpus.

**The prompt hook serves fewer memories.** A weak match gets at most five rows, each with
evidence of its own; a strong match still gets up to ten. `hippo recall` and the recall tool
still return the full ranking. `HIPPO_SIGNAL_COUNT=0` restores ten rows per prompt.
`/hippo:doctor`'s recall-lanes line reports the median once a few prompts have run.

**A floor of bare names is read again.** If your `MEMORY.md` lists memories as
`- name — text` without markdown links, earlier versions did not see those pointers: floor
memories were served again as ordinary rows, and the floor lints saw nothing. They are read now.
Expect the next SessionStart to report the floor's pointer set as grown, and tend to list any
bare pointer that sits outside the floor sections.

**`CONVENTIONS.md` has a version.** Doctor will say a copy seeded by an earlier release is
behind. `hippo setup --conventions` shows what would change; `--yes` replaces the copy and moves
any lines of your own into `CONVENTIONS.local.md`.

**Staleness reads cited paths from the index.** When the index's binding is current for a
memory, it is used in place of the frontmatter `cited_paths`. A path that only frontmatter
carries, and the body no longer names, stops arming that memory. `HIPPO_INDEX_BINDING=0` goes
back to frontmatter only. Nothing rewrites your memories.

**Three dream tiers are deprecated.** Reverse replay no longer runs in a discovery pass
(`HIPPO_DREAM_REVERSE_REPLAY=1` turns it back on). `--generate` and `--deparasite` still work
and print one line saying they are removed at v2.0.0.

**Opt-ins this release adds**, each a key in `.claude/memory/hippo.json` that is read directly
(no `hippo trust policy` step):
- `"ledgers"`: a committed mirror of your tracker, so a recall row that cites an issue id shows
  its status with the mirror's date. `hippo recall --for-issue <ID>` lists the memories citing
  an id.
- `"budgets": {"floor_bytes": N}`: tend then proposes floor demotions one at a time until the
  floor fits. The first `hippo tend` calls take about ten seconds each while the safety replay
  fills its cache.

Folded sections need no opt-in beyond the `fold_digests` a corpus already declares.

### v1.44.0: one re-index, lanes you opt into, and a ship verb

**The index rebuilds once.** The index schema moves from 7 to 8, so the first session after the
update re-embeds the corpus (section 2 below says what that costs). On a corpus of a thousand
memories, run `hippo build-index` once in a terminal instead of waiting a dozen SessionStarts
with BM25-only recall.

**Recall lanes act only where a corpus declares `journals`.** Add
`"journals": ["<filename glob>", ...]` to `.claude/memory/hippo.json` to keep those files out of
the prompt hook unless a prompt names one, and to give behavior memories first claim on the
hook's budget. `"journals": []` opts in with no journals. Nothing else changes for explicit
recall. No `hippo trust policy` step is needed for this key.

**The outbox can now be used end to end.** With `"write_path": "outbox"` accepted
(`hippo trust policy --accept`), saves and tend verdicts stay out of the working tree, and
`hippo ship` previews the batch; `hippo ship --yes` writes it as one commit on a new
`hippo/ship-<time>` branch. Push that branch and open the pull request yourself: hippo makes no
network call. After it merges and you pull, run `hippo ship --yes` once more to clear the
outbox.

**Hub damping changes ranking for everyone.** `HIPPO_HUB_DAMPING=0` restores the old behavior.

**Dream edges applied on a text mention alone.** `hippo dream --below-floor` lists them;
`hippo dream --undo-below-floor` reverts them in one step, after you have read the list.

### v1.43.0: a write gate, policy keys that ask once, and two commands that moved

**Restart open sessions.** The update adds a `PreToolUse` hook on file writes into the corpus. A
session started before the update keeps its old hook list until it restarts. The hook warns by
default and the write goes ahead.

**`write_path` and `gate` in `hippo.json` need one yes per machine.** These two keys change what
hippo does (where a save lands, whether a write can be refused), and `hippo.json` arrives by pull.
Declaring one does nothing on a machine until you run `hippo trust policy --accept` there; doctor
names a declared key that is waiting. Changing the value asks again. `budgets`, `floor_sections`,
`floor_lint` and `acknowledged_findings` are read directly.

**The outbox is a first slice.** With `write_path: outbox` accepted, saves stay out of the working
tree and recall still sees them. Tend verdicts still write to the working tree, and nothing ships
the outbox yet: until the release that adds `hippo ship`, landing a memory means moving its file
into the corpus dir, committing, and consenting it with `hippo trust review`. On a corpus several
checkouts write to, wait for that release.

**Doctor may warn about a stale floor sweep.** The floor-calibration line now warns when the
recorded sweep was taken at another corpus fingerprint or with another model.
`hippo eval --floor-sweep` refreshes it (it loads the embedding model: a few seconds).

**Two eval commands run from a checkout now.** They were evaluation tooling, not runtime:

| Before | Now |
|---|---|
| `hippo eval --calibrate` | from a checkout: `PYTHONPATH=plugin python -m bench.calibrate_thresholds --memory-dir DIR --hard-set PATH` |
| `hippo eval --ab HIPPO_DREAM` | from a checkout: `PYTHONPATH=plugin python -m bench.dream_eval` |

**A save refused for its floor line.** If your corpus declares `floor_lint.max_line`, a `user` or
`feedback` save with no `hook` is refused when its description would not fit that line. Pass
`--hook` (`hook` on the `new_memory` tool) with the short line you want in `MEMORY.md`.

### v1.42.7: a torn index heals itself

Two index builds running at once, for example SessionStart refreshes in several sessions on one
corpus, could leave the manifest of one build over the embeddings of the other. Recall then
scored memories against each other's vectors, and the tend queue could pair unrelated memories as
duplicates at similarity 1.00. v1.42.7 writes each build's embeddings to their own file and
records that file in the manifest, so it cannot happen again.

**An index torn before this release.** The first session on v1.42.7 checks it. If it is torn,
recall uses BM25 while each SessionStart re-embeds what its time budget allows; a large corpus
takes a few sessions. `hippo build-index` in a terminal re-embeds it in one pass.
`/hippo:doctor`'s `index_corruption` line fails while an index is torn.

**Sessions still on an older plugin** fall back to BM25 for dense recall once a v1.42.7 build has
run. Restart them to pick up the update.

### v1.42.6: purged memories in the backups, and the worktree copies

**If you purged a memory while backups existed.** A pre-migration backup is a full copy of the
corpus. Before v1.42.6 the purge procedure (*Purging a memory* in `plugin/memory/README.md`)
did not cover the backups, so a memory purged by it, a leaked secret included, is still in every
backup taken before the purge. Run the procedure's step 5 for that memory: a `find` lists every
copy, then delete `<name>.md` and its `MEMORY.md` pointer line from each backup, or delete a
spent backup outright.

**doctor's `snapshots` line is longer.** It counts the backups in `.hippo/snapshots/` even when
some are still in `.claude/`, and it counts the copies of old `.claude/` backups that
desktop-app worktrees carry, with a `find` that lists them. It does not delete them or warn about
them. When it names a backup that exists only in worktrees, move that copy into
`.hippo/snapshots/` before you retire those worktrees, or it goes with them.

### v1.42.5: backups move into `.hippo/snapshots/`

v1.42.3 put pre-migration backups in `.hippo-snapshots/` at the project root, and v1.42.4 put
the index, telemetry and pending queue in `.hippo/`. New backups now go to `.hippo/snapshots/`,
so a project has one hippo dir. Where the v1.42.3 notes below say `.hippo-snapshots/`, read
`.hippo/snapshots/`.

**Nothing to do in most projects.** Only a project where you took a snapshot on v1.42.3 or
v1.42.4 has a `.hippo-snapshots/`. hippo leaves it where it is: a backup is the only undo a
gitignored corpus has, and that dir is outside `.claude/`, so worktrees do not carry it.
`/hippo:doctor`'s `snapshots` line names it and prints a command that moves it. When
`.hippo/snapshots/` does not exist yet, that is one rename. Otherwise it moves each backup the
new dir lacks, then deletes the old dir once only its `.gitignore` is left. A backup with the
same name in both stays in the old dir: compare the two, then delete one.

**Backups still in `.claude/`.** The same line now prints the command that moves
`.claude/memory.pre-cite*/` into `.hippo/snapshots/`. It creates the dir with its `*`
`.gitignore` first. Before, the line said to move them into a dir that usually did not exist.

**`/hippo:remove` keeps the backups.** It deletes `.hippo/index`, `.hippo/telemetry` and
`.hippo/pending` by name and lists each backup with its size, for you to delete yourself.

### v1.42.4: the index, telemetry and pending queue move out of `.claude/`

hippo kept three derived, gitignored dirs beside the corpus: `.claude/.memory-index`,
`.claude/.memory-telemetry` and `.claude/.memory-pending`. The Claude desktop app copies a
checkout's whole `.claude/` directory, ignored files included, into every worktree it creates,
so each worktree carried all three, about 39 MB on a large corpus. Since v1.34.0 a worktree
session reads the main checkout's dirs, so nothing ever read those copies. The dirs now live in
`.hippo/` at the project root: `.hippo/index`, `.hippo/telemetry`, `.hippo/pending`. `.hippo/`
ignores itself, and `/hippo:setup` adds `.hippo/` to `.gitignore`.

**Nothing to do in most projects.** The first session on v1.42.4 moves the three dirs with one
rename each; until then hippo reads them where they are. Sessions that were already open keep
running the hippo they started with and keep writing the old paths. Each new session moves
whatever they wrote: ledger lines are appended, new seeds and files are moved, and the old index
is dropped (it is rebuilt from the corpus). An entry the new dir already has is never
overwritten; `/hippo:doctor`'s `derived dirs:` line names it, and you compare and delete.

**If you installed a scheduled `hippo sleep`:** its command ends in
`>> <repo>/.claude/.memory-telemetry/sleep.log`, and the shell needs that dir to exist. When the
moved dir held a `sleep.log`, hippo leaves `.claude/.memory-telemetry/` behind as an empty stub
with a `MOVED` note, and folds the log into `.hippo/telemetry/sleep.log` at each session start.
Reinstall the schedule from `hippo sleep --print-schedule` (it now logs to `.hippo/telemetry/`),
then delete the stub. If you delete the stub first, `hippo census` and doctor's machine-state
line report the schedule as `stale-path`.

**Reclaiming the copies existing worktrees carry.** Worktrees made before the move still hold
their own `.claude/.memory-*` copies. Run `/hippo:doctor` in the main checkout: its `derived dirs:`
line totals them and prints a `find <repo>/.claude/worktrees -mindepth 3 -maxdepth 3 -type d
-path '*/.claude/.memory-*' -exec rm -rf {} +` that deletes those dirs and nothing else. On the
repo that filled the disk, that was 50 worktrees and 1.66 GB. To go one directory at a time
instead, `hippo setup --worktree-copies` lists them and `hippo setup --worktree-copies --remove
<dir> --yes` removes the one you name.

`HIPPO_INDEX_DIR`, `HIPPO_TELEMETRY_DIR` and `HIPPO_PENDING_DIR` still override each location,
and hippo leaves an overridden dir where it is. A corpus that is not `<project>/.claude/memory`
(a `HIPPO_MEMORY_DIR` elsewhere, the user tier in `~/.claude/hippo-memory`) keeps its dirs beside
itself, as before.

### v1.42.3: pre-migration backups move out of `.claude/`

`hippo provenance --snapshot <label>` and the `tend` / `rederive` snapshot action used to copy the
corpus to `.claude/memory.pre-cite2-<label>/`. The Claude desktop app copies a checkout's whole
`.claude/` directory, ignored files included, into every worktree it creates, so each backup
rode into every later worktree. A new copy now goes to `.hippo-snapshots/` at the project root,
which ignores itself. A corpus that is committed and clean gets no copy: the result names the
commit that `git checkout` restores.

Backups already in `.claude/` stay where they are. `/hippo:doctor` names them on its
`snapshots` line, with their size:

- **spent** (a warning): the citation derivation is stamped and the re-derivation worklist is
  empty. Delete them, or move them into `.hippo-snapshots/` if you want to keep them.
- **kept**: the migration is unfinished, so they are still your undo. Move them into
  `.hippo-snapshots/` to keep them without new worktrees carrying them.

If you restore from one of the old backups, leave out the `.gitignore` inside it. It holds `*`,
and in the corpus it would hide every memory from git. (New copies carry no marker of their own.)
Worktrees made before you move them still hold their own copies. Those go away with the
worktree.

### v1.42.1: nested repos and submodules stop seeing the parent's corpus

A session started at the top of a git repo that sits inside another one (a nested checkout or a
git submodule) used to climb into the parent's `.claude/memory/` when it had none of its own. The
MCP tools and the CLI then read and wrote the parent's corpus against the nested repo's files,
while the hooks did nothing. Corpus resolution now stops at the session's own git toplevel, so a
nested repo has no corpus until it gets one. Subdirectory launches inside one repo, and linked
worktrees, resolve as before.

SessionStart and `/hippo:doctor` name the parent in one line: *this repo has no corpus of its own;
\<parent\> has one — init here, or pin HIPPO_CORPUS_ROOT to share it*. Pick one:

- **Its own corpus:** run `/hippo:setup` in the nested repo.
- **The parent's, on purpose:** set `HIPPO_CORPUS_ROOT` to the parent's directory for sessions
  in the nested repo. The hooks, the MCP tools and the CLI then all use the parent's corpus, and
  citations and trust are checked against the parent's repo.

### v1.42.0: new MCP tool names (the old ones work until v2.0)

v1.42.0 adds the v2 MCP toolset: `recall`, `new_memory`, `inspect`, `tend`, `doctor`, `setup`,
`trust`, `share`, `dream` and `review`. Every other tool name keeps working through v1.43 and is
removed in v2.0. Each still appears in the tool list with a description that names its
replacement, and each call's result carries a one-line notice. If a permission rule in your
settings names one of the old tools, add the new id beside it; `/hippo:doctor` lists any it
finds (it never edits your settings).

| Old permission id | New permission id | Call it with |
|---|---|---|
| `mcp__plugin_hippo_hippo__traverse` | `mcp__plugin_hippo_hippo__inspect` | action='traverse' |
| `mcp__plugin_hippo_hippo__why` | `mcp__plugin_hippo_hippo__inspect` | action='why' |
| `mcp__plugin_hippo_hippo__decision_history` | `mcp__plugin_hippo_hippo__inspect` | action='history' |
| `mcp__plugin_hippo_hippo__blast_radius` | `mcp__plugin_hippo_hippo__inspect` | action='blast_radius' |
| `mcp__plugin_hippo_hippo__bootstrap` | `mcp__plugin_hippo_hippo__setup` | action='bootstrap' |
| `mcp__plugin_hippo_hippo__init` | `mcp__plugin_hippo_hippo__setup` | action='init' |
| `mcp__plugin_hippo_hippo__build_index` | `mcp__plugin_hippo_hippo__setup` | action='build_index' |
| `mcp__plugin_hippo_hippo__trust_corpus` | `mcp__plugin_hippo_hippo__trust` | action='review', then 'grant' |
| `mcp__plugin_hippo_hippo__untrust` | `mcp__plugin_hippo_hippo__trust` | action='revoke' |
| `mcp__plugin_hippo_hippo__secrets_scan` | `mcp__plugin_hippo_hippo__doctor` | action='secrets_scan' |
| `mcp__plugin_hippo_hippo__audit` | `mcp__plugin_hippo_hippo__doctor` | action='audit' |
| `mcp__plugin_hippo_hippo__capture` | `mcp__plugin_hippo_hippo__tend` | kind='capture' (add_decision is action='add_decision') |
| `mcp__plugin_hippo_hippo__reconsolidate` | `mcp__plugin_hippo_hippo__tend` | kind='reverify' |
| `mcp__plugin_hippo_hippo__resolve` | `mcp__plugin_hippo_hippo__tend` | kind='contradiction' |
| `mcp__plugin_hippo_hippo__rederive` | `mcp__plugin_hippo_hippo__tend` | kind='derivation' (snapshot is action='snapshot') |
| `mcp__plugin_hippo_hippo__heal_baselines` | `mcp__plugin_hippo_hippo__tend` | kind='baseline' |
| `mcp__plugin_hippo_hippo__co_recall_proposals` | `mcp__plugin_hippo_hippo__tend` | action='link_proposals' |
| `mcp__plugin_hippo_hippo__abstention_fixtures` | `mcp__plugin_hippo_hippo__tend` | action='fixtures' |
| `mcp__plugin_hippo_hippo__interview` | `mcp__plugin_hippo_hippo__tend` | action='interview' |
| `mcp__plugin_hippo_hippo__pack_extract` | `mcp__plugin_hippo_hippo__share` | action='pack_extract' |
| `mcp__plugin_hippo_hippo__pack_install_plan` | `mcp__plugin_hippo_hippo__share` | action='pack_install_plan' |
| `mcp__plugin_hippo_hippo__pack_install_item` | `mcp__plugin_hippo_hippo__share` | action='pack_install_item' |
| `mcp__plugin_hippo_hippo__pack_update_plan` | `mcp__plugin_hippo_hippo__share` | action='pack_update_plan' |
| `mcp__plugin_hippo_hippo__pack_update_item` | `mcp__plugin_hippo_hippo__share` | action='pack_update_item' |

### Settings moved in v1.42

Nothing breaks: every old name keeps working through v1.43, and `/hippo:doctor` lists each one it
sees with its new spelling. Move them before v2.0, when the old names stop being read:

| Old | New |
|---|---|
| `HIPPO_DISABLE_DENSE`, `HIPPO_DISABLE_JIT`, `HIPPO_DISABLE_PRESENCE`, `HIPPO_DISABLE_FLOOR_NAG`, `HIPPO_DISABLE_ABSTAIN_GATE`, `HIPPO_DISABLE_TOUCH_FASTPATH` | one list: `HIPPO_DISABLE=dense,jit,presence,floor-nag,abstain-gate,touch-fastpath` (name only what you turn off) |
| `DREAM_CONTRA_MAX_PAIRS`, `DREAM_CONTRA_MIN_COFIRE` | `HIPPO_DREAM_CONTRA_MAX_PAIRS`, `HIPPO_DREAM_CONTRA_MIN_COFIRE` |
| `volatile_paths`, `floor_lint`, `fold_digests` in `.claude/memory/.format` | the same keys in `.claude/memory/hippo.json` (commit it; `corpus_format` and `cite_derivation` stay in `.format`) |
| `HIPPO_MUTE` as your only mute list | `"mute"` in `hippo.json` for the team; `HIPPO_MUTE` still overrides it |
| `~/.claude/hippo-llm.json` `capture_triage`, `dream_contradictions`, `model` | hippo's plugin options: LLM triage of captured sessions, LLM contradiction check in dream, LLM model |
| `~/.claude/hippo-llm.json` `api_key` | hippo's LLM API key option (masked, kept in your system keychain); then delete the key from the file |

Which value wins: an environment variable, then hippo's plugin option, then `hippo.json`, then the
old location. The plugin options reach hippo's hooks and its MCP server but not commands run in a
shell, so the dream contradiction check runs through hippo's MCP `dream` tool. A scheduled
`hippo sleep` (cron or launchd) never sees them either: if your schedule relies on
`hippo-llm.json` for the check, put `HIPPO_DREAM_CONTRADICTIONS=1` and `HIPPO_LLM_API_KEY` in the
scheduled command's environment before v2.0 (`hippo sleep --print-schedule` shows where). A run
that has the check on but sees no key says so in its report.

## 2. Rebuild a derived cache (automatic)

The recall index carries its own `schema_version` (currently 8), separate from your corpus format.
When the plugin's schema is newer than the persisted index, **every load path treats the stale index
as absent** and the next SessionStart refresh does one full rebuild — no action needed. The same is
true of the link cache, staleness cache, and telemetry ledgers: they are gitignored, rebuildable
artifacts. A `schema_version` bump is a re-index, never a corpus migration.

What a bump costs: the rebuild re-embeds every memory and body chunk, offline and in slices of
about 15 seconds per SessionStart, so a corpus of about a thousand memories takes a dozen or so
SessionStarts to come back to dense recall (a hundred-memory corpus, two to six). Until then the
prompt hook recalls with BM25 only, and a prompt that arrives before the first SessionStart
refresh builds that BM25 index inline once (one to three seconds). Nothing is lost and nothing
needs doing; `hippo build-index` rebuilds it in one go if you would rather wait once.

## 3. Migrate the corpus format (agent-gated, per-item)

This is the only upgrade that touches your **committed markdown**. The corpus format is stamped in
`.claude/memory/.format` (`{"corpus_format": N}`, currently **5**) and describes the on-disk
conventions your memory files follow. It is committed with the corpus (not a cache), and it only ever
increases. `read_corpus_format()` reads it (a corpus with no marker reads as format 1);
`write_corpus_format()` stamps it.

When you open an older corpus with a newer plugin, `/hippo:doctor` reports, for example:

```
⚠ corpus format is v2, this plugin writes v5 — the corpus needs a MIGRATION before newer-format
features work; hippo never migrates automatically — follow the doctor-driven path in
plugin/memory/README.md ('Corpus format versioning')
```

(That "Corpus format versioning" section in the engine reference is the canonical short form; this
file is its top-level, worked-example expansion of the same doctor-driven path.) hippo does **not**
migrate for you: a bulk autonomous rewrite of your memories would violate the
guiding invariant that corrective writes are per-item and agent-gated. Instead, the migration is a
deliberate pass you run (ask Claude to "migrate my hippo corpus to the current format") that follows
this pattern:

### Worked example — a format 2 → 3 migration (the template every migration follows)

Suppose format 3 moved a frontmatter field out of the top level and under `metadata:` (an
illustrative convention change — real bumps are itemized in the CHANGELOG). The migration is:

1. **Detect and scope.** Confirm the gap and list the files to touch:
   ```bash
   PYTHONPATH=plugin python3 -c "from memory.provenance import read_corpus_format; print(read_corpus_format('.claude/memory'))"
   ```
   This prints `2`. The files to migrate are every `*.md` under `.claude/memory/` (never `MEMORY.md`
   floor, never the gitignored caches).

2. **Edit each memory, one at a time, agent-gated.** For each file, the agent reads it, applies the
   convention change (here: move the field under `metadata:`), and leaves the body verbatim. This is
   an ordinary markdown edit — reviewable as a git diff, per item, never a blind sweep. Skip a file
   that already conforms; stop and ask if one is ambiguous.

3. **Verify before stamping.** Re-read the migrated files (or run `/hippo:doctor` /
   `/hippo:audit`) to confirm the corpus is internally consistent and nothing was dropped. The index
   will rebuild itself on the next refresh, so you don't hand-edit any cache.

4. **Stamp the new format — only after every file is migrated and verified:**
   ```bash
   PYTHONPATH=plugin python3 -c "from memory.provenance import write_corpus_format; write_corpus_format('.claude/memory', 3)"
   ```
   Then commit the whole migration (the memory edits **and** the bumped `.format` marker) as one
   reviewable commit. Because the corpus is markdown-in-git, the entire migration is a diff you can
   inspect, revert, or cherry-pick — there is no opaque migration step.

The key properties, true of every corpus migration: **doctor detects it, you drive it per item, the
body is preserved, and the `.format` stamp lands last** — so a half-finished migration never claims a
format it hasn't reached. Migrate straight to the current version (v5) by applying each intermediate
step's convention change in order, then stamping the final version once. (Every bump so far — v2
typed relations, v3 `steer`, v4 `confidence`, v5 `derives-from` — has been purely additive, so in
practice the migration is: review that no existing frontmatter already uses the new key, then stamp.)
