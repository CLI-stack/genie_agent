---
name: session-diary
description: >
  Use when the user asks to "summarize this session", "update the diary",
  "write everything to the diary", or when token/context budget is almost
  exhausted and a /compact is imminent (proactively, before compacting, so
  nothing from this session is lost). Produces an exhaustive, path-complete
  diary entry covering every artifact, script, report, JIRA update, finding,
  and open item from the current session -- not a short recap. Trigger
  phrases: "summarize everything into our diary", "before we compact",
  "write to the diary", "don't forget what we did".
allowed-tools: Read, Write, Edit, Bash, Grep, Glob
---

# Session Diary Skill

## Trigger
`/session-diary` -- also invoke proactively (without being asked) whenever you
notice context is close to running out and a `/compact` is about to happen.
Losing session detail to compaction is the failure mode this skill exists to
prevent -- err on the side of writing the diary BEFORE compaction, not after.

## Why this exists

Standard end-of-turn summaries ("I updated X, created Y") are too short and
lossy. By the time a session has run many hours across dozens of scripts,
report files, and JIRA updates, a short recap is useless for picking the work
back up. This skill's output must be detailed enough that a future session --
with zero memory of this conversation -- can locate every artifact, understand
every decision, and know exactly what's still open, using nothing but the
diary entry and real filesystem paths.

## Hard requirements (non-negotiable)

1. **Every path is literal and resolved.** Never write `<tile>`, `<run_dir>`,
   `<ticket>`, or any other placeholder/template string. Use `realpath` or
   direct knowledge from the conversation to confirm the exact path before
   writing it down. This project's user has explicitly corrected this before
   ("i asked you the realpath of the file, the realpath") -- do not repeat
   that mistake.
2. **Paths are not enough -- record the actual knowledge, in full.** A path
   with no content is useless to a future session. For every artifact,
   finding, or decision, write down the real substance, not just a pointer:
   - Exact numbers (WNS/slack values, fanout counts, logic-level counts,
     line counts before/after, HTTP status codes, pass numbers) -- never
     round off or paraphrase a number you actually have.
   - The real register/cell/path/scenario names involved, verbatim (e.g.
     the actual Startpoint/Endpoint strings, the actual ticket IDs, the
     actual path group names) -- not "a few registers" or "some endpoints."
   - The reasoning chain for every root cause: what the symptom was, what
     was tried and ruled out, what the actual cause turned out to be, and
     why (quote the evidence -- a log line, a diagnostic query result, a
     diff -- that proves it, not just the conclusion).
   - The exact before/after of any fix (the literal old string and the
     literal new string), not "fixed the pattern."
   - Any corrections the user made to your approach mid-session, and what
     changed as a result -- these are often the most valuable thing to
     preserve, since they prevent repeating the same mistake next session.
   Treat the diary as the thing a future session reads INSTEAD of this
   conversation transcript -- if a detail would be needed to answer a
   follow-up question without re-deriving it from scratch, it belongs in
   the diary, written out, not referenced.
3. **Nothing gets skipped for brevity.** If 9 scripts were written this
   session, all 9 get listed with their full path and one-line purpose --
   not "several helper scripts were also created."
4. **Diary file, not memory.** This skill writes to the project diary
   directory (see Location below), NOT to the `~/.claude/.../memory/`
   auto-memory system. If something in the session is a durable,
   cross-session-reusable fact (a standing preference, a recurring gotcha),
   call that out separately at the end so the user can decide whether it
   also belongs in memory -- but the diary write itself is the primary
   deliverable of this skill.
5. **Always create a new file -- never append or overwrite.** Each
   `/session-diary` invocation produces its own standalone file, even if a
   diary file for today's date already exists. If one or more diary files
   already exist for today, check their filenames and pick a topic-slug that
   doesn't collide (and/or add a `_part2`/`_cont` style suffix if the session
   is a direct continuation of the same topic) so every invocation's output
   lands in its own distinct file. Never read-modify-write an existing diary
   file as part of this skill.

## Location convention

Diary files live at:
```
<TILES_DIR>/diary/YYYY-MM-DD_<short-topic-slug>_session.md
```
Where `<TILES_DIR>` is the `pd/tiles` directory of whichever GODAVARI_SYN
workspace the session was actually working in (e.g.
`/proj/rtg_oss_er_feint2/abinbaba/GODAVARI_SYN_N3P/main/pd/tiles`). Confirm
this path from the session's own file operations rather than assuming --
different sessions may be in different workspace checkouts.

`<short-topic-slug>` should be a 4-8 word kebab-case summary of the session's
dominant theme(s), matching the style of existing diary filenames in that
directory (check `ls <TILES_DIR>/diary/` for the existing naming convention
before picking a new one).

## What to gather before writing

Do NOT rely solely on your own recollection of the conversation -- cross-check
against the filesystem, since you may have created files the user never
explicitly asked you to summarize back to them mid-session. Run these checks:

1. **Scripts created/modified this session** -- search the scratch script
   directories for anything touched recently:
   ```bash
   find <TILES_DIR>/scratch/tcl <TILES_DIR>/scratch/py -newer <some-file-from-session-start> -type f
   ```
   If you don't have a reliable "session start" reference file, fall back to
   listing by mtime and using your own judgment/conversation memory to decide
   the cutoff, and cross-check the result against what you remember writing.
2. **Report/data artifacts produced** -- same approach under
   `<TILES_DIR>/scratch/data/` (HTML, xlsx, csv, json) and any `rpts/FxSynthesize/`
   output files generated by scripts this session (e.g. `*_GTECH.*.rpt`,
   `*.preopt_stpt_endpt.rpt`, `*_nov30_full_violations.xlsx`, diagnostic `.rpt` files).
3. **JIRA tickets touched** -- every ticket updated, with: ticket ID, what
   field changed (description, summary, attachment added), and a one-line
   reason. If you used the Jira REST API this session, you already have the
   exact list of tickets and HTTP statuses in the conversation -- use that,
   don't guess.
4. **Live fc_shell/TileBuilder session interactions** -- any diagnostic
   commands run interactively (not via a sourced script), their purpose, and
   what they revealed. These often don't leave a file artifact, so they're
   easy to lose -- write them down explicitly.
5. **Tune centre / production file edits** -- any changes to files under
   `tune_centre/` or a tile's own `tune/` directory, with before/after context
   and whether the change was synced to production run directories.
6. **Root causes and findings** -- for every bug/mystery investigated this
   session, state: the symptom, the root cause once found, and the fix (or
   "unresolved, needs X next" if not fixed).
7. **Open items for next session** -- anything explicitly deferred, anything
   still skipped/unresolved, anything the user said "no need" to for now but
   might revisit.

## Diary entry structure

Use numbered sections, one per major thread of work (mirror the style of
prior diary entries in the same directory -- read one as a template before
writing). Close with:
- A full **artifact manifest**: every script, report, and data file path
  touched this session, grouped by type, each with a one-line purpose.
- An **open items for next session** list.
- A pointer to any prior diary files this session built on (if continuing
  work from an earlier diary), so continuity is traceable across days.

## After writing

Tell the user the diary file's exact path and a one-sentence count summary
(e.g. "Diary written to .../2026-12-09_... .md -- covers 14 scripts, 9 JIRA
tickets, 6 report artifacts, 3 root-caused bugs, 2 open items."). Do not
paste the whole diary content back into the conversation -- the file is the
deliverable.
