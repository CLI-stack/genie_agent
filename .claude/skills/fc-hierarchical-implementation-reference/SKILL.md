---
name: fc-hierarchical-implementation-reference
description: >
  Use when recalling Fusion Compiler (fc_shell) hierarchical-implementation
  commands and concepts — abstracts, frame views, ETMs (Extracted Timing
  Models), multiple levels of physical hierarchy, top-level closure, early
  data checks, and transparent hierarchy optimization (THO). Trigger phrases:
  "create_abstract options", "what is an ETM", "frame view vs abstract view",
  "link to abstract at top level", "label switch list", "check_hier_design",
  "THO flow", "hierarchical synthesis using abstracts". Reference/cheat-sheet
  only — not a workflow-automation skill.
allowed-tools: Read, Grep, Glob, Bash
---

# Fusion Compiler Hierarchical Implementation Reference

Source: Synopsys **Fusion Compiler User Guide Y-2026.03**, Chapter 15,
"Hierarchical Implementation" (abstracts, ETMs, frame views, top-level
closure with abstracts). This is a cheat sheet to avoid re-reading the
1200-page PDF — command syntax below is copied verbatim from the source.

## Hierarchical Synthesis Using Abstracts

Partitions the design into smaller blocks, synthesizes them independently,
then integrates at the top level. Improves runtime/memory and manages large
designs. Three major steps: (1) partition top-level + generate design
libraries for lower blocks, (2) synthesize each subblock and generate
block-level info for top-level synthesis, (3) synthesize the top level.

### Partitioning and Planning the Full Chip Design

Two cases: floorplans **not available** vs **available**. Both flows share
the same early steps.

**1. Read in full chip + apply constraints:**
```tcl
fc_shell> set REF_LIBS "stdcell.ndm macro.ndm"
fc_shell> create_lib TOP -technology techfile -ref_libs $REF_LIBS
fc_shell> analyze -format verilog $rtl_files
fc_shell> elaborate TOP
fc_shell> set_top_module TOP
fc_shell> load_upf fullchip.upf
fc_shell> read_sdc fullchip.sdc
```

**2. Identify partitions and split constraints:**
```tcl
fc_shell> set_budget_options -add_blocks {BLOCK1 BLOCK2}
fc_shell> split_constraints
```

**3. Create subblock design libraries (block-specific ref-lib setup):**
```tcl
fc_shell> copy_lib -to_lib BLOCK1.nlib -no_design
fc_shell> copy_lib -to_lib BLOCK2.nlib -no_design
fc_shell> set_attribute -objects BLOCK1.nlib -name use_hier_ref_libs -value true
fc_shell> set_attribute -objects BLOCK2.nlib -name use_hier_ref_libs -value true
fc_shell> save_lib -all
```

**4. Create subblock design partitions:**
```tcl
fc_shell> commit_block -library BLOCK1.nlib BLOCK1
fc_shell> commit_block -library BLOCK2.nlib BLOCK2
fc_shell> save_lib -all
```

**5. Load UPF/SDC constraints for unmapped subblocks + top (from `split_constraints`):**
```tcl
fc_shell> set_constraint_mapping_file ./split/mapfile
fc_shell> load_block_constraints -all_blocks -type SDC -type UPF -type CLKNET
fc_shell> save_lib -all
```

**No floorplans available — remaining steps:**
6. `compile_fusion -to logic_opto` — logic opt with auto floorplanning for subblocks.
7. `compile_fusion -to initial_map` — tech mapping for top-level.
8. Design planning: floorplan init, subblock/voltage-area shaping, macro + stdcell placement, power network, pin assignment.
9. `compile_fusion -from logic_opto -to logic_opto` — top-level logic opt.
10. `create_placement -floorplan -use_seed_locs` — incremental top-level-only placement.
11. Timing estimation + budgeting → generates block budgets.
12. Rebuild subblock + top-level design (open elaborated RTL NDM, load floorplan, feedthroughs, budgets).

**Floorplans available — differs from step 6 onward:**
6. Load the floorplan for subblocks and top-level design.
7. `compile_fusion -to logic_opto` — logic opt for subblocks AND top-level together.
8. Stdcell placement → pin assignment → timing estimation → budgeting.
9. Rebuild subblock + top-level (same as above). See the Design Planning User Guide for design-planning op details.

### Synthesizing a Subblock

1. Read in subblock design library (post-rebuild).
2. Apply block-specific constraints/settings.
3. Apply DFT settings (`set_dft_signal`, `set_scan_configuration`, ...), create test protocol via `create_test_protocol`.
4. Insert DFT + synthesize:
```tcl
fc_shell> compile_fusion -to logic_opto
fc_shell> insert_dft
fc_shell> compile_fusion -from initial_place
```
5. Create read-only abstract + frame + test protocol, save:
```tcl
fc_shell> create_abstract -read_only
fc_shell> create_frame
fc_shell> write_test_model BLOCK1.ctl
fc_shell> save_block -as BLOCK1/PostSynthesis
```

### Synthesizing the Top-Level

1. Read in top-level design (post-rebuild).
2. Settings + link:
```tcl
fc_shell> set_label_switch_list -reference {BLOCK1 BLOCK2} PostCompile
fc_shell> set_attribute -objects {BLOCK1.nlib BLOCK2.nlib} -name use_hier_ref_libs -value true
fc_shell> set_top_module TOP
```
   `set_label_switch_list` selects which label to link to when a subblock was
   saved with labels; `set_top_module` links the specified top module.
3. Read in subblock test models:
```tcl
fc_shell> read_test_model BLOCK1.ctl
fc_shell> read_test_model BLOCK2.ctl
fc_shell> create_test_protocol
```
4. Insert DFT + synthesize top:
```tcl
fc_shell> compile_fusion -to initial_opto
fc_shell> insert_dft
fc_shell> compile_fusion -from initial_place
```

## Hierarchical Synthesis Using ETMs

Block designs are represented as a macro with a **frame view**; implemented
blocks are modeled as **Extracted Timing Models (ETMs)** for top-level
implementation. An ETM is a Liberty model representation generated by the
`extract_model` command in PrimeTime, capturing timing/power via Liberty
attributes (`timing_model_type : "extracted"`, `voltage_map`, `pg_pin`, ...).

See also: SolvNet article 2284429, "Top-level Closure Flow With Extracted
Timing Models (ETMs)".

### Feasibility Analysis Flow (pre-hierarchical-synthesis)

Run before full hierarchical synthesis to minimize iterations. Uses
block-level info generated **post `compile_fusion`**:
1. Synthesize block in front-end tool — `compile_fusion`.
2. Create ETM in front-end tool — `extract_model`.
3. Synthesize top-level in front-end tool — `compile_fusion`.

### Full Hierarchical Synthesis Flow Using ETMs

Uses block-level info generated **post place-and-route**:
1. Synthesize block (front end) — `compile_fusion`.
2. Implement block (back end) — place and route.
3. Create ETM (back end) — `extract_model`.
4. Synthesize top-level (front end) — `compile_fusion`.

### Example Script

```tcl
# Specify reference libraries
set REF_LIBS ${std_cell}.ndm
lappend REF_LIBS ${block_design}_etm.ndm
create_lib -tech ${TECH_FILE} -ref_libs $REF_LIBS ${DESIGN_NAME}

# Read the RTL design
analyze -format verilog [list $rtl_list]
elaborate ${DESIGN_NAME}

#ETM.ndm in ref_lib is used to link cell instances
set_top_module ${DESIGN_NAME}

# Load UPF for ETM cell instance
load_upf ${block_design}.upf -scope cell_instance

# Read test model for ETM cell instance
read_test_model ${block_design}.mapped.ctl
...
compile_fusion -to initial_opto

# Query commands
# List all macro cell instances
get_cells -hierarchical -filter "is_hard_macro == true"
# ref view name is "timing" for cell instances bound to ETM
get_attribute ${CELL} is_etm_moded_cell
```

### Prechecks for Hierarchical Synthesis Flows

| Command | Purpose |
|---|---|
| `check_design -checks block_ready_for_top` | After block synthesis — is block ready for top-level synthesis |
| `check_design -checks hier_pre_compile` | Before top-level synthesis — are subblocks + top ready for hierarchical flow |

### Providing Block-Level Test Models

Block-level synthesis generates the test model; top-level annotates it:
```tcl
# Generating the test model during block-level synthesis
set_dft_signal ...
set_scan_configuration ...
create_test_protocol ...
compile_fusion -to initial_opto
insert_dft
write_test_model -output block_des.mapped.ctl

# Running top-level synthesis with the block-level test model
read_test_model block_des.mapped.ctl
set_dft_signal ...
set_scan_configuration ...
create_test_protocol ...
compile_fusion -to initial_opto
insert_dft
```

### Specifying Block-Level Power Intent

Required **only for ETM-based hierarchical synthesis** (in the abstract flow
the tool handles UPF constraints automatically).

```tcl
# Top-Level power intent
create_power_domain PD_TOP -include_scope
create_supply_net VDD_AO
...
load_upf block.upf -scope U1
...
connect_supply_net VDD_AO -port U1/VDD_AO
```
```tcl
# Block-level power intent: block.upf
create_power_domain PD_BLK -include_scope
create_power_switch sw1 -domain PD_BLK -input_supply_port {in VDD_AO} -output_supply_port {out VDD_SW}
...
add_port_state sw1/out -state {ON 1.08} -state {OFF off}
...
create_pst pst -supplies {VDD_SW ...}
```

## Abstract Views

An abstract view models the block's gate-level netlist with a **partial**
netlist containing only required interface logic; all register-to-register
logic is discarded. Preserved logic:
- Input port → first register of each timing path, and last register → output port
- Pure combinational input-port-to-output-port paths
- Clock connections to preserved registers; logic from master clock to generated clocks
- Clock trees driving interface registers (incl. any logic in the tree)
- Longest/shortest clock paths from clock ports
- All pins with timing constraints that are part of the interface logic

Abstracts also retain: placement info, timing constraints, clock tree
exceptions, parasitics, transition/case values of dangling pins, power
management cells + UPF constraints, nondefault routing rules and min/max
layer constraints for retained nets.

### Creating Abstract Views

Created at any stage (post-synthesis, placement, opt, CTS, routing, ...).
Ensure top-level scenarios are created and active first.

```tcl
fc_shell> create_abstract
```

| Option | Effect |
|---|---|
| `-timing_level boundary` | Boundary cells only (one level of logic) per boundary port; includes feedthrough data/clock paths; good for fixing top-level DRCs |
| `-timing_level compact` | **Default.** Only critical setup/hold timing paths of interface logic; preferred for top-level closure |
| `-timing_level full_interface` | Full interface-logic timing info; may be required for multiply-instantiated blocks (MIBs) with differing top-level constraints |
| `-blocks {names}` | Create abstracts for specific lower-level blocks |
| `-all_blocks` | Create abstracts for all lower-level blocks |
| `-force_recreate` | Force re-creation even if an abstract already exists (default: tool skips existing) |
| `-include_objects` | Include specific nets/ports/hier pins/leaf pins in a placement or timing abstract |
| `-read_only` | Create a read-only abstract (design view of block stays editable — opposite of default) |
| `-preserve_block_instances false` | Flatten physical hierarchy, retain only relevant logic of lower-level blocks |
| `-target_use planning \| implementation` | Tells the tool the abstract's intended usage; applies appropriate internal settings |
| `-host_options` | Distributed-processing host settings (useful with `-blocks`/`-all_blocks` to cut runtime) |

Default (no `-read_only`): tool creates an **editable** abstract and makes
the block's **design view read-only**.

### Creating Abstracts With Power Information

At the block level:
1. Activate scenarios for power analysis: `set_scenario_status -active true`, plus `-dynamic_power true` and/or `-leakage_power true`.
2. (Optional) Apply switching activity via `read_saif` or `set_switching_activity`.
3. Set `abstract.annotate_power` application option to `true`.
4. `create_abstract`.

Power is stored only for the logic that is **removed**. At the top level,
the tool recomputes power for retained interface logic in context, and uses
stored power for the removed logic. Report with `report_power -blocks`
(`-levels` to control depth across multiple physical-hierarchy levels).

### Creating Abstracts for Signal Electromigration Analysis

Set `abstract.enable_signal_em_analysis` application option to `true` before
running `create_abstract`.

### Creating Abstracts for Minimum Pulse Width (MPW) Analysis

| Application option | Purpose |
|---|---|
| `abstract.keep_min_pulse_width_violation_pins` (default `false`) | Retain clock sinks with MPW violations + their fan-in cells/nets (data paths NOT retained) |
| `abstract.min_pulse_width_violation_slack_limit` | Limit MPW retention to pins within a given slack (preserves near-violating pins too) |

### Handling Multiple Levels of Physical Hierarchy

Before creating an abstract for a block that itself instantiates an
abstract, bind the lower-level blocks to their specific abstracts.

Example hierarchy: `TOP → MID → BOT`.

```tcl
# Abstract for BOT
fc_shell> open_block BOT
fc_shell> create_abstract

# Abstract for MID (binds to BOT's abstract first)
fc_shell> open_block MID
fc_shell> change_abstract -view abstract -references BOT
fc_shell> create_abstract
```

Default: `create_abstract` preserves all physical-hierarchy levels. To
flatten and retain only relevant lower-level logic:
```tcl
fc_shell> open_block MID
fc_shell> create_abstract -preserve_block_instances false
```
Use flattened abstracts for top-level implementation where lower blocks are
read-only — reduces top-level netlist size and simplifies reference-library
management (no need to include lower blocks in top's ref-lib list).

### Reporting Abstract Inclusion Reasons

```tcl
fc_shell> report_abstract_inclusion_reason [get_pins -of_object [get_cells -filter "is_hierarchical==false" -hierarchical *]]
```
Legend: `mv` - MV Logic, `comp` - Compact interface logic, `cell` - Cell
inclusion. Does not report reasons for hierarchical cells/pins. Can be run
from the top level without making the abstract the current block.

### Making Changes to a Block After Creating an Abstract

Default `create_abstract` makes the block's design view **read-only**. To
save subsequent changes:
- `save_block -as` a different block name, or
- Re-create the abstract (`create_abstract` again — auto-saves design view), or
- `remove_abstract` (makes design view editable again; then `save_block`/`save_lib`).

If created with `-read_only`, the design view stays editable and you can
save directly:
```tcl
fc_shell> create_abstract -read_only
fc_shell> change_link [get_cells U25] AND2
fc_shell> save_block
```

## Frame Views and Top-Level Linking

### Creating a Frame View

Every abstract view needs a corresponding frame view for top-level routing
(including virtual routing).
```tcl
fc_shell> create_frame
```
`create_frame` extracts blockage/pin/via info from the design view. Save the
design library afterward with `save_lib`.

### Linking to Abstract Views at the Top-Level

The design library containing a lower block's abstract view must be a
reference library of the top level.
```tcl
current_block TOP
set_ref_libs -add ../BLK1/BLK1.nib
set_ref_libs -add ../BLK2/BLK2.nib
```
Report current reference libraries: `report_ref_libs`.

**Default link precedence** when a lower-level block has multiple views:
1. Abstract view
2. Design view
3. Frame view
4. Outline view

### Changing the Block From Abstract to Design View

When switching, remove existing constraints and reapply full-chip timing
constraints:
```tcl
fc_shell> remove_scenarios -all
fc_shell> remove_modes -all
fc_shell> remove_corners -all
fc_shell> change_abstract -view design -references BLK1
fc_shell> source full_chip_scenario_creation.tcl
```
If a block's abstract view changed in its design library, reload with
`change_abstract -reload`. Report what a design links to:
`report_abstracts`. See SolvNet 2436119, "Setting Up Designs for
Hierarchical Place and Route" for more on ref-lib/linking setup.

### Linking to Subblocks With Multiple Labels

Use `save_block -as blockName/labelName` or `-label labelName` to tag a
unique label per saved version of a block. By default the top level links
to lower-level blocks sharing the same label.

```tcl
# Link to the PostCompile label of BLOCK1 and BLOCK2
fc_shell> set_label_switch_list -reference {BLOCK1 BLOCK2} PostCompile

# PostCompile has higher priority than PreCompile for ANY subblock
fc_shell> set_label_switch_list {PostCompile PreCompile}
```
After updating the switch list, relink with `link_block -rebind`. Notes:
- If none of the switch-list labels exist in a subblock (or the list is
  empty), the tool links to whatever label it was previously linked to.
- If all labels were removed for a subblock, it links to its parent block's
  label.

### Specifying the Editability of Blocks From the Top-Level

```tcl
fc_shell> set_editability -blocks [get_blocks -hierarchical] -value false
```
Scope options: `-blocks` (specific), `-from_level` / `-to_level` (range of
physical-hierarchy levels). For read-only-abstract top-level flows,
explicitly set lower blocks read-only after linking (example above).

Editability settings are **not** propagated automatically by:
- `change_abstract -lib`
- `link_block -rebind -force`
- `set_reference`

To retain editability across a lib/block-name change, set
`design.preserve_reference_editability` to `true` beforehand.
`save_block` persists editability settings.

## Top-Level Closure With Abstracts / ETMs

### Preparing for Top-Level Closure With Abstracts

- Split chip-level constraints into top/block level: `split_constraints`.
- Map top/block relationship for modes, corners, clocks: `set_block_to_top_map`.
- Promote ideal clock latencies (CCD/clock-gate estimation effects not
  visible at top otherwise):
  `promote_clock_data -latency_offset -auto_clock connected`
- Promote clock-tree balance points from lower levels if top exceptions
  don't include them:
  `promote_clock_data -auto_clock connected -balance_points`
- Promote block-level CCD-derived median clock latencies as balance-point
  delays: `promote_clock_data -auto_clock connected -port_latency`
- Promote clock-mesh annotations (transitions/delays):
  `promote_clock_data -mesh_annotations`
- Promote clock data for one specific top clock (also promotes
  clock-independent exceptions; warns if unmapped):
  `promote_clock_data -clocks {top_clock} -port_latency`
- Force-promote despite some unmapped modes/corners/clocks (errors on the
  unmapped ones): `promote_clock_data -balance_points -force`
- Apply top-level UPF constraints generated via `split_constraints` — tool
  promotes required UPF constraints from lower blocks automatically.

### Checking Designs With Abstracts for Top-Level-Closure Issues

```tcl
fc_shell> create_ems_database check_hier.ems
fc_shell> check_hier_design -stage timing
fc_shell> save_ems_database
```

| Option | Effect |
|---|---|
| `-reference <refs>` | Limit check scope (default: all references in physical hierarchy) |
| `-stage timing` | (Default) timing-related checks only |
| `-stage pre_placement` | Timing + preplacement checks |
| `-stage pre_compile_tho` | Preplacement + THO checks; reports compile-THO (final_opto) feasibility |
| `-stage pre_route_tho` | Preroute + THO checks; reports preroute-THO feasibility |

Set `abstract.check_constraints_consistency` to `true` before running to
enable top-vs-block constraint consistency checking. `create_abstract`
auto-saves a predetermined list of timer application-option settings that
`check_hier_design` compares against the block design — includes
`time.case_analysis_propagate_through_icg`,
`time.case_analysis_sequential_propagation`,
`time.clock_gating_propagate_enable`, `time.clock_gating_user_setting_only`,
`time.clock_marking`, `time.clock_reconvergence_pessimism`,
`time.create_clock_no_input_delay`, `time.crpr_remove_clock_to_data_crp`,
`time.delay_calc_waveform_analysis_mode`, `time.delay_calculation_style`,
`time.disable_case_analysis_ti_hi_lo`, `time.disable_clock_gating_checks`,
`time.disable_cond_default_arcs`, `time.disable_internal_inout_net_arcs`,
`time.disable_recovery_removal_checks`, `time.edge_specific_source_latency`,
`time.enable_auto_mux_clock_exclusivity`, `time.enable_ccs_rcv_cap`,
`time.enable_clock_propagation_through_preset_clear`,
`time.enable_clock_propagation_through_three_state_enable_pins`,
`time.enable_clock_to_data_analysis`, `time.enable_non_sequential_checks`,
`time.enable_preset_clear_arcs`, `time.enable_si_timing_windows`,
`time.gclock_source_network_num_master_registers`,
`time.special_path_group_precedence`,
`time.use_lib_cell_generated_clock_name`,
`time.use_special_default_path_groups`.

Equivalent checks are also reachable via `check_design`:

| Command | Checks performed |
|---|---|
| `check_design -checks hier_timing` | Timing checks specific to top-level closure |
| `check_design -checks timing` | All timing checks (incl. top-level-closure-specific) |
| `check_design -checks hier_preplacement` | Preplacement checks specific to top-level closure |
| `check_design -checks preplacement` | All preplacement checks (incl. top-level-closure-specific) |

View either command's EMS database output in the GUI message browser, or in
ASCII via `report_ems_database`.

### Handling Design Data Using the Early Data Check Manager

Policies applicable to hierarchical checks: **Error** (issue error, no
mitigation), **Tolerate** (predictable assumptions, no design/setup change),
**Repair** (mitigate + record, may change design/setup), **Strict**
(error → tolerate → repair, first supported), **Lenient** (repair →
tolerate → error, first supported). Use Strict for all checks in the real
implementation flow; error toleration/repair is meant for early exploration.

**Prerequisites for repairs that need frame recreation** (run `save_lib` to
persist the frame afterward):
```tcl
open_lib top.nlib -ref_libs_for_edit
set_editability -blocks <> -value true
```
Missing editability → `check_hier_design` issues **TL-170**. Repairs are
only supported on subblocks linked via **read-only** abstracts (not
editable abstracts) — this keeps repair work from merging into the real
design view; for editable top-level design views, repair continues to work.

**Table 69 — Top-Level Closure Checks** (References: BOT = bottom-level,
MID = intermediate level instantiating BOT, TOP = top level instantiating MID):

| Check | What it checks | Repair strategy | Policies | References |
|---|---|---|---|---|
| `hier.block.missing_frame_view` | Frame view missing for a hier block | Re-create frame view from bound view | error, tolerate, repair | MID, BOT |
| `hier.block.reference_missing_port_location` | Physical-hierarchy boundary pin location missing | Assign a location based on connectivity | error, tolerate, repair | MID, BOT |
| `hier.block.reference_port_outside_boundary` | Boundary pin is outside physical-hierarchy boundary | Reassign location based on connectivity | error, tolerate, repair | MID, BOT |
| `hier.block.reference_missing_port` | Port missing in physical-hierarchy reference | Create missing port in reference block + update location | error, tolerate, repair | MID, BOT |
| `hier.block.instance_bound_to_frame` | Physical-hierarchy instance bound to a frame view | — | error, tolerate | TOP |
| `hier.block.instance_with_design_type_macro` | Physical-hierarchy instance bound to a macro | — | error, tolerate | TOP |
| `hier.top.estimated_corner` | Estimated corner is at top level | — | error, tolerate | TOP |
| `hier.block.missing_leaf_cell_location` | Leaf cell location missing | Assign approximate in-boundary location (legality not considered) | error, tolerate, repair | MID, BOT |
| `hier.block.leaf_cell_outside_boundary` | Leaf cell location outside physical-hierarchy boundary | Reassign to nearest in-boundary location (legality not considered) | error, tolerate, repair | MID, BOT |
| `hier.block.missing_child_block_instance_location` | Child physical-hierarchy instance location missing in a block | Assign approximate location based on connectivity (overlap removal not considered) | error, tolerate, repair | MID |
| `hier.block.child_block_instance_outside_boundary` | Child physical-hierarchy instance outside block boundary | Move subblock to nearest in-boundary location (overlap removal not considered) | error, tolerate, repair | MID |
| `hier.block.port_mismatch_between_views` | Port mismatch between views of a physical hierarchy | Bound view treated as golden; frame view recreated to match | error, tolerate, repair | MID, BOT |
| `hier.block.missing_design_view_for_abs` | Design view missing for an abstract | — | error, tolerate | MID, BOT |
| `hier.block.instance_unlinked` | Physical-hierarchy reference not linked properly due to view change (frame/ETM → abstract/design) | — | error | TOP |
| `hier.block.abstract_type_non_timing` | Abstract type is not timing | — | error | MID, BOT |
| `hier.block.abstract_target_use_non_implementation` | Abstract's target_use is not implementation | — | error | MID, BOT |
| `hier.block.missing_core_area` | Core area missing for a physical hierarchy | — | error | MID, BOT |
| `hier.block.unmapped_logic` | Unmapped logic present in physical hierarchy | — | error | MID, BOT |

#### Setting / Reporting Early Data Check Policy

```tcl
fc_shell> set_early_data_check_policy -checks <list|*> -policy <error|tolerate|repair|strict|lenient> [-strategy <s>] [-references <refs>]
```
- `strict`: first-matching in order error → tolerate → repair.
- `lenient`: first-matching in order repair → tolerate → error.
- `-policy if_not_exists <policy>`: only set if the design has no policy set yet.
- `-strategy` not applicable to hierarchical checks.
- If only `-policy` given (no `-checks`), only `strict`/`lenient` are supported.

```tcl
fc_shell> report_early_data_checks -policy [-hierarchical]
fc_shell> report_early_data_checks -checks <list|*> [-hierarchical]
fc_shell> report_early_data_checks -verbose [-hierarchical]
fc_shell> report_early_data_checks -hierarchical
fc_shell> report_hier_check_description
fc_shell> get_early_data_check_records -hierarchical
fc_shell> get_early_data_check_records -filter "checked_object_class==port"
```
`report_hier_check_description` maps top-level error/warning IDs (e.g.
TL-101/TL-401/TL-501) to their check names — use it to find which check
name corresponds to an error you're seeing. `get_early_data_check_records`
output format: `check_name@object`.

### Performing Top-Level Closure With Abstract Views

Two supported orderings:
1. **Sequential**: finish block-level flow (synthesis/placement/opt, CTS,
   routing, postroute opt) → produce abstract+frame views → then run
   top-level flow.
2. **Parallel**: run block-level and top-level flows concurrently, each
   through synthesis/placement/opt, CTS, routing, postroute opt.

Using abstracts at the top level, you can run top-level synthesis,
placement, optimization, CTS, routing, and postroute optimization with the
same commands used at block level. The tool does **not** modify abstracts
during top-level closure — so use **read-only** abstracts.

### Creating ETMs and ETM Cell Libraries

Three ways to create ETMs / combine with physical info:

**1. In Fusion Compiler directly** (creates ETM + cell library together):
```tcl
open block.nlib:block.design
create_frame <options>        ;# extract_model needs Frame for library preparation
set_pt_options -pt_exec_path <> -work_dir ETM_work_dir -post_link_script <tcl script with extract_model variables>
# To use StarRC for parasitic extraction
set_app_options -name extract.starrc_mode -value true
set_starrc_options -config <starrc_config_file>
extract_model
```
Output location: `[pwd]/ETM_Lib_work_dir/block_name/label_name/` (labelled
blocks) or `[pwd]/ETM_Lib_work_dir/block_name/` (non-labelled).

**2. In PrimeTime** (one ETM per mode/corner scenario):
```tcl
read_verilog ./AMS_BLK.v
link
read_parasitics ./AMS_BLK.spef
load_upf ./AMD_BLK.upf
set extract_model_include_upf_data true
source m1_constraints.tcl
source c3_constraints.tcl
set extract_model_with_clock_latency_arcs true
set extract_model_clock_latency_arcs_include_all_registers false
extract_model -library_cell -format db -output AMS_BLK_m1_c3
```

**3. In Library Manager** (combine ETMs + physical info into a cell library):
```tcl
create_workspace -flow etm_moded AMS_BLK
read_ndm -views frame AMS_BLK.ndm
read_db -mode_label m1 AMS_BLK_m1_c1.db
read_db -mode_label m1 AMS_BLK_m1_c2.db
read_db -mode_label m1 AMS_BLK_m1_c3.db
read_db -mode_label m2 AMS_BLK_m2_c1.db
read_db -mode_label m2 AMS_BLK_m2_c2.db
read_db -mode_label m2 AMS_BLK_m2_c3.db
check_workspace
commit_workspace -output AMS_BLK_ETM.ndm
```
Physical data for the cell library can alternatively come from
`read_lef`, `read_gds`, or `read_oasis`.

### Linking to ETMs at the Top Level

```tcl
lappend nt_ref_lib "AMS_BLK_ETM.ndm"
create_lib -technology tech.tf -ref_libs $nt_ref_lib TOP
```
A multi-mode ETM is a **moded ETM** — a cell instance linking to it must set
its mode:
```tcl
current_mode m1
set_cell_mode m1 U1
```
If no mode is set for a cell linking to a moded ETM, timing arcs, timing
checks, generated clocks, and case values are not activated. Report modes:
`report_cell_modes`.

Switch a cell instance between abstract and ETM view with `set_reference`:
```tcl
set_reference -block AMS_BLK_ETM.ndm:AMS_BLK.timing U1   ;# abstract -> ETM
set_reference -block AMS_BLK.ndm:AMS_BLK.abstract U1     ;# ETM -> abstract
```
Reapply top-level timing constraints after switching.

### Performing Top-Level Closure With ETMs

Before using ETMs at the top level:
- Apply top-level-only timing constraints; if ETM cells have internal
  clocks, reapply clock definitions from the top level, and avoid
  cross-boundary exceptions referencing objects inside blocks.
- Apply UPF:
  1. Generate block-level UPF per block design via `save_upf`.
  2. At the top: `load_upf -scope <instance_name> block.upf` for each
     ETM-represented instance, then `load_upf top.upf`.
- Apply top-level placement constraints/settings (e.g. hard keepout margins).

With ETMs at the top level, synthesis, top-level placement, optimization,
CTS, routing, and postroute optimization use the same block-level commands.

## Transparent Hierarchy Optimization (THO)

THO lets the tool transparently optimize top-level and subblocks
concurrently while honoring physical block boundaries, using advanced
optimization (CCD, AWP, PrimeTime delay calc, etc.). Subblock shape/physical
hierarchy is unchanged; pin locations are honored by default (optionally
reassignable). Enables hierarchical signoff STA/extraction without
flattening, and eases late ECOs. Available during `compile_fusion`
final_opto stage, and during `route_opt`/`hyper_route_opt`.

Flow steps: Accessing Libraries Before Enabling THO → Setting up THO →
Performing THO During `compile_fusion` final_opto Stage → Rebudgeting After
`compile_fusion` → Performing THO During `route_opt`/`hyper_route_opt`.

### Accessing Libraries Before Enabling THO

- Open all subblock libraries in edit mode: open the parent library with
  `open_lib ... -ref_libs_for_edit`.
- Block design views must be editable.

### Setting Up THO

You need design views (switch from abstract via "Changing the Block From
Abstract to Design View", above).

1. Propagate CCD useful-skew/latency offsets from block clock pins to
   top-level context — happens automatically via `init_hier_optimization`.
   By default only *connected* clock data is promoted; customize via the
   `top_level.tho_block_to_top_map_auto_clock` application option. Existing
   `set_block_to_top_map` mappings are honored; the rule applies only to
   unmapped clocks.
2. Enable editing on blocks to optimize:
```tcl
fc_shell> set_editability -blocks {list of blocks} -value true
```
3. Verify editability:
```tcl
fc_shell> report_editability -blocks [get_blocks -hierarchical]
```
4. For distributed processing of congestion updates, RDE calcs, and
   ECO-routing inside subblocks during THO:
```tcl
fc_shell> set_host_options -name for_tho -num_processes 4 -max_cores 16 \
    -submit_command [list qsub -P queue -pe mt 16 -l mem_free=100G -cwd]
fc_shell> set_hierarchy_options -host_option for_tho -blocks {list of blocks}
```
   (Without host options, subblock operations run serially in the main process.)
5. `-optimize_interface_only` on `set_hierarchy_options`: `true` opens only
   interface logic for optimization; `false` opens the whole subblock logic.
6. `-optimize_shared_logic` on `set_hierarchy_options`: `unrestricted` opens
   logic shared between interface and reg-to-reg paths; `none` keeps it closed.
7. Report hierarchy options: `report_hierarchy_options`.
8. Enable THO: `init_hier_optimization` (options differ by stage — see below).

### Performing THO During compile_fusion final_opto Stage

Ensures inter-block and block-top paths are optimized as if flat, so CCD can
fully address violations on those paths. `final_opto` is the last opt step
— fixes setup/hold, reduces power, minimizes area, resolves DRCs, improves
routability.
```tcl
fc_shell> init_hier_optimization -flow pre_route
fc_shell> compile_fusion -from final_opto -to final_opto
fc_shell> commit_hier_optimization
```

### Rebudgeting After compile_fusion

Block interface timing changes after THO (optimized against top-level
picture) — regenerate block timing constraints before `clock_opt`, since CCD
useful-skew balance-point offsets may have changed and need to be made
block-context-specific for CTS.
```tcl
fc_shell> set budget_instances "u1/a/i1 u1/b/i2 ..."
fc_shell> set_budget_options -reset -all
fc_shell> set_budget_options -add_blocks $budget_instances
fc_shell> set_app_options -list { plan.budget.use_ccd_latency true }
fc_shell> set_app_options -list { plan.budget.write_hold_budgets false }
fc_shell> set_app_options -list { plan.budget.estimate_timing_mode false }
fc_shell> compute_budget_constraints -setup_delay -latency_targets actual -balance false -boundary
fc_shell> write_budgets -output budgets-post-compile -force -nosplit -include_balance_points -include_pin_latency
```

### Performing THO During route_opt or hyper_route_opt

Best optimization potential (whole design optimized). ECO routing after
optimization runs on all subblocks open for editing.
```tcl
fc_shell> init_hier_optimization -flow post_route
fc_shell> route_opt or hyper_route_opt
fc_shell> commit_hier_optimization
```
Parallelize post-`route_opt` ECO routing using the host-options setup from
"Setting Up THO" above.

## Key Commands Reference

| Command / Option | Description |
|---|---|
| `create_lib -technology -ref_libs` | Create a design library with ref libs |
| `analyze -format verilog` | Read RTL |
| `elaborate` | Elaborate the design |
| `set_top_module` | Set/link the top module |
| `load_upf` | Load UPF power intent (`-scope cell_instance` / `-scope <instance_name>` for block-level UPF at top) |
| `read_sdc` | Read SDC constraints |
| `set_budget_options -add_blocks \| -reset -all` | Configure budget blocks for partitioning/rebudgeting |
| `split_constraints` | Split full-chip constraints into top/block constraints |
| `copy_lib -to_lib -no_design` | Create an empty subblock design library |
| `set_attribute -name use_hier_ref_libs -value true` | Enable hierarchical ref-lib use on a subblock library |
| `save_lib -all` | Save all open libraries |
| `commit_block -library` | Commit a subblock design partition |
| `set_constraint_mapping_file` | Point to the split-constraints mapfile |
| `load_block_constraints -all_blocks -type SDC\|UPF\|CLKNET` | Load split block constraints |
| `compile_fusion -to / -from <stage>` | Run synthesis/optimization up to or from a named stage (e.g. `logic_opto`, `initial_map`, `initial_opto`, `initial_place`, `final_opto`) |
| `create_placement -floorplan -use_seed_locs` | Incremental top-level-only placement |
| `set_dft_signal`, `set_scan_configuration`, `create_test_protocol` | DFT setup |
| `insert_dft` | Insert DFT logic |
| `write_test_model -output <file>` | Write block test model (CTL) |
| `read_test_model <file>` | Read a block test model at top level |
| `create_abstract [-timing_level boundary\|compact\|full_interface] [-blocks] [-all_blocks] [-force_recreate] [-include_objects] [-read_only] [-preserve_block_instances false] [-target_use planning\|implementation] [-host_options]` | Create an abstract view |
| `create_frame` | Create a frame view |
| `save_block -as <name> [/label]` / `-label` | Save a block, optionally with a unique label |
| `remove_abstract` | Remove abstract, restoring editable design view |
| `change_link` | Change a cell's link (e.g. ECO-style gate swap) |
| `set_ref_libs -add` | Add a reference library to the current block |
| `report_ref_libs` | Report reference libraries |
| `change_abstract -view design\|abstract -references <blk>` / `-reload` / `-lib` | Switch a block's linked view, or reload abstract |
| `report_abstracts` | Report which views the design links to |
| `set_label_switch_list [-reference {blocks}] {labels}` | Set label precedence for linking subblocks |
| `link_block -rebind [-force]` | Relink a block (e.g. after label switch list update) |
| `set_editability -blocks <> \| [get_blocks -hierarchical] -value true\|false [-from_level] [-to_level]` | Control block editability from the top level |
| `report_editability -blocks` | Report block editability |
| `set_reference -block <lib:view> <instance>` | Switch a cell instance between abstract and ETM (or other view) |
| `set_cell_mode <mode> <instance>` | Set required mode for an instance linked to a moded ETM |
| `current_mode <mode>` | Set current mode context |
| `report_cell_modes` | Report cell modes |
| `promote_clock_data -latency_offset \| -balance_points \| -port_latency \| -mesh_annotations [-auto_clock connected] [-clocks {..}] [-force]` | Promote block-level clock data to top level |
| `set_block_to_top_map` | Map top-level to block-level modes/corners/clocks |
| `check_hier_design -stage timing\|pre_placement\|pre_compile_tho\|pre_route_tho [-reference]` | Hierarchical top-level-closure checks |
| `check_design -checks block_ready_for_top \| hier_pre_compile \| hier_timing \| timing \| hier_preplacement \| preplacement` | Design readiness / closure checks |
| `create_ems_database` / `save_ems_database` / `report_ems_database` | EMS (enhanced messaging system) database for check results |
| `set_early_data_check_policy -checks -policy error\|tolerate\|repair\|strict\|lenient [if_not_exists] [-strategy] [-references]` | Configure early data check policy |
| `report_early_data_checks -policy \| -checks \| -verbose [-hierarchical]` | Report early data check config/records |
| `report_hier_check_description` | Map top-level error IDs to check names |
| `get_early_data_check_records -hierarchical [-filter "checked_object_class==..."]` | Dump check records (`check_name@object`) |
| `report_abstract_inclusion_reason [objects]` | Explain why objects are included in an abstract |
| `extract_model [-library_cell] [-format db] [-output <name>]` | Generate an ETM (PrimeTime or Fusion Compiler) |
| `set_pt_options -pt_exec_path -work_dir -post_link_script` | Configure PrimeTime options for in-FC `extract_model` |
| `set_app_options -name extract.starrc_mode -value true` | Use StarRC for parasitics during ETM creation |
| `set_starrc_options -config` | StarRC config for ETM creation |
| `read_ndm -views frame` | Read a block's frame view (for ETM cell library physical data) |
| `read_lef` / `read_gds` / `read_oasis` | Alternative physical-data sources for ETM cell libraries |
| `create_workspace -flow etm_moded` / `read_db -mode_label` / `check_workspace` / `commit_workspace -output` | Library Manager ETM cell-library build flow |
| `init_hier_optimization -flow pre_route\|post_route` | Enable THO for a given flow stage |
| `commit_hier_optimization` | Commit THO results |
| `set_hierarchy_options -host_option -blocks -optimize_interface_only -optimize_shared_logic unrestricted\|none` | Configure per-block THO behavior |
| `report_hierarchy_options` | Report THO hierarchy option settings |
| `set_host_options -name -num_processes -max_cores -submit_command` | Configure distributed-processing host for THO/abstracts |
| `compute_budget_constraints -setup_delay -latency_targets actual -balance false -boundary` | Compute post-THO rebudget constraints |
| `write_budgets -output -force -nosplit -include_balance_points -include_pin_latency` | Write updated block budgets |

## Gotchas / Notes

- **UPF handling differs by flow**: in the abstract flow, UPF constraints
  for subblocks are handled automatically by the tool; in the ETM flow, you
  must manually provide/load block-level UPF at the top level.
- **Abstract read-only semantics are inverted from what you might expect**:
  default `create_abstract` (no `-read_only`) creates an *editable* abstract
  but makes the block's *design view* read-only. `-read_only` flips this —
  abstract is read-only, design view stays editable.
- Using `-blocks`/`-all_blocks` with `create_abstract`, the tool does **not**
  re-create an abstract that already exists unless you pass
  `-force_recreate`.
- `report_abstract_inclusion_reason` does **not** report reasons for
  hierarchical cells or pins on hierarchical cells.
- Default link precedence at the top level is Abstract > Design > Frame >
  Outline view — if you expect a design view to link and an abstract
  exists, the abstract wins unless you explicitly `change_abstract -view design`.
- `change_abstract -lib`, `link_block -rebind -force`, and `set_reference`
  do **not** propagate editability settings to the new reference by default
  — set `design.preserve_reference_editability` to `true` first if you need
  that preserved.
- Repairs under the Early Data Check Manager are only supported for
  subblocks linked via **read-only abstracts**, not editable abstracts —
  this is intentional so repair work targeting top-level exploration never
  silently merges into the real design view.
- Missing editability during a required repair triggers error **TL-170**
  from `check_hier_design`.
- `-strategy` is explicitly **not applicable** to the hierarchical checks in
  `set_early_data_check_policy`.
- If you specify only `-policy` (no `-checks`) to `set_early_data_check_policy`,
  only `strict`/`lenient` policy types are supported — not the raw
  `error`/`tolerate`/`repair` values.
- Block-level power intent (UPF) specification is required **only** for
  ETM-based hierarchical synthesis — not needed in the abstract flow.
- THO does **not** change subblock shape or physical hierarchy — it
  optimizes logic within boundaries, not the boundaries themselves.
- After running THO via `compile_fusion`, block interface timing changes
  relative to standalone block implementation — you must regenerate/rebudget
  block timing constraints before continuing with `clock_opt` at the block
  level, since CCD balance-point offsets may need to become
  block-context-specific again for CTS.
- Without explicit `set_host_options`/`set_hierarchy_options` host
  assignment, THO subblock operations (congestion updates, RDE, ECO-routing)
  run **serially** in the main process rather than in parallel.
- For top-level closure with abstracts, the tool currently does **not**
  allow changes within abstracts during top-level closure — hence the
  recommendation to use read-only abstracts for that flow.
- A moded ETM cell instance with no mode explicitly set via `set_cell_mode`
  will **not** have its timing arcs, timing checks, generated clocks, or
  case values activated.
- Always reapply top-level timing constraints after switching a cell
  instance between its abstract view and its ETM (`set_reference`), in
  either direction.
