---
name: fc-synthesis-optimization-reference
description: >
  Use when recalling Fusion Compiler (fc_shell) synthesis/optimization commands
  and syntax without re-reading the full User Guide. Covers compile_fusion
  stages, mapping/optimization controls, register replication (set_register_replication,
  replicate_registers, replicate_logic), register merging, multibit register
  banking/debanking, concurrent clock and data optimization (CCD)/useful skew,
  scan synthesis, and design/QoR analysis commands. Trigger phrases: "how do I
  replicate registers in FC", "replicate_logic limitations", "set_register_replication
  syntax", "multibit banking options", "CCD useful skew options", "report_qor
  syntax", "compile_fusion stages".
allowed-tools: Read, Grep, Glob, Bash
---

# Fusion Compiler Synthesis/Optimization Reference

Extracted from the Synopsys Fusion Compiler User Guide (Y-2026.03), Chapters 6
("Physical Synthesis") and 7 ("Non-Physical Synthesis"). This is a cheat sheet
for recalling exact `fc_shell` command syntax — not a workflow guide.

## compile_fusion and Optimization Stages

`compile_fusion` is the main unified physical synthesis command. It runs through
seven stages in order:

1. **initial_map** — maps the design, performs area optimization
2. **logic_opt** — logic-based delay optimization
3. **initial_place** — merges clock-gating logic, coarse placement
4. **initial_drc** — removes buffer trees, high-fanout-net synthesis, electrical DRC fixing
5. **initial_opto** — physical optimization and incremental placement
6. **final_place** — final placement for timing/congestion
7. **final_opto** — final optimization and legalization (timing, power, logical DRCs)

Use `-from` / `-to` to run a subset of stages (default: `-from initial_map -to final_opto`).
You can repeat a stage, but must run stages in the correct sequence overall.

```tcl
fc_shell> compile_fusion -to initial_opto
fc_shell> report_qor
fc_shell> set_app_option -name opt.common.advanced_logic_restructuring_mode -value timing
fc_shell> compile_fusion -from initial_opto
```

Query unmapped cells after compile:
```tcl
fc_shell> get_cells -hierarchical -filter "is_unmapped==true"
```

**Prechecks**: `compile_fusion` runs a set of default prechecks before compiling
(e.g. OPT-3000 design not linked, OPT-4000 missing parasitics, OPT-1008 layer
missing preferred direction). Run `compile_fusion -check_only` to run all
prechecks (including ones not run by default) and exit with error messages only.

**Verification checkpoints** (for Formality netlist snapshots during compile):
```tcl
fc_shell> set_verification_checkpoints
# Enables ckpt_pre_map and ckpt_logic_opt by default
fc_shell> set_verification_checkpoints {ckpt_logic_opt}
# Enables only the specified checkpoint stage
```

### Non-Physical Synthesis (Chapter 7)

Non-physical flow skips technology files, LEF, floorplan, and TLUPlus — uses a
zero wire-load delay model.

```tcl
fc_shell> set_non_physical_mode
# Must be the first command in the script; cannot revert to physical mode after
fc_shell> compile_logical
# Supports breakpoints at initial_map, logic_opto, initial_opto
```

Wire Load Models (WLM) for non-physical delay estimation:
```tcl
report_wire_load_model -library [get_library foo]
report_wire_load_model -design bar
report_wire_load_model -name <model_name> [-tabular] [-nosplit]

set_wire_load_model -name ForQA -design top

remove_wire_load_model -design top
```

---

## MUX Optimization

HDL `if`/`case` statements infer `SELECT_OP` cells, which Fusion Compiler maps
to either combinational logic or multiplexer (MUX) cells from the target
library, based on area costing.

**Library requirement**: needs at least a 2:1 MUX cell in the library (inputs/
outputs can be inverted). Without one:
```
Warning: Target library does not contain any 2-1 multiplexer. (OPT-853)
```
Excluded from use even if present: enabled MUX cells, bused output MUX,
MUXes larger than 32:1.

Force MUX-gate implementation for a specific `SELECT_OP` cell:
```tcl
fc_shell> set_attribute -objects [get_cells C10] -name map_to_mux -value true
fc_shell> get_attribute -objects [get_cells C10] -name map_to_mux
fc_shell> compile_fusion
fc_shell> get_cells -hier -filter "map_to_mux==true && !infer_mux_override"
```

### Inferring MUXes for congestion relief

AOI-gate-based AND/OR structures have high pin density → local routing
hotspots → congestion. MUXes trade area for lower congestion. Three levers,
in order of persistence:

```tcl
# 1. High-effort congestion flow (most aggressive, enable before synthesis)
fc_shell> set_qor_strategy -stage synthesis -congestion_effort high

# 2. map_to_mux attribute (apply sparingly -- area penalty, may give 0 benefit on uncongested logic)
fc_shell> set_attribute -objects [get_cells <SELECT_OP_cell>] -name map_to_mux -value true

# 3. infer_mux_override RTL pragma (persistent in RTL -- the RECOMMENDED one)
```

### Congestion optimization for hierarchical cells/modules (crossbars etc.)

```tcl
fc_shell> set_congestion_synthesis_strategy [get_modules mid] -effort_level medium
fc_shell> set_congestion_synthesis_strategy [get_cells inst1] -effort_level high
fc_shell> set_congestion_synthesis_strategy [get_cells inst1/inst5] -effort_level high
```
- `medium`: MUX + XOR congestion optimizations, crossbar synthesis.
- `high`: everything in `medium`, plus more area-tolerant congestion
  resolution; on advanced nodes also enables pin-cost-based area/delay mapping.
- Applied **only** to the specified module/cell — does **not** propagate
  recursively to child hierarchies (apply to each child separately if needed).
- If the High Effort Congestion (HEC) flow is enabled, its settings **take
  precedence** over `set_congestion_synthesis_strategy`.

---

## Sequential Mapping

Two steps: **register inferencing** (RTL → technology-independent `SEQGEN`
cell during elaboration) and **technology mapping** (`SEQGEN` → library gates
during `compile_fusion`). `SEQGEN` pins: `clear`, `preset`, `next_state`,
`clocked_on`, `data_in`, `enable`, `synch_clear`, `synch_preset`,
`synch_toggle`, `synch_enable` (in), `Q`/`QN` (out).

### Map exactly as described in RTL
```tcl
fc_shell> set_app_option -name compile.seqmap.exact_map -value true
```
Disables mapping to sequential cells with inverted outputs or unused ports.

### Scan cell mapping
During test-ready compile, regular FFs are replaced with scan (multiplexed)
FFs. Scan pins unconnected until DFT stitching.
```tcl
fc_shell> set_app_option -name seqmap.bind_scan_pins -value <value>  ;# hold scan-enable pin inactive
```
If the library has no scan registers, nonscan cells are used + a warning is
issued. Use `set_dont_use` on scan registers to force nonscan mapping.

### Synchronous reset/preset registers
Not inferred by default. Requires:
```tcl
// synopsys sync_set_reset   ;# RTL directive, OR
fc_shell> set_app_option -name hdlin.elaborate.ff_infer_sync_set_reset -value true   ;# default false
```
Keep the reset/preset signal routed close to the register (even with the
directive, if the library has dedicated reset/preset pins):
```tcl
fc_shell> set_app_option -name compile.seqmap.honor_sync_set_reset -value true
```
Not inferred for level-sensitive latches at all (always combinational on data).

Asynchronous reset/preset mapping requires correct RTL description, matching
library cells, and:
```tcl
fc_shell> set_app_option -name hdlin.elaborate.ff_infer_async_set_reset -value true   ;# default true
```
If no matching library cell exists, the cell is left unmapped.

### Synchronous pin types on a library cell
```tcl
fc_shell> set_attribute [get_lib_pins my_lib/dffsrst/RN] nextstate_type clear
```
Valid `nextstate_type` values: `data`, `preset`, `clear`, `load`, `scan_in`, `scan_enable`.

### Sequential output inversion
Tool may map to a cell with inverted output if it improves QoR (also used
when the library only has one type of async pin — set or reset — forcing
inversion to use the opposite-polarity cell). Inverted-register info is
written to the `.svf` file — **must** be included in Formality verification.
```tcl
fc_shell> set_app_option -name compile.seqmap.enable_output_inversion -value true   ;# default true, block-wide
fc_shell> set_register_output_inversion <object_list> <true|false>   ;# per hier/leaf cell, overrides block setting
```

### Preventing QN pin usage
```tcl
fc_shell> set_app_option -name compile.seqmap.disable_qn_usage -value true
```

### Mapping synchronous enable logic to a MUX
```tcl
fc_shell> set_attribute "A1/B/reg[30] mid/sub1/Q_reg[0]" -name map_sync_enable_to_mux -value true
fc_shell> set_attribute "mid3/apbif_reg/Q_reg[4]" -name map_sync_enable_to_mux -value true
fc_shell> compile_fusion
```

### Shift register identification (auto)
```tcl
fc_shell> compile_fusion -to initial_opto
fc_shell> set_app_option -name compile.seqmap.identify_shift_registers -value false   ;# default true
```
First register in the chain maps to a scan cell, the rest to nonscan cells —
reduces area/congestion from fewer scan signals.

### Mapping synchronizers to multistage library cells
Chains of FFs used for CDC. Steps:
```tcl
# 1. Declare which multistage cells can replace a single-stage FF
fc_shell> set_attribute [get_lib_cells LIB/FF_RESET] -name ff_chains -value [list LIB/SYNC2_RESET LIB/SYNC3_RESET]

# 2. Declare stage count per multistage cell
fc_shell> set_attribute [get_lib_cells LIB/SYNC2_RESET] -name ff_chain_stage -value 2
fc_shell> set_attribute [get_lib_cells LIB/SYNC3_RESET] -name ff_chain_stage -value 3

# 3. Register the cell set for synchronizer mapping (validated by default)
fc_shell> set_syncff_libcells [list mylib/FF_RST mylib/SYNC2_RST mylib/SYNC3_RST]
fc_shell> set_syncff_libcells -check_libraries [list ...]

# Multiple synchronizer types (reset vs plain etc.) in one call:
fc_shell> set_syncff_libcells { FFA FFSYNC2A FFSYNC3A FFB FFSYNC2B FFSYNC3B }

# 4. Annotate RTL synchronizer chain members
fc_shell> set_attribute sync_reg_1 syncff_first true
fc_shell> set_attribute sync_reg_2 syncff_middle true   ;# for >2 stage chains
fc_shell> set_attribute sync_reg_3 syncff_last true

# 5. Compile -- mapping happens automatically
fc_shell> compile_fusion
```
All cells in one `ff_chains` list must share identical control-signal types
and compatible scan configuration. All registers in one synchronizer chain
must use the same control signals, or the tool falls back to standard mapping
with a warning.

Validation error codes from `set_syncff_libcells`:
`SQM-1054` (no valid single-stage cell with `ff_chains`), `SQM-1085`
(single-stage cell missing `ff_chains`), `SQM-1086` (multistage cell missing
`ff_chain_stage`), `SQM-1087` (multistage cell not in any `ff_chains` list),
`SQM-1088` (duplicate stage values), `SQM-1056` (incompatible control signals).

Reporting:
```tcl
fc_shell> report_syncff_libcells                       ;# configured cell sets, grouped by ff_chains, w/ stage counts
fc_shell> report_transformed_registers -syncff         ;# mapped synchronizers + source registers combined
fc_shell> get_cells -hier -filter "ref_name =~ SYNC*"  ;# verify synchronizer cells in the design
```

---

## Register Replication

Fusion Compiler provides **three** commands for register replication. Pick the
right one based on when in the flow you need to run, and whether you want
immediate-fanout-based or full-timing-endpoint-based replication.

| Command | Scope | When it can run | Fanout basis |
|---|---|---|---|
| `set_register_replication` | Legacy | During `logic_opto` stage only | Immediate fanout |
| `replicate_registers` | Standalone | Any compile breakpoint | Immediate fanout |
| `replicate_logic` | Standalone | Any compile breakpoint (run after `logic_opto`, before `insert_dft`) | Full fanout cone / real timing endpoints |

### set_register_replication (legacy)

User-driven replication during `logic_opto`. Sets the `register_replication`
attribute on specified registers; run via `compile_fusion -to logic_opto`.

Control number of copies with **either**:
- `-num_copies` — total registers after replication, including the original
- `-max_fanout` — tool computes copies to avoid exceeding max fanout

If both are specified, `-max_fanout` is ignored.

```tcl
fc_shell> set_register_replication -num_copies 2 regA
fc_shell> set_register_replication -num_copies 2 regB
```

Include fanin/fanout logic in the replication:
```tcl
fc_shell> set_register_replication -num_copies 2 A_reg \
    -include_fanout_logic U1
```

Force specific endpoints/ports to stay driven by the **original** register
after replication, with `-driven_by_original_register`:
```tcl
fc_shell> set_register_replication -num_copies 3 r0 \
    -driven_by_original_register {r1 r2 r3}
```

### replicate_registers (standalone, immediate fanout)

Can run at any compile breakpoint; does not require `logic_opto`. Replicates
registers and, optionally, fanout inverters.

```tcl
fc_shell> replicate_registers [options] [pos_object_list]
```

| Option | Description | Notes |
|---|---|---|
| `-max_fanout count` | Max fanout after replication | Mutually exclusive with `-num_copies` |
| `-num_copies count` | Number of register copies to create | Mutually exclusive with `-max_fanout` |
| `apply_set_register_replication` | Consume `set_register_replication` settings | |
| `-driven_by_copy driven_by_list` | List of through pins/ports; use multiple times if needed | |
| `include_fanout_inverter` | Include fanout inverter during replication | |
| `[pos_object_list]` | Register cells to replicate | User-specified |

Examples:
```tcl
fc_shell> replicate_registers -max_fanout 8 [pos_object_list]
fc_shell> replicate_registers -num_copies 3 [pos_object_list]
fc_shell> replicate_registers -include_fanout_inverter [pos_object_list]
fc_shell> replicate_registers -driven_by_copy [driven_by_list1] -driven_by_copy [driven_by_list2] [pos_object_list]
```

### replicate_logic (standalone, ENDPOINT-aware) — MOST IMPORTANT

Unlike `replicate_registers`, which replicates based on **immediate fanout**,
`replicate_logic` replicates the register **plus its entire fanout cone**
(including combinational logic) based on **real timing endpoints**, not just
immediate loads. Run it after the `logic_opto` stage and before `insert_dft`
so replicated registers can be properly added to scan chains.

Benefits:
- Can run at any compile breakpoint — greater flexibility
- Replicates the entire fanout cone of a register, including all timing
  endpoints, rather than just immediate loads
- Enables independent optimization of replicated logic cones
- Allows dividing timing endpoints into clusters for targeted replication

```tcl
fc_shell> replicate_logic -num_copies <number> [-endpoints <list_of_ports/pins>] [get_pins <register_pin>]
```

#### Enabling Endpoint Aware Register Replication (verbatim examples)

Specify the register pin to duplicate:
```tcl
fc_shell> get_pins R/q
```

Use `-num_copies` to define the number of copies to create:
```tcl
fc_shell> replicate_logic -num_copies 2 [get_pins R/q]
```

Use `-endpoints` to specify a subset of timing endpoints for duplication:
```tcl
fc_shell> replicate_logic -num_copies 2 -endpoints {pin1 pin2 pin3} [get_pins R/q]
```

Assign specific endpoints to each copy (each endpoint list is driven by one
exclusive copy — here endpoint A is driven by one copy, and endpoint B and
endpoint C together are driven by another copy):
```tcl
replicate_logic -num_copies 1 -endpoints {endpoint A} -endpoints   {endpoint B, endpoint C}  { [get_pins R/q]
```

#### replicate_logic is NOT supported in these scenarios (full list — do not skip)

- **Scan-stitched Registers**: Copies are not added to scan chains. An error
  message is displayed if this limitation is encountered.
- **Multibit Cells**: Replication of multibit cells is not supported. An error
  message indicates this limitation when it occurs.
- **Clock Gates in the Fanout Cone**: Clock gates are treated as timing
  endpoints, and the registers driven by the clock gates are not considered
  for replication. Cloning of clock gates is not supported.
- **Unified Power Format (UPF) Boundaries**: If a logic cone crosses a UPF
  boundary, the replication process is terminated and an error message is
  displayed.
- **ECO Regions**: New ports cannot be added within ECO hierarchies. If a
  fanout cone includes an ECO port, the replication process is terminated.
- **dont_touch Nets**: Replication gets terminated if any `dont_touch` nets
  are found in the fanout cone.
- **Size-Only dont_touch Cells**: Replication is not allowed for size-only
  combinational cells or registers unless the
  `compile.seqmap.replicate_size_only_registers` option is explicitly set to true.
- **FSM or CDC Registers**: Registers that are part of a Finite State Machine
  (FSM) or used for Clock Domain Crossing (CDC) cannot be replicated.
- **Scan Chains**: While `replicate_logic` can replicate registers that are on
  scan chains, the new copies are **not** inserted into the scan chains.

---

## Register Merging

Register merging happens by default during optimization.

Disable globally:
```tcl
fc_shell> set_app_option -name compile.seqmap.enable_register_merging -value false
```
(default `true`). Merge info is written to the `.svf` file and logged.

Control per-object with `set_register_merging` (object list can be leaf cells,
hierarchical cells, or modules):
```tcl
# Do not merge registers matching u1/count_reg* in the instance name
fc_shell> set_register_merging "u1/count_reg*" false

# Do not merge any flip-flops under instance u1
fc_shell> set_register_merging "u1" false
```

### Selectively removing or preserving constant and unloaded registers

**Constant registers** (fixed value on one or more inputs, directly or via
fanin-logic optimization) are removed by default:
```tcl
fc_shell> set_app_option -name compile.seqmap.remove_constant_registers -value false   ;# default true, block-wide
fc_shell> set_constant_register_removal reg11 false                                    ;# per cell/module, overrides block setting
fc_shell> set_constant_register_removal [get_module sub5] true                          ;# e.g. re-enable removal for sub5 only, after globally disabling
fc_shell> report_constant_registers
```

**Unloaded registers** (output drives no load — from redundancy, constant
propagation, or as-instantiated) are also removed by default; their input
fanin cone is deleted too if otherwise unused:
```tcl
fc_shell> set_app_option -name compile.seqmap.remove_unloaded_registers -value false   ;# default true, block-wide
fc_shell> set_unloaded_register_removal reg22 false                                     ;# per cell/module
fc_shell> set_unloaded_register_removal [get_module sub5] true
fc_shell> report_unloaded_registers
```
Both removal types log an info message to the compile log and `.svf` file.

### Reporting cross-probing info for optimized registers (removed/merged/etc.)

```tcl
fc_shell> set_app_option -name compile.seqmap.print_cross_probing_info_for_removed_registers -value true
```
Prints RTL filename:line for each optimized-away register in both the compile
log and `report_transformed_registers` output, e.g.:
```
Information: The register 'a/b_reg { {/user/test/design.v:49} }' is removed as constant 0 (SQM-4100)
Information: The register 'a/c_reg{ {/user/test/design.v:193} }' is removed because it is unloaded. (SQM-4101)
Information: The register 'a_reg[1] { {/user/testcases/top.v:113} }' is removed because it is merged to 'a_reg[0]'. (SQM-4102)
```
`report_transformed_registers` legend: `c0r`/`c1r` (const 0/1 removed), `ul`
(unloaded removed), `inv` (inverted), `rep` (replicated), `mrg` (merged), `mb`
(multibit), `mbd` (multibit debanked).

### Controlling high-fanout-net synthesis

Runs during the `initial_drc` stage. Use globally-routed nets (rather than
the default topology estimate) to determine buffer-tree topology:
```tcl
fc_shell> set_app_option -name compile.initial_drc.global_route_based -value true
```
Benefits designs with high congestion between macro banks; **increases
runtime** — enable only where routing channels are genuinely congested. Global
routes used for this are deleted after high-fanout synthesis completes (during
the DRC-fixing stage).

---

## Multibit Register Banking/Debanking

Fusion Compiler can **bank** (combine) single-bit or smaller multibit registers
into larger multibit register cells, and can **debank** (split) large multibit
registers back down if it improves total negative slack (TNS).

### Enabling

```tcl
fc_shell> set_app_option -name compile.flow.enable_multibit -value true
```

With multibit enabled, the tool by default performs, at different compile
stages:

| Stage | Action | Disable with |
|---|---|---|
| `initial_map` | RTL-level banking of single registers / smaller banks | `compile.flow.enable_rtl_multibit_banking = false` |
| `logic_opto` | Splits RTL-created multibit banks if on critical paths | `compile.flow.enable_rtl_multibit_debanking = false` |
| `initial_opto` | Placement-aware multibit banking | `compile.flow.enable_physical_multibit_banking = false` |
| `final_place` (alt.) | Placement-based banking (use instead of `initial_opto`) | enable via `compile.flow.enable_second_pass_multibit_banking = true` AND set `compile.flow.enable_physical_multibit_banking = false` |
| `initial_opto` / `final_opto` | Debanking if it improves TNS | `compile.flow.enable_multibit_debanking = false` |

Note: enable placement-based banking at **either** `initial_opto` or
`final_place`, not both.

### set_multibit_options

```tcl
# Exclude reg[1] from multibit optimization during RTL-banking stage
fc_shell> set_multibit_options -exclude [get_cells "reg[1]"] -stage rtl

# During physical-banking stage, bank only registers connected to the same bus
fc_shell> set_multibit_options -bus_registers_only -stage physical
```

### Other application options

| Option | Effect |
|---|---|
| `multibit.banking.enable_strict_scan_check` | Ignore scan FFs not in SCANDEF during banking |
| `multibit.banking.lcs_consider_multi_si_cells` | Consider multi/internal scan-in pin cells during banking |
| `multibit.banking.across_equivalent_icg` | Enable banking of registers driven by equivalent ICG cells (may lose nondefault routing rules on clock-gate nets — reapply after) |
| `mv.cells.enable_multibit_pm_cells` | Enable timing-driven banking of power management cells (fixed/`dont_touch`/`legalize_only`/`size_only` cells skipped) |
| `multibit.common.exclude_size_only_cells` | Set false to include size-only cells in physical banking/debanking |
| `compile.flow.enable_multibit_rewiring` | Enable multibit register rewiring for `compile_fusion` |
| `compile.flow.enable_toggle_aware_rtl_multibit_reordering` | Consider toggle rate during RTL-based multibit reordering at `logic_opto` |
| `opt.common.enable_multibit_feature` | Enable site-aware debanking, clock useful skew (CUS), driver sizing, early debanking of bottleneck multibit registers |
| `multibit.banking.ignore_scan_cstr_list` | Ignore specified scan-pin timing constraint types during multibit banking |
| `compile.seqmap.prefer_registers_with_multibit_equivalent` | Prioritize sequential cells with multibit equivalents at `initial_map` (may degrade QoR) |

### Creating a multibit bank manually (pre-compile, unmapped cells)

```tcl
fc_shell> set_app_option -name compile.flow.enable_multibit -value true
fc_shell> create_multibit {reg2 reg4 reg1 reg3} -sort descending   ;# reg4,reg3,reg2,reg1
fc_shell> create_multibit {reg2 reg4 reg1 reg3} -sort ascending    ;# reg1,reg2,reg3,reg4
fc_shell> create_multibit {reg2 reg4 reg1 reg3} -sort none         ;# reg2,reg4,reg1,reg3 (as given)
fc_shell> compile_fusion
```
Single-bit registers passed to `create_multibit -sort` must be unmapped, of the
same type, in the same logical hierarchy, and not already part of a bus. Must
set `compile.flow.enable_multibit true` first or you get `MBIT-068`.

### Naming style options

| Option | Controls |
|---|---|
| `multibit.naming.multiple_name_separator_style` | Separator between concatenated single-bit names (default `_`) |
| `multibit.naming.name_prefix` | Prefix for multibit register name |
| `multibit.naming.compact_hierarchical_name` | Set true to not repeat common hierarchy paths in the name |
| `multibit.naming.range_separator_style` | Separator for contiguous bused-register bits (default `:`) |
| `multibit.naming.element_separator_style` | Separator for noncontiguous bused-register bits (default `,`) |
| `multibit.naming.expanded_name_style` | Expanded naming for multidimensional register arrays |

### Reporting

```tcl
fc_shell> report_transformed_registers -multibit
fc_shell> report_multibit                 ;# banking ratio, reasons not banked/debanked
fc_shell> report_multibit -ignored_cells  ;# all cells ignored during banking/debanking
fc_shell> check_multibit_library -stage RTL -banking -debanking
```

### Combinational multibit cells

```tcl
fc_shell> set_app_options -name opt.common.enable_multibit_combinational_cells -value true
fc_shell> report_multibit -combinational
fc_shell> check_multibit_library -combinational
```
By default the tool debanks multibit combinational cells. Enabled/checked
during `initial_opto` and `final_opto` stages.

---

## Concurrent Clock and Data Optimization (CCD) / Useful Skew

CCD adjusts clock latencies to balance slack across successive path stages
("useful skew"), reducing TNS/WNS/area/leakage and improving PnR correlation.

```tcl
fc_shell> set_app_option -name compile.flow.enable_ccd -value false   ;# default true
```

By default during CCD:
- Tool uses an ideal clock tree, updates clock latencies/balance points for
  all active scenarios
- Adjusts register latencies within delayed/advanced latency bounds for the
  most critical sequential elements (default max delayed = 100 ps, max
  advanced = 300 ps)
- All path groups and all boundary timing paths are considered

Note: in an **incremental compile**, enabling CCD has no effect.

For best results: enable the hold scenario during compile (CCD considers hold
only for itself, not other optimization steps), and enable CCD for `clock_opt`.

### Controlling latencies / path groups / boundary paths

```tcl
fc_shell> set_app_options ccd.max_postpone 50     ;# max delayed latency (ps)
fc_shell> set_app_options ccd.max_prepone 100     ;# max advanced latency (ps)
fc_shell> set_app_options ccd.skip_path_groups path_group_list
fc_shell> set_app_options ccd.optimize_boundary_timing false  ;# default true
```

### Dynamic voltage drop reduction (uses useful-skew techniques)

```tcl
fc_shell> set_app_option -name compile.flow.enable_dps -value true
```
Runs during `final_opto`; customize via `ccd.dps.use_case`.

### Targeting optimization at preroute stage

```tcl
fc_shell> set_app_options -name ccd.targeted_ccd_path_groups -value {PG1 PG2}
fc_shell> set_app_options -name ccd.targeted_ccd_end_points_file -value endpoint_targets.tcl
fc_shell> set_app_options -name ccd.enable_top_wns_optimization -value true   ;# worst 300 paths
```
If a path group is listed in both `ccd.targeted_ccd_path_groups` and
`ccd.skip_path_groups`, it is skipped.

### Transferring to back end

```tcl
fc_shell> write_ascii_files
```
Writes `design.MCMM/scenario_<scenario>.tcl` (clock latencies via
`set_clock_latency`) and `design.MCMM/mode_<mode>.tcl` (balance points via
`set_clock_balance_points`).

---

## Scan Synthesis (Test Insertion)

Two-stage flow: synthesize logic to `logic_opto`, insert DFT, then resume
physical optimization.

```tcl
set_scan_element false <registers that should not be mapped to scan equivalent>
compile_fusion -to logic_opto
set_scan_configuration -chain_count sc
set_dft_signal -view existing -type ScanClock -port clk -timing [list 45 55]
set_dft_signal -view existing -type Reset -port reset_n -active_state0
set_dft_signal -view spec -type ScanDataIn -port SI
set_dft_signal -view spec -type ScanDataOut -port SO
set_dft_signal -view spec -type ScanEnable -port SE
create_test_protocol
dft_drc
preview_dft
insert_dft
compile_fusion -from initial_place -to initial_opto
dft_drc -test_mode Internal_scan
report_dft_drc_violations -test_mode Internal_scan -rule all
write_scan_def design.scan.def
write_test_model -output design.ctl
write_test_protocol -output design.scan.spf -test_mode Internal_scan
write_verilog -hierarchy all design.v
```

Glitch mitigation on scan async set/reset lines (in-compile DFT flow only):
```tcl
fc_shell> set_register_async_gating_pin -port <top_level_control_port>
fc_shell> report_async_gated_registers
```

---

## Static Aware Synthesis (CDC-Aware Synthesis)

Makes synthesis aware of clock-domain crossings so CDC paths (synchronizers,
blocking gates, CDC muxes) aren't broken by optimization — avoids glitches
and metastability-inducing transforms.

Steps:
1. Generate a CDC-paths database with the **VC SpyGlass** tool.
2. Load the RTL into Fusion Compiler.
3. Read the SpyGlass database and apply CDC-specific synthesis constraints:
```tcl
fc_shell> set_cdc_restrictions -input <input_file> [-exclude_constraints <constraints_list>] [-verbose]
```
4. Run `set_cdc_restrictions` **before** `change_names` to avoid naming
   discrepancies. Applies to the **current scenario only** — repeat per
   scenario.

Verbatim example output:
```
fc_shell> set_cdc_restrictions -input cdc_data
Information: set_cdc_restrictions: Finished processing 34 paths, waived 0 paths. (CDC-1101)
CDC Restrictions Summary:
  Source objects                                  1
  Destination objects                             1
  Synchronizer objects                            1
  CG Synchronizer objects                         1
  CG Exclude objects                              1
  Blocking Gate objects                           1
  CDC muxes                                       1
```

### Embedded area optimization flow

During `logic_opto`, after the initial timing-optimization + DesignWare
reselection/ungrouping step, an optional embedded area-optimization pass
(dedicated ungrouping, fast area-driven logic restructuring, light timing
optimization) can run before the rest of `logic_opto`'s optimizations:
```tcl
fc_shell> set_app_option -name compile.flow.areaResynthesis -value true
```
Useful for reducing area on blocks with many DesignWare hierarchies.

---

## Design/QoR Analysis

| Command | Purpose |
|---|---|
| `report_area` | Area info (physical-library based; no port/net counts) |
| `report_qor` | QoR stats: logic levels, critical path, TNS/WNS, hold violations, cell counts, area, design rules |
| `report_timing` | Timing information |
| `report_power` | Dynamic/static power of design or instance |
| `report_clock_gating` | Clock-gating statistics |
| `report_logic_levels` | Logic levels of the design |
| `report_transformed_registers` | Registers modified/removed during compile (inversion, const/unloaded removal, merge, replication, shift reg, multibit); use `-summary` for counts, `-multibit` for multibit-only, `-syncff` for synchronizer mapping |
| `report_resources [-hierarchy] [-summary]` | Resources/datapath blocks used |
| `analyze_datapath_extraction` | Preview how datapath blocks will extract from RTL pre-compile |
| `report_ungroup` | Hierarchies auto-ungrouped/preserved |
| `report_boundary_optimization` / `remove_boundary_optimization` | Boundary optimization settings |
| `report_constant_registers` | Constant registers removed |
| `report_unloaded_registers` | Unloaded registers removed |
| `report_syncff_libcells` | Configured synchronizer library cells |

### Querying specific message IDs
```tcl
fc_shell> set_app_options -name shell.common.check_error_list -value {DES-001 CMD-005}
fc_shell> link
fc_shell> check_error -verbose {DES-001}
```

### QoR snapshots and comparison
```tcl
fc_shell> create_qor_snapshot -name r1 -zero_wire_load
fc_shell> query_qor_snapshot -name placeopt -filters "-wns -2.0,-1.0"
fc_shell> report_qor_snapshot -name r1 -display
fc_shell> remove_qor_snapshot -name preroute
```
Default snapshot dir is `./snapshot`; override with
`time.snapshot_storage_location`.

### QORsum (web-based cross-run comparison)
```tcl
fc_shell> set_qor_data_options -leakage_scenario S1 -dynamic_scenario S2 -clock_scenario S3 -clock_name sys_clk
fc_shell> write_qor_data -label <stage> [-report_group unmapped|mapped|placed|cts|routed] [-report_list ...]
fc_shell> compare_qor_data -run_locations <paths> [-run_names ...] [-output <dir>] [-force]
fc_shell> view_qor_data
```

### logsum (CLI log comparison tool, in `./bin` alongside fc_shell)
```bash
logsum -logs log1_path log2_path ... \
       [-runs rundir1_path rundir2_path ...] \
       [-log_labels log1_stage_name log2_stage_name ...] \
       [-run_labels run1_name run2_name ...] \
       [-regex 'pattern1' 'pattern2' ...] \
       [-regex_labels regex_name1 regex_name2 ...]
```
Works on Fusion Compiler logs from T-2022.03 or later; works on in-progress logs too.

---

## Gotchas / Notes

- After `compile_fusion`, the design can still contain unmapped cells (missing
  library cells, or user restrictions). DesignWare operators are **not**
  mitigated, and only placement (not routing) info is stored after mitigation.
- Changes made manually between `compile_fusion` stage breakpoints must honor
  the expected state at that point (e.g. don't introduce unmapped logic after
  `initial_map`).
- `set_ungroup` has **higher priority** than `set_autoungroup_options`.
- `compile.flow.boundary_optimization=false` disables equal-opposite logic and
  phase-inversion propagation, but constants/unloaded ports still propagate
  across hierarchies unless `compile.flow.constant_and_unloaded_propagation_with_no_boundary_opt`
  is also set to false.
- Instantiated DesignWare components **cannot** be extracted for datapath
  optimization; mixed signed/unsigned operator extraction is allowed only for
  adder trees.
- Synchronous reset/preset is **not** inferred by default — requires the
  `sync_set_reset` directive or `hdlin.elaborate.ff_infer_sync_set_reset=true`.
  Not inferred for level-sensitive latches at all (always combinational logic
  on data signal).
- `set_register_replication` and `replicate_registers` options `-num_copies`
  and `-max_fanout` are mutually exclusive on both commands; if both given on
  `set_register_replication`, `-max_fanout` is silently ignored.
- `replicate_logic` must run after `logic_opto` and before `insert_dft` to let
  copies land in scan chains correctly — see the full non-support list above,
  it is not optional reading.
- Multibit debanking features (CUS, driver sizing, early debanking) affect
  `initial_opto`, `final_place`, and `final_opto` stages — **not** RTL
  debanking, which is controlled separately at `logic_opto`.
- Enable placement-based multibit banking at only one of `initial_opto` or
  `final_place`, never both simultaneously.
- CCD has **no effect** in an incremental compile.
- High-effort timing mode (`compile.flow.high_effort_timing=1`) and
  high-effort area mode (`compile.flow.high_effort_area=true`) both increase
  runtime via multiple placement/optimization passes.
- Non-physical mode (`set_non_physical_mode`) is **one-way** — you cannot
  revert to physical mode afterward in the same session.
- `set_congestion_synthesis_strategy` does **not** propagate recursively to
  child hierarchies — apply it to each child module/instance separately.
  If HEC (High Effort Congestion) flow is enabled, its settings override
  `set_congestion_synthesis_strategy`.
- Synchronous reset/preset is never inferred for level-sensitive latches —
  always combinational logic on the data signal, regardless of RTL coding
  style or library cell availability.
- Sequential output inversion info is written to the `.svf` file — **must**
  be included in Formality when verifying blocks that use it, or
  verification will report false mismatches.
- `set_constant_register_removal`/`set_unloaded_register_removal` per-
  cell/module settings can be used to **re-enable** removal for a submodule
  after globally disabling it (not just to disable for a submodule after
  leaving the global default enabled) — the override direction is whatever
  you pass, not fixed to "disable only."
- `compile.initial_drc.global_route_based` (global-route-based high-fanout
  buffering) **increases compile_fusion runtime** — enable only for designs
  with genuinely congested routing channels, not as a default-on setting.
