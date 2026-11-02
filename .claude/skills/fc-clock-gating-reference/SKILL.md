---
name: fc-clock-gating-reference
description: >
  Use when recalling Fusion Compiler (fc_shell) clock-gating commands, options,
  or concepts without re-reading the full User Guide. Covers clock-gating
  insertion rules, set_clock_gating_* / set_self_gating_* / set_fanin_sequential_*
  command syntax, clock-gate levels/stages, latency estimation, multibit register
  interaction, and clock gate reporting/efficiency commands. Trigger phrases:
  "clock gating command", "set_clock_gating_options syntax", "how does FC decide
  to gate a register", "clock gate enable condition", "multibit clock gating",
  "report_clock_gating", "self-gating options", "fanin sequential clock gating".
allowed-tools: Read, Grep, Glob
---

# Fusion Compiler Clock Gating Reference

Source: Synopsys **Fusion Compiler User Guide Y-2026.03**, Chapter 8 "Clock Gating"
(Introduction to Clock Gating -> Clock-Gating Prerequisite Conditions -> Setting Up
Clock Gating -> Clock Gating Flows -> Replacing Clock Gates -> Controlling
Clock-Gate Latencies -> Controlling the Number of Clock-Gate Levels -> Merging
Clock Gates -> Setting Clock Gating Transformations -> Setting Routing Rules for
Clock Gates -> Clock Gating and Multibit Registers -> Fanin-Based Sequential
Clock Gating -> Reporting Clock-Gating Results -> Reporting Clock-Gate Enable
Signals -> Clock Gate Efficiency Reporting -> Self-Gating Optimization ->
Special Naming and Querying for DFT Wrapper Clock Gates). This is a cheat
sheet, not a tutorial — use `report_clock_gating*` commands against a live
`fc_shell` session to see real design data.

## Clock Gating Concepts

- Clock gating targets **synchronous load-enable registers**: flip-flops sharing
  the same clock and synchronous control signals (load-enable, set, reset,
  toggle), implemented as a mux + feedback loop that reloads the same value
  when disabled. Clock gating removes the feedback mux and instead gates the
  clock net itself, cutting clock-net power and the mux/feedback logic.
- FC inserts **latch-based integrated clock-gating (ICG)** cells: an AND gate
  gates `CLK` into `ENCLK`, enabled by a latched version of `EN` (`ENL`). The
  latch exists purely to block glitches on `EN` from corrupting the register's
  clock pin while `CLK` is high.
- Generated clocks are treated the same as defined clocks for clock gating.
- **Tool-inserted clock-gate naming**: `clock_gate_<base-name>[_<index>]`. The
  base name is the most frequent instance name among the gated registers
  (no bus-bit index); an `_<index>` suffix (starting at 0) is added only to
  resolve name conflicts. Prefix is changed via
  `compile.clockgate.clock_gate_name_prefix` (default `clock_gate`).
- **Clock-gate level** = position relative to the clock *source* (fanin side):
  level 0 = clock source, level 1 = first clock gate downstream, level N =
  gate driven by a level N-1 gate.
- **Clock-gate stage** = position relative to the *registers* (fanout side):
  stage 0 = a register driven by a clock gate, stage 1 = a clock gate that
  only drives registers (directly or across buffers/inverters/hierarchy;
  also the default for clock gates whose stage can't be determined, e.g.
  unloaded gates), stage N = a gate driving at least one stage N-1 gate.
- Levels/stages are tracked separately for "all clock gates" and for
  "tool-inserted clock gates" only.
- Clock gates are inserted during `compile_fusion`; info is logged after the
  `initial_map` stage (insertion), `logic_opto`/`initial_opto` stages
  (restructuring), and `initial_opto` (self-gating, if enabled).

### Clock-Gating Prerequisite Conditions (when FC will gate a register)

FC inserts a clock gate only if **all** of the following hold:
1. **Enable condition** is true — the synchronous load-enable signal is *not*
   a constant (or reducible to constant) logic 1 or 0. This is checked first.
   The enable condition is a Boolean function over hierarchical ports,
   sequential output pins, and/or black-box output pins; it can come from a
   signal directly on the enable pin, or from the enable on a data
   input/output feedback loop.
2. **Setup condition** — the enable signal must be synchronous with the
   register's clock (except latch-based/integrated clock gating, where
   cross-domain insertion is allowed but *you* must guarantee the two clock
   domains are synchronous and that setup/hold at the clock-gating cell are
   met). Primary input ports with a `set_input_delay`-specified clock are
   treated as synchronous (setup condition true).
3. **Width condition** — register bank (or group with equivalent enables)
   must meet `-minimum_bitwidth` (default **3**), set via
   `set_clock_gating_options`. Checked only after 1 and 2 pass.

Post-compile status of these conditions per register bank is visible in the
`report_clock_gating` report.

## Key Commands Reference

| Command | Description |
|---|---|
| `set_clock_gate_style -test_point {none\|before\|after}` | Position of the test point relative to the ICG latch (default `before`). |
| `set_clock_gate_style -observation_output {true\|false}` | Require an ICG library cell with an observation output pin. |
| `set_clock_gate_style -target {pos_edge_flip_flop\|neg_edge_flip_flop}` | Target sequential-element edge type (default: both). |
| `set_clock_gate_style -objects objects` | Objects the style applies to. |
| `set_clock_gating_options -minimum_bitwidth N` | Min accumulated bits to gate (default 3). |
| `set_clock_gating_options -max_fanout N` | Max cells gated by one ICG (default infinite). |
| `set_clock_gating_options -objects objects` | Hierarchical instances / power domains / designs to apply options to. |
| `set_clock_gating_objects -include obj / -exclude obj` | Force-enable/disable clock gating on specific objects, e.g. `set_clock_gating_objects -exclude ADDER \ -include ADDER/out1_reg[*]`. |
| `set_clock_gating_objects -clear {objs}` | Remove include/exclude criteria. |
| `set_clock_gating_objects -force obj -enable_source {none\|enable_pin_only\|feedback_loop_only\|both\|prefer_enable_pin\|prefer_feedback_loop}` | Choose/force the enable-signal source (`both` is default); cannot combine `-enable_source` with `-clear`/`-reset`/`-exclude`. |
| `set_clock_gating_enable [-exclude objs] [-undo objs]` | Exclude specific signals from being used as a clock-gating enable (DC-compatible syntax). |
| `report_clock_gating_options [-nosplit] [-objects {...}]` | Report minimum bitwidth / max fanout settings per object; errors CGT-2500/CGT-2501 on non-hierarchical cells passed via `-objects`. |
| `set_lib_cell_purpose -include cts [get_lib_cells ...]` | Allow additional clock-gating library cell types for optimization (CTS purpose required for insertion). |
| `check_clock_gate_library_cell_availability` | Check whether ICG cells exist for the current style/operating conditions (useful in multivoltage designs). |
| `set_app_options -name compile.clockgate.insertion_strategy -value {0\|1\|2}` | 0=default heuristics; 1=prioritize large banks, regate/collapse/reuse for stronger enables; 2=trade off clock gating vs multibit banking for area/power. |
| `replace_clock_gates` | Replace technology-independent RTL clock-gate logic (AND/OR/NAND/NOR gates with 2 inputs/1 output) with library ICG cells before `compile_fusion`. New cells named `rep_clock_gate_+<instance_name>`. |
| `set_attribute [get_pins {inst/CK}] dont_estimate_clock_latency true` | Stop the tool from estimating latency for a specific clock-gate clock pin. |
| `set_app_options -name opt.clock_latency_estimation.estimate_smscts_subtrees -value true` | Estimate clock-gate latencies suited for structural multisource CTS subtrees. |
| `set_app_options -name compile.flow.trial_clock_tree -value false` | Disable trial clock tree synthesis (recommended off alongside latency estimation). |
| `set_app_options -name compile.flow.optimize_icgs -value false` | Disable clock-gate optimization. |
| `set_clock_latency ... {pin}` | Manually set clock network latency (highest precedence; not overwritten by estimation). |
| `set_clock_gate_latency -clock clocks -stage N -fanout_latency {{range lat} ...}` | Pre-insertion latency spec by clock domain, CG stage, and fanout range, e.g. `set_clock_gate_latency -stage 1 -fanout_latency {{1-5 0.5} {6-15 0.8} {16-inf 0.6}}`. Use `-stage 0 -fanout_latency {1-inf value}` for the gated-register absolute latency. |
| `apply_clock_gate_latency` | Manually (re)annotate latency values onto existing ICG cells after changing `set_clock_gate_latency` settings post-compile. |
| `reset_clock_gate_latency [clocks]` | Remove latency values set by `set_clock_gate_latency`/`apply_clock_gate_latency` (all clocks if none given). |
| `set_app_options -name opt.common.estimate_clock_gate_latency_with_skew_groups -value true` | Align ECGL (Estimated Clock Gate Latency) calc with skew groups. |
| `set_app_options -name cts.compile.enable_cell_relocation -value auto` | Preserve ICG placement relative to gated registers during CTS (improves latency-estimate accuracy). |
| `set_clock_gating_tree_options -max_total_levels N` | Max levels for *all* clock gates (int >= 1). |
| `set_clock_gating_tree_options -max_tool_inserted_levels N` | Max levels for *tool-inserted* clock gates only (int >= 1). |
| `set_clock_gating_tree_options -clocks {clks}` | Restrict level control to specific clock sources. |
| `set_clock_gating_tree_options -ungate_if_not_collapsible` | Remove (ungate) non-collapsible clock gates when a hard level limit forces collapsing; can increase area. |
| `set_clock_gate_transformations [get_cells ...] -expand_levels {true\|false}` | Enable/disable multilevel clock-gate expansion for specific gates. |
| `set_clock_gate_transformations objects bool -split_fanout false` | Prevent fanout splitting (incl. placement-aware CG splitting). |
| `set_clock_gate_transformations objects bool -merge_equivalents true` | Allow merging with an equivalent clock gate. |
| `set_clock_gate_transformations objects bool -collapse_levels false` | Prevent collapsing of redundant clock gates. |
| `set_clock_gate_transformations objects bool -ungate_fanout true` | Keep the clock gate's fanout ungated. |
| `set_clock_gate_transformations -reset` | Reset all clock-gate transformation settings for the design. |
| `set_app_options -name compile.clockgate.enable_activity_drivel_level_expansion -value false` | Disable SAIF-driven activity analysis for level-expansion decisions (default true; note: option name as printed in source guide). |
| `create_routing_rule ...` / `set_routing_rule ...` | Standard nondefault routing rules (cannot annotate tool-inserted-ICG output nets — they don't exist pre-`compile_fusion`). |
| `set_clock_gate_routing_rule -rule cg_rule ...` | Nondefault routing rule auto-applied to tool-inserted ICG output nets after `compile_fusion`. |
| `set_app_options -name compile.flow.enable_multibit -value true` | Enable multibit register mapping (higher precedence than clock gating). |
| `set_app_options -name compile.clockgate.fanin_sequential -value true` | Enable fanin-based sequential clock gating (default false; requires **FC-New-Tech-Power** license). |
| `set_fanin_sequential_clock_gating_options -minimum_bitwidth N -max_fanout N -objects {...}` | Min bitwidth (default 3) / max fanout (default unlimited) for fanin-based sequential CG. |
| `report_fanin_sequential_clock_gating_options` | List fanin-sequential CG option settings. |
| `set_fanin_sequential_clock_gating_objects -include/-exclude {...}` | Include/exclude registers, cells, power domains, modules from fanin-sequential CG insertion. |
| `report_fanin_sequential_clock_gating_objects` | List explicit fanin-sequential CG object settings. |
| `report_clock_gating` | Main results report: gated/ungated counts, levels, multibit composition, sequential-CG summary, self-gating summary. |
| `report_clock_gating -ungated` | Detail on *why* specific registers were not gated (incl. enable-exclusion and fanin-sequential reasons). |
| `report_clock_gating -gated` | Detail on gated registers. |
| `report_clock_gating_enable_condition [collection]` | Report a clock gate's enable signal as a Boolean function. |
| `report_clock_gating_efficiency [-by_register] [-by_clock_gate] [-bin_size N] [-type clock_gate\|self_gate\|fanin_seqcg] [-origin tool_inserted\|pre_existing] [-sortby name\|stage\|gating_efficiency]` | Toggle-rate-based clock-gating efficiency report. |
| `set_app_options -name compile.clockgate.self_gating -value true` | Enable self-gating optimization. |
| `read_saif in.saif` / `set_switching_activity ...` | Supply switching activity needed by self-gating (and activity-driven level expansion). |
| `set_self_gating_options -min_bitwidth N -max_bitwidth N -interaction_with_clock_gating {none\|insert\|collapse} -objects {...} -tree_type {xor\|nand\|or\|auto}` | Self-gating bank size (default min 4 / max 8), interaction with existing ICGs (default `insert`), comparator tree logic type (default `auto`). |
| `report_self_gating_options` | Report self-gating option settings. |
| `set_self_gating_objects -force/-exclude/-include/-clear/-reset obj -tree_type {xor\|or\|nand\|auto}` | Override default self-gating object selection (default tree type `xor`; `-tree_type auto` needs `-include` or `-force`). |
| `report_self_gating_objects` | Report self-gating object settings. |
| `set_global_self_gating_options -slack_tolerance F -congestion {true\|false} -reset` | Global self-gating tuning: slack-impact aggressiveness (-1.0 aggressive .. 1.0 conservative) and congestion-aware bank discarding (disabled by default). |
| `report_global_self_gating_options` | Report global self-gating settings. |
| `get_clock_gates -clock CLK -type self-gate` | Query clock-gating/self-gating cell collections. |
| `get_clock_gates -gating_wrapper_cells_only [-origin tool_inserted\|pre_existing]` | Return clock gates that drive only DFT wrapper cells (prefixed `dft_wrapper_`). |
| `set_app_options -name compile.clockgate.enable_dft_wrapper_cell_support -value true` | Required to enable DFT-wrapper clock-gate naming/querying support. |
| `set_app_options -name compile.clockgate.substring_list_for_dft_wrapper_dont_rename_icgs -value {str1 str2}` | Prevent renaming of matching pre-existing ICGs that drive wrapper cells only (does not affect `-gating_wrapper_cells_only` query results). |
| `set_clock_gating_check` | Override library-specified setup/hold values used for clock-gating checks (used before `compile_fusion`). |

## Clock Gating and Multibit Registers

- Multibit register mapping and clock gating interact; **multibit packing
  ratio takes precedence over clock gating**.
- Enable multibit mapping with:
  ```
  fc_shell> set_app_options -name compile.flow.enable_multibit -value true
  ```
- **Clock-gating cells are not inserted to gate pre-instantiated multibit
  registers** — a pre-instantiated multibit register bank will not get a new
  tool-inserted ICG.
- Integrated clock gates *inside* multibit cells still count toward the
  clock-gate level count, but they are **not candidates for clock-gate level
  expansion**.
- `report_clock_gating` automatically reports multibit composition when
  multibit flip-flops are present in the design (separate "Multibit
  Composition Report" table).
- Self-gating can also apply across mixed single-bit/multibit register
  groups — a single self-gating cell can be shared across a multibit and a
  single-bit register bank via a combined-enable comparator tree.
- Multibit registers that are part of shift registers, or that have multiple
  clock paths, are **excluded** from self-gate insertion (see Gotchas).

## Clock Gating Checks

The guide's explicit "setup/hold at the clock-gating enable pin" checking is
covered under latency/setup-condition handling rather than a single dedicated
checker page:

- The **setup condition** (see Prerequisite Conditions above) requires the
  enable signal to be synchronous with the clock; for cross-domain
  latch/integrated gating you are responsible for setup/hold timing at the
  ICG cell.
- Because FC assumes **ideal clocks** during synthesis, the clock-network
  delay differs between a register and its upstream clock-gating cell —
  this creates **tighter constraints on the setup condition at the ICG
  enable input**. This is the reason `set_clock_gate_latency` /
  `apply_clock_gate_latency` / integrated latency estimation exist: they
  correct for the register-vs-ICG clock latency delta
  (`lat_reg` vs `lat_cgtoreg`) so setup at the enable pin is modeled
  correctly before real CTS data exists.
- To override the library's default setup/hold values used for clock-gating
  checks, use `set_clock_gating_check` before `compile_fusion`. The default
  settings "are suitable for most designs" — only override with a specific
  reason.
- `report_clock_gating -ungated` surfaces registers dropped due to enable
  exclusion, bad transitive-fanin objects, mismatched clocks/edges, or a
  fanin register that is always enabled — useful first-pass triage before
  digging into actual setup/hold numbers at ICG enable pins.
- No `is_clock_gating_pin`-style attribute name appears in this chapter's
  text (lines 8316-9523); `dont_estimate_clock_latency` is the only
  clock-gate-pin attribute explicitly named (set via `set_attribute` on the
  ICG's clock pin, `get_pins {inst/CK}`).

## Gotchas / Notes

- Default clock-gating style is **latch-based integrated clock gating only**
  — "tool-inserted clock-gating cells do not have a wrapper hierarchy."
- Default knobs if you never touch them: `-max_fanout` infinite,
  `-minimum_bitwidth` 3, and FC auto-inserts inverters around the ICG if only
  one edge polarity of ICG cell exists in the library.
- `-enable_source` is mutually exclusive with `-clear`/`-reset`/`-exclude` in
  the same `set_clock_gating_objects` call.
- `dont_touch` / `size_only` attributes on an ICG instance or ICG library cell
  **always take precedence** over `set_clock_gate_transformations` settings —
  if timing fixes aren't "sticking" on an ICG, check for these attributes
  first.
- New clock gates from level expansion **inherit** dont_touch/size_only/style/
  boundary-optimization/transformation constraints, but they do **not**
  inherit timing exceptions — re-apply exceptions if you rely on them.
- Self-gating is restricted from adding another level if the max clock-gate
  level limit is already reached.
- `-ungate_if_not_collapsible` can **increase area** — only use when the
  level-count limit is a hard constraint.
- Activity-driven level expansion requires a SAIF; if none is loaded, set
  `compile.clockgate.enable_activity_drivel_level_expansion` to false
  (note: this is the literal option-name spelling in the User Guide —
  verify in your FC release's `app_options` since it looks like a possible
  doc typo for "driven").
- Self-gating is **not supported** for: level-sensitive sequential cells,
  level-sensitive scan-design registers, master-slave flip-flops, retention
  registers, single/multibit registers belonging to shift registers, and
  multibit registers with multiple clock paths.
- Self-gating library requirement: ICG cells must be latch-based, control
  point `before`, control signal `scan_enable`, observation point `none` —
  if the library lacks cells with this exact combination (for the relevant
  operating conditions), self-gating cells are **not inserted at all**.
- `replace_clock_gates` only converts 2-input/1-output combinational cells
  (AND/OR/NAND/NOR) acting as clock gates — anything with more pins is not a
  replacement candidate.
- Estimated clock-gate latency offsets are **not captured** in SDC written by
  `write_sdc`; inspect them via `write_script -format icc2` instead
  (`set_clock_latency -offset` lines).
- `set_clock_latency` constraints on an ICG are never modified by the tool
  and always have higher precedence than `set_clock_gate_latency` estimates.
- Fanin-based sequential clock gating is blocked outright (regardless of your
  options) if: a register has async state changes; its transitive fanin
  contains non-edge-triggered objects (ports, latches, async registers); the
  extracted enable depends on fanin register output pins; clock toggle rate
  is too low to benefit; fanin registers use a different base clock or
  opposite edge; any fanin register is always enabled; next-state logic has
  an RTL `dont_care`; or the register itself is multibit with slices that
  don't share the same enable.
- DFT-wrapper clock-gate renaming/querying requires
  `compile.clockgate.enable_dft_wrapper_cell_support = true` — without it,
  `-gating_wrapper_cells_only` behavior and `dft_wrapper_*` naming do not
  apply.
