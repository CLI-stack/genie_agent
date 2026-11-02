---
name: fc-overview-and-invocation
description: >
  Use when recalling Fusion Compiler (fc_shell) fundamentals: the RTL-to-GDSII flow
  philosophy, core terminology (NDM, CCD, PPA, DSO.ai/Streamlined AI-Driven
  Optimization), how to invoke fc_shell (batch/interactive, -file, -x, -help),
  application options vs variables, man pages, Tcl scripting, checkpoints, setup
  files, command logging, multicore/distributed processing, and license
  management commands. Reference extracted from the Synopsys Fusion Compiler
  User Guide Y-2026.03, Chapters 1-3. Trigger phrases: "how do I start fc_shell",
  "what is CCD", "what is NDM", "fc_shell checkpoints", "fc_shell license
  commands", "multithreading in Fusion Compiler", "what is the golden UPF flow".
allowed-tools: Read, Grep, Glob, Bash
---

# Fusion Compiler — Overview & Invocation Reference

This is a quick-recall cheat sheet for Fusion Compiler (`fc_shell`) concepts and command
syntax, extracted from the **Synopsys Fusion Compiler User Guide Y-2026.03**, covering
Chapter 1 (Getting Started With Fusion Compiler), Chapter 2 (Working With the Fusion
Compiler Tool), and Chapter 3 (Tool Invocation and License Management). It is a reference
skill, not a workflow-automation skill — use it to recall concepts/syntax without
re-reading the full user guide.

## Core Concepts

Traditional digital implementation ran logic synthesis, floorplanning, placement, CTS,
routing, and signoff as loosely-connected tools passing data forward with limited
feedback — causing late discovery of timing/power issues, repeated iterations, and poor
correlation between early estimates and final silicon. **Fusion Compiler treats RTL to
GDSII as a single, unified optimization problem** rather than a chain of isolated steps:
all major stages (logic synthesis, physical synthesis, placement, clocking, routing, chip
finishing) operate in one tool/environment on a single shared data model (NDM), so every
optimization decision is made with full logical + physical + timing + power context.

The RTL-to-GDSII walkthrough (each stage builds on the prior one): Preparing Design Inputs
(RTL, `.lib`/`.db`, `.tf`, TLU+, NDM physical libs, SDC, UPF) → Reading and Elaborating RTL
(hierarchy resolution, parameter/generate resolution) → Applying Timing and Power
Constraints (SDC for STA, UPF for power intent/cell insertion) → Floorplanning (core
size/shape, macro placement, voltage areas, I/O pins, blockages, PG network) → Logical and
Physical Synthesis (`compile_fusion` — logic mapping + physical placement together) →
Clock Tree Synthesis and GR-Based Optimization (`clock_opt`, CCD, useful skew) → Routing
and Post-Route Optimization (`route_auto`/Zroute, `route_opt`, `hyper_route_opt`) → Chip
Finishing and GDSII Stream-Out (filler/tap cells, metal fill, final DRC, GDSII) →
Verification and Pre-Foundry Stages (DRC, LVS, parasitic extraction + signoff STA, IR/EM
signoff, DFT/ATPG readiness, functional equivalence checking, metal fill/density/antenna
checks, tapeout package).

Key terminology:
- **PPA (Performance, Power, Area)** — a three-way tradeoff; you cannot maximize all three simultaneously.
- **NDM** — Fusion Compiler's single data model unifying logical, physical, timing, and power info across all steps; supports ultra-large designs with a small memory footprint.
- **Unified Shell and Engines** — compile (logic+physical), place, CTS, route, and signoff-quality analysis are interleaved/concurrent (e.g. floorplanning inside synthesis, preroute before synthesis, early CTS).
- **CCD (Concurrent Clock and Data Optimization)** — optimizes clock paths and data paths together (rather than building clocks then fixing violations later), using techniques such as useful skew to intentionally adjust clock arrival times.
- **AI-Driven Flow (DSO.ai / Streamlined AI-Driven Optimization)** — within-tool intelligence that explores flow options/parameter permutations to accelerate convergence, efficient even with limited compute (1-5 hosts). Runs in **slices** (a stage of the flow, e.g. compile/place/clock/route); within a slice, work is divided into **waves** (iterations of parallel runs), each analyzed before the next wave launches.
- **Golden UPF flow** — maintains the original UPF file unchanged throughout the flow; FC writes power-intent changes into a separate supplemental UPF file instead of rewriting the golden file.
- **Multiple patterning** — at 20nm and below, a layout mask is decomposed into 2+ masks (uncolored vs precolored flows; mask constraints apply only to the precolored flow).

## Tool Invocation

Fusion Compiler runs in the X Window environment on Linux, with both a CLI (`fc_shell`,
always available) and a GUI; you can open/close the GUI during a CLI session. The command
language is Tcl-based.

### Starting / exiting fc_shell

```
% fc_shell
```

Startup sequence: (1) creates a command log file, (2) reads and executes the setup files,
(3) executes any script/command given via `-file`/`-x`, (4) displays the `fc_shell>`
prompt.

To exit: use the `exit` or `quit` command. Note: exiting from the command line does **not**
save open blocks.

### Batch vs interactive

- **Batch**: pass `-file script_file_name` on the `fc_shell` command line to run a script non-interactively.
- **Interactive**: enter commands one at a time at the `fc_shell>` prompt (or the GUI console command line). Tab-completion is supported; press Tab after enough characters for a unique match.

### Key invocation options

| Option | Purpose |
|---|---|
| `-file script_file_name` | Execute a script file at startup |
| `-x command` | Execute a command at startup |
| `-output_log_file file_name` | Create a log file of the session |
| `-help` | Display available options without starting the shell |

### Interrupting commands

`Ctrl+C` interrupts/terminates command processing (tool stays in `fc_shell`). If a script
is running and you interrupt it, the tool stops processing that script — no further
commands from it run. Pressing `Ctrl+C` three times before a command responds causes
`fc_shell` to exit with: `Information: Process terminated by interrupt.` Some commands
cannot be interrupted; you must kill `fc_shell` at the system level (no data saved).

### License management (Chapter 3)

The tool requires licenses for operation. License commands:

| Command | Purpose |
|---|---|
| `check_license` | Checks the availability of a specified license feature |
| `get_license` | Checks out a license for a specified feature (supports `-quantity`) |
| `list_licenses` | Displays a list of currently checked-out licenses |
| `remove_license` | Removes a license of the specified feature |
| `remove_licenses` | Removes licenses of a specified feature, with `-keep` to retain a specific number |

Multicore note: when using multicore processing, you need **one FC license per 16 parallel
tasks** (e.g. 17 parallel tasks requires 2 licenses).

## Key Commands Reference

### Help / documentation

| Command (exact syntax) | Description |
|---|---|
| `fc_shell> help report_timing` | Brief description of a command (example: `report_timing`) |
| `report_timing -help` | List the options supported by a command |
| `fc_shell> man report_timing` | Man page for a command |
| `fc_shell> man timer_options` | Man page summarizing all application options for a category (e.g. `timer`) |
| `fc_shell> man route.common_options` | Man page summarizing options for a subcategory (e.g. `route.common`) |
| `fc_shell> man report_timing_options` | Man page summarizing all application options for a specific command |

### Application options and variables

| Command (exact syntax) | Description |
|---|---|
| `fc_shell> get_app_options` | List all available application options |
| `fc_shell> get_app_options timer.*` | List application options matching a pattern (e.g. all `timer` options) |
| `report_app_options` | Generate a report of application options |
| `fc_shell> printvar *` | List all Tcl variables defined in the current session |
| `fc_shell> printvar search_path` | Print the value of a specific variable (e.g. `search_path`) |

Application option naming: `category[.subcategory].option_name`. Options are either
**block-scoped** (saved in the design library, persistent across sessions) or
**global-scoped** (apply to all blocks, current session only — not saved; add to
`.synopsys_fc.setup` to persist).

### Golden UPF flow

| Command (exact syntax) | Description |
|---|---|
| `fc_shell> set_app_options -as_user_default \`<br>`    -list {mv.upf.enable_golden_upf true}` | Enable the golden UPF flow before loading UPF |
| `load_upf -supplemental` | Load supplemental UPF files under the golden UPF flow |

### Tcl scripting

| Command (exact syntax) | Description |
|---|---|
| `source` | Run a Tcl script from the `fc_shell` command line |
| `# This is a comment` | Tcl comment syntax in script files |
| `sh_continue_on_error` (set to `true`) | Variable to tolerate errors and continue script execution past `TCL_ERROR` |

Running a script: use `-file` at startup, `source` at the prompt, or **File > Execute
Script** in the GUI. By default an error raises `TCL_ERROR` and stops the script; wrap
risky commands in Tcl `catch`, or set `sh_continue_on_error true`.

### Checkpoints

| Command (exact syntax) | Description |
|---|---|
| `eval_checkpoint remove_buffers { remove_buffer_trees -all }` | Define a checkpoint wrapping a code block |
| `create_checkpoint_report timing { ... }` | Define a checkpoint report (Tcl body runs at the checkpoint) |
| `create_checkpoint_action gropto { set_app_options -name place_opt.initial_drc.global_route_based -value true }` | Define a checkpoint action |
| `associate_checkpoint_report -enable timing -after { place_opt_to_initial_opto place_opt_to_final_opto }` | Run a report after named checkpoints |
| `associate_checkpoint_report -enable app_options -before *` | Run a report before all checkpoints (wildcard) |
| `associate_checkpoint_report -enable app_options -before remove_buffers place_opt*` | Run before a named checkpoint plus a wildcard-matched set |
| `associate_checkpoint_action -enable gropto -before place_opt_to_initial_drc` | Run an action before a checkpoint |
| `associate_checkpoint_action -enable placer_high_effort_cong -replace incr_placement` | Run an action instead of the checkpoint's code block |
| `fc_shell> get_checkpoint_data -list_names` | List all checkpoints executed in the current session |
| `fc_shell> get_checkpoint_data -name place_opt_to_initial_drc` | Detailed info (memory, timing, associated reports/actions) for one checkpoint, returned as a Tcl dictionary |
| `fc_shell> get_checkpoint_data -list_reports` / `-list_actions` | List all defined checkpoint reports / actions |
| `fc_shell> get_checkpoint_data -report app_options` / `-action gropto` | Contents + associations of a specific report/action |
| `fc_shell> reset_checkpoints` | Clear full checkpoint history (saves a timestamped copy first) |
| `fc_shell> reset_checkpoints -from incr_placement` | Clear checkpoint history from a named checkpoint onward |
| `get_current_checkpoint -name` / `-position` / `-script` | Inside a report/action body: get the triggering checkpoint's name, before/after position, or the original enwrapped command (for `-replace` actions) |

Checkpoint behavior execution order when multiple are attached to one checkpoint: reports
before → actions before → the checkpointed code (or its `-replace` action) → actions
after → reports after. Checkpoint history + written reports live in the `checkpoint/`
directory, with a `checkpoint_history.rpt` file.

Rules: do not nest checkpoints (the tool ignores nested ones, running only the outermost;
inner Tcl still executes as if no checkpoint existed). Duplicate checkpoint names get an
auto-appended numeric suffix (e.g. `placement` → `placement2`).

### Setup files and command log

| Item (exact syntax) | Description |
|---|---|
| `.synopsys_fc.setup` | Auto-executed setup file; read first from home directory, then from the project (cwd) directory |
| `sh_command_log_file` | Variable (set in `.synopsys_fc.setup` before startup) to rename the command log file |
| `fc_command.log` | Default command log file name, written to the directory `fc_shell` was invoked from; overwritten each session |

### Multicore / distributed / parallel execution

| Command (exact syntax) | Description |
|---|---|
| `fc_shell> set_host_options -max_cores 6` | Configure multithreading (max threads = available cores) |
| `fc_shell> set_host_options -name dp_config -submit_command [list qsub -P bnormal -cwd]` | Configure distributed processing with a custom job submission command |
| `report_host_options` | Report multithreaded/distributed processing settings |
| `remove_host_options -all` / `remove_host_options -name <name>` | Remove all, or a named, multicore configuration |
| `route.global.deterministic` (app option, set to `on`) | Enable deterministic multicore global routing |
| `place.legalize.enable_advanced_legalizer` (app option, `true`) | Enables advanced legalization, enabling `check_legality` multithreading |
| `fc_shell> run_block_script -host_options myhost -script block_synthesis.tcl -blocks $block_list -work_dir my_work_dir` | Run the same Tcl script across multiple blocks in parallel (distributed) |
| `-run_order top-down` / `-run_order bottom-up` (on `run_block_script`) | Control parent/child block processing order (default: bottom-up) |
| `fc_shell> redirect -bg -max_cores 3 -file bg_log.out {source bg_script.tcl}` | Run a command/script in the background (max 2 background jobs; more are queued) |
| `list_commands -bg` | List commands supported by `redirect -bg` |
| `report_background_jobs` / `report_background_jobs -reset` | Report background jobs (optionally omitting completed ones) |
| `fc_shell> parallel_execute { report_cmd1 log_file1 ... }` | Run checking/reporting commands in parallel in the foreground |
| `parallel_execute -list_allowed_commands` | List commands supported by `parallel_execute` |
| `redirect -bg -max_cores 3 -file bg_log.out { parallel_execute {...} }` | Run a `parallel_execute` block as a background job |

Commands that support multithreading via `set_host_options`: `place_opt`, `clock_opt`,
`check_legality` (with advanced legalizer enabled), `insert_via_ladders`, `route_auto`,
`route_global`, `route_track`, `route_detail`, `route_eco`, `route_opt`,
`signoff_check_drc`, `signoff_fix_drc`, `signoff_create_metal_fill`,
`signoff_fix_isolated_via`, `write_def`.

Commands that support distributed processing via `set_host_options`: `analyze_rail`,
`create_placement -floorplan`, `signoff_check_drc`, `signoff_fix_drc`,
`signoff_create_metal_fill`, `signoff_fix_isolated_via`.

## Gotchas / Notes

- **Routing determinism**: single-threaded routing is deterministic (same block → same result every time); multi-threaded routing is **not** deterministic because task division between threads varies. Global routing has a deterministic multicore mode via `route.global.deterministic = on`.
- **Overthreading hurts performance**: multithreaded commands will create and use the number of threads you specify even if it exceeds available cores — set `-max_cores` no higher than actual core count (CPUs × cores/CPU), or extra threads will compete for resources and slow things down.
- **License cost of multicore**: 1 FC license per 16 parallel tasks (e.g. 17 tasks needs 2 licenses) — plan license pool accordingly before scaling up `-max_cores`/distributed processes.
- **Background jobs are capped at 2**: `redirect -bg` queues anything beyond 2 concurrent background jobs; use `-max_cores` on `redirect` to control how many cores are reserved for them (this reduces what's available to the parent process).
- **Checkpoint nesting silently no-ops**: nesting `eval_checkpoint` blocks does not error, but only the outermost checkpoint is honored — don't rely on inner checkpoints firing.
- **Exiting without saving**: `exit`/`quit` from the CLI does not save open blocks — save explicitly first.
- **Command log is overwritten every session**: `fc_command.log` (or your `sh_command_log_file` override) gets clobbered each run; move/rename it if you want to keep history.
- **Setup file load order matters**: home-directory `.synopsys_fc.setup` loads before the project-directory one, so project-level settings can override home-level ones.
- **Mask constraints only apply to the precolored multiple-patterning flow** — not needed/used in the uncolored flow.
- **Checkpoints only change behavior once associated**: simply inserting `eval_checkpoint` around code does not alter the flow by itself — you must also define and associate a report/action via `create_checkpoint_report`/`create_checkpoint_action` + `associate_checkpoint_*`.
