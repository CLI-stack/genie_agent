---
name: fc-eco-flow-reference
description: >
  Use when recalling native Synopsys Fusion Compiler (fc_shell) ECO commands or
  concepts — spare cells, freeze silicon ECO, signoff/incremental signoff ECO,
  ECO Fusion flow, group repeaters, variant cell swapping, or fixing
  multivoltage (buffer/diode) violations. Trigger phrases: "how do I add spare
  cells in FC", "place_eco_cells options", "add_group_repeaters syntax",
  "fix_mv_design", "freeze silicon ECO flow", "ECO Fusion power integrity",
  "eco_netlist command", "variant cell swapping in group repeaters". Covers
  native FC ECO commands/options, not this project's custom automation.
allowed-tools: Read, Grep, Glob
---

# Fusion Compiler ECO Flow — Command Reference

Source: Synopsys Fusion Compiler User Guide Y-2026.03, Chapter 18 "ECO Flow"
(generic/freeze-silicon/signoff/incremental-signoff ECO, ECO Fusion, ECO Fusion
power integrity, RTL mismatch resolution, spare cells, group repeaters, variant
cells, multivoltage violation fixing).

**Not the same thing as this project's `eco-context` skill / `eco_orchestrator`
agent.** Those implement this repo's own custom multi-phase AI ECO automation
(STUDY/APPLY/ROUND/FINAL state machine, RTL diff analysis, FM verification,
etc.) built on top of — or alongside — the native Fusion Compiler commands
documented here. This skill is a pure cheat sheet for the underlying `fc_shell`
ECO commands themselves.

## ECO Flow Types

| Flow | When to use | Key steps / commands |
|------|-------------|------------------------|
| **Generic ECO** (timing or functional, unconstrained) | Design not yet taped out; free to add/move/delete cells | 1. Edit netlist (`eco_netlist` or netlist editing commands) → 2. `place_eco_cells` → 3. Insert filler cells (`create_stdcell_fillers`, use `-post_eco` to speed up DRC) → 4. `route_eco` or manual reroute |
| **Freeze Silicon ECO** | Design taped out; can only change metal/via masks; block must contain spare cells | 1. Set `design.eco_freeze_silicon_mode = true` → 2. Edit netlist (`eco_netlist`/editing commands) → 3. `check_freeze_silicon` → 4. `place_freeze_silicon` (auto) or `map_freeze_silicon` (manual) → 5. `route_eco` or manual reroute |
| **Signoff ECO** | PrimeTime finds timing/DRC violations after FC place & route, or PT does power/area recovery | PT generates an ECO change-list file (Tcl) → source it in FC → `place_eco_cells -legalize_mode minimum_physical_impact -eco_changed_cells -legalize_only -displacement_threshold 10` → insert fillers → `route_eco` |
| **Incremental Signoff ECO** | Multiple PT↔FC iterations needed to hit QoR; want faster turnaround than full signoff ECO each time | `record_signoff_eco_changes -start -input pt_eco.tcl` → (optional extra timing-only edits) → `place_eco_cells` → `route_eco` → `record_signoff_eco_changes -stop`. Generates incremental data for StarRC incremental extraction + PT incremental timing/ECO. Functional ECO changes during tracking stop the tracking. |
| **ECO Fusion Flow** | Use PT physically-aware ECO + StarRC in-design signoff extraction from inside FC, to fix timing/DRC and improve area/power late in implementation | `set_pt_options` (PT exec + host options) → configure StarRC (`extract.starrc_mode`, `set_starrc_options -config`) → `eco_opt` (fixes timing/DRC, removes redundant buffers, improves power; or `-write_change_file_only` to just emit a change file) → `check_pt_qor` → use `check_consistency_settings` to compare FC vs PT timing settings |
| **ECO Fusion Power Integrity Flow** | Fix power-integrity (voltage-drop) issues found via RedHawk Fusion rail analysis | Set `rail.database` app option → `analyze_rail -voltage_drop dynamic_vcd\|dynamic_vectorless` → `set_pt_options` → `eco_opt -type power_integrity` (downsizes aggressor cells; requires non-critical aggressors + smaller library cell variants without `dont_use`/`dont_touch`) |

## Spare Cells

Freeze silicon ECO requires spare cells already in the block. Three ways to add them:

### Manually instantiating spare cells
- Instantiate in Verilog netlist, or add via netlist editing commands (`create_cell`, `connect_pins`, etc.)
- Distribute evenly through the hierarchy; tie unused inputs to power/ground
- Tool auto-recognizes a cell as "spare" if: not physical-only, all non-clock inputs are unconnected/tied to constant, all outputs unconnected
- If instantiated into an already placed/legalized block:
  ```tcl
  spread_spare_cells   ;# -cells | -voltage_areas, -boundary, -ignore_blockage_types,
                        ;# -random_distribution, -density_aware_ratio
  place_eco_cells -legalize_only -cells <spare_cells>
  ```

### Automatically adding spare cells (after placement/optimization)
```tcl
# Same count of each lib cell
add_spare_cells -cell_name spare -lib_cell {AND2 OR2} -num_instances 250

# Different counts per lib cell
add_spare_cells -cell_name spare -num_cells {NAND2 200 NOR 150}

# Within a repeated placement window
add_spare_cells -cell_name spare -lib_cell {AND2 OR2} -num_instances 15 \
  -repetitive_window {20 20}
add_spare_cells -cell_name spare -num_cells {NAND2 20 NOR 15} \
  -repetitive_window {25 20}

place_eco_cells -legalize_only -cells <spare_cells>
```
Distribution control options: `-hier_cell` (within a hier block), `-boundary` (bbox), `-voltage_areas`, `-ignore_blockage_types`, `-random_distribution`, `-density_aware_ratio` (e.g. 80 → 80% density-aware, 20% random), `-input_pin_connect_type {tie_low|tie_high|open}`.

### Adding programmable spare cells (gate-array filler / chip-finishing stage)
```tcl
# Map standard cells to a programmable spare cell via matching psc_type_id
set_attribute [get_lib_cells fill_lib/fill1x] psc_type_id 1
set_attribute [get_lib_cells stdcell_lib/BUF1] psc_type_id 1
set_attribute [get_lib_cells stdcell_lib/INV1] psc_type_id 1
set_attribute [get_lib_cells fill_lib/fill2x] psc_type_id 2
set_attribute [get_lib_cells stdcell_lib/NAND2] psc_type_id 2
set_attribute [get_lib_cells stdcell_lib/NOR2] psc_type_id 2

create_stdcell_fillers -lib_cells {fill_lib/fill1x fill_lib/fill2x}
```
During ECO, FC swaps an ECO cell with a programmable spare cell based on `psc_type_id`, cell width, and voltage area; a removed ECO cell's programmable spare cell can be reused.

### Placing/mapping ECO cells to spare cells (freeze silicon)
```tcl
place_freeze_silicon -cells {ECO1 ECO2 ECO3}
```
- `-no_spare_cell_swapping` — place by target spare cell location but don't map yet (QoR analysis first)
- `-map_spare_cells_only` — map spare cells already placed by their target
- `-write_map_file` — emit an editable ECO-cell→spare-cell mapping file, then apply with `map_freeze_silicon`
- `-min_filler_distance` — min distance between ECO cells mapped to programmable filler cells
- `set_programmable_spare_cell_mapping_rule` (+ `report_programmable_spare_cell_mapping_rule`) — control overlap of spare cells/PG nets, splitting/merging of multi-/single-height spares, type compatibility
- Manual single mapping: `map_freeze_silicon -eco_cell ECO1 -spare_cell spare_1`, or `-map_file <file>` (format: `ECO_cell_1 spare_cell_1 ECO_cell_2 spare_cell_2 ...`)
- `-filler_map_strategy {pack_left|pack_right|pack_top|pack_bottom|closest}` (mutually exclusive with `-map_file`)
- `-advanced_nodes` — for advanced-node mapping control/debuggability (mutually exclusive with `-filler_map_strategy` and `-map_file`); `-skip_rule_check` only valid with `-advanced_nodes`
- Logically-equivalent (LEQ) spare mapping when no exact-named spare cell exists:
  ```tcl
  check_freeze_silicon                      ;# find ECO cells w/o matching spare
  create_freeze_silicon_leq_change_list -cells <cells> -output leq_changes.tcl
  source leq_changes.tcl                    ;# after reviewing/editing
  ```

## Group Repeaters

### Prerequisite check
```tcl
place_group_repeaters -cells|-repeater_groups [-lib_cell_input] [-lib_cell_output] -check_prerequisites
add_group_repeaters   -nets|-bundles         [-lib_cell_input] [-lib_cell_output] -check_prerequisites
```
Validates: site rows present, one driver per net, pin/port locations assigned, standard cells placed, supernets routed, route-end proximity (≤5 µm) to driver/load, route/net consistency, vias created, repeaters have a physical lib cell.
```tcl
add_group_repeaters -bundles bundle_wo_load -lib_cell ref_lib1/libCell1 \
  -lib_cell_input A -lib_cell_output X -repeater_distance 10 -check_prerequisite
# Error: The net net_wo_load does not have loads. (ECO-329)
```

### Defining / grouping repeaters
```tcl
set_repeater_group -group_id group_id -check_connection \
  [-cells cell_list] [-cutline {{{x1 y} {x2 y}} | {{x y1} {x y2}}}] \
  [-driver_group_id group_id] [-path_drivers pin_port_list] \
  [-path_loads pin_port_list] [-override] [-lib_cell_input string] \
  [-lib_cell_output string] [-clear]

create_repeater_groups -supernets supernet_list | -supernet_bundles supernet_bundle_list | \
  -cells cell_list -lib_cells lib_cell_list [-lib_cell_input lib_pin] \
  [-lib_cell_output lib_pin] [-group_pin_spacing spacing] [-ignore_pin_layers]
```

### Constraints
```tcl
set_repeater_group_constraints -type type_list \
  [-horizontal_repeater_spacing spacing] [-vertical_repeater_spacing spacing] \
  [-layer_cutting_distance layer_scale_list]
report_repeater_group_constraints
remove_repeater_group_constraints -type type_list
```
(`set_repeater_group_constraints` has lower priority than the same options on `add_group_repeaters`/`place_group_repeaters`.)

### Voltage-area-aware repeaters
```tcl
add_group_repeaters -lib_cell <lib_cell> -va_aware                                   ;# single-rail only
add_group_repeaters -lib_cell <default_lib_cell> \
  -voltage_area_specific_lib_cell {{VA1 libcell1} {VA2 libcell2}}                     ;# single-rail per VA
add_group_repeaters -lib_cell <default_lib_cell> \
  -select_mv_buffer {{VA1 SingleRail1 DualRail1} {VA1 SingleRail2 DualRail2}}         ;# single+dual-rail
```

### Placement
```tcl
# Before routing (requires FAA-Base-Beta license)
preplace_group_repeaters -repeater_group_locations \
  {{$cellGroup1, M2, {720 363.5}, north, descending} {$cellGroup2, M2, {920 363.5}, east, ascending} ...}

# On-route placement
place_group_repeaters -cells cell_list | -repeater_groups group_id_list \
  [-lib_cell_input pin_name] [-lib_cell_output pin_name] \
  [-max_distance_for_incomplete_route distance] [-first_distance distance] \
  [-last_distance distance] [-blockage_aware] \
  [-horizontal_repeater_spacing spacing] [-vertical_repeater_spacing spacing] \
  [-layer_cutting_distance layer_scale_list] [-verbose]

# Multibit registers
create_repeater_groups -cells|-supernet_bundles|-supernets -multi_bit \
  -pin_mapping {{lib_cell1 {inp1 outp1} {inp2 outp2} ...}}
preplace_group_repeater -repeater_group_locations repeater_group_location_list
```
Location-control options (mutually exclusive groups): `-repeater_distance` (+ `-first_distance`, `-min_distance_repeater_to_load`, `-tolerance`), `-relative_distance`, `-location`, `-number_of_repeater_groups`, `-cutlines`.
Other options: `-allow_insertion_over_block` (repeaters over macros — inverter logical correctness is on you), `-layer_cutting_spacing` / `-layer_cutting_distance` (mutually exclusive cut controls), `-horizontal_repeater_spacing` / `-vertical_repeater_spacing`, `-lib_cell` (+ `-lib_cell_input`, `-lib_cell_output`), `-honor_special_cell` (avoid tap-cell overlap).

### Crosstalk avoidance
```tcl
create_group_repeaters_guidance -net <net> -number_of_interleaving_groups <n>   ;# default 1

add_group_repeaters -nets|-bundles \
  -first_distance_of_net_groups {{group_id1 $first_dist1} {group_id2 $first_dist2} ...} \
  -repeater_distance $dist
# or
add_group_repeaters -nets|-bundles \
  -cutlines_of_net_groups {{group_id1 $cutline_list1} {group_id2 $cutline_list2} ...}
```

### Preview / unplace / remove / query
```tcl
# preview before insertion (annotation objects; clear with gui_remove_annotations/gui_remove_all_annotations)
<add_group_repeaters-or-place_group_repeaters> -preview

unplace_group_repeaters -cells cell_list | -repeater_groups group_id_list \
  [-lib_cell_input pin_name] [-lib_cell_output pin_name]

remove_eco_repeater        ;# removes a group of repeaters; nets restored to original names/routes

report_repeater_groups      ;# group info (all/specified), -verbose for paths
get_repeater_paths_info     ;# cells on repeater paths incl. input cells
get_attribute                ;# group_repeater_driver / group_repeater_loads attrs
```

### Auto vs. manual grouping flow
- **Auto grouping**: `create_repeater_groups` (derives virtual connections for register paths) → verify with `get_attribute`/`report_repeater_group`/`get_repeater_path_info` → set cutline manually if needed via `set_repeater_group -group_id -cutline` → `place_group_repeaters` (cutline-based placement).
- **Manual grouping**: group cells with `-cells` (cell order = connection order) → define virtual connection with `-driver_group_id` or `-path_drivers` → specify `-cutline` → `set_repeater_group -check_connection` to validate before placing → `place_group_repeaters`.
- **Cell input mode** (distance-based instead of even distance): `place_group_repeaters -cells -blockage_aware` (auto-groups internally), or build explicitly with `create_repeater_groups -cells` + `set_repeater_group -group_id -cutline`; use `-first_distance`/`-last_distance` to control driver-/load-side distance. `place_group_repeaters -cells` alone uses real connections + distance placement with no repeater group created.

## Variant Cells

Variant cells = same logical/timing cell differing only in mask color/small geometry; `add_group_repeaters`/`place_group_repeaters` can swap among them.

1. **Set constraints**: `set_repeater_group_constraints -type variant_cell_swapping`; inspect with `report_repeater_group_constraints` (reports track pattern, variant site IDs, "honor cell group not sharing timing", first track alignment); clear with `remove_repeater_group_constraints`.
2. **Set application option**: `set_app_options -name eco.placement.variant_cell_swapping -value true`. Other related app options:
   - `set_app_options -name eco.placement.variant_cell_group_mode -value <mode>` — select variant mode for different design flows
   - `set_app_options -name eco.placement.honor_cell_group_not_sharing_timing -value <val>`
   - `set_app_options -name eco.placement.first_track_alignment_layer -value <layer_name>` — first metal layer for track-alignment checking in `track_pattern` mode
3. **Detect/swap legality directly**: `eco_change_legal_reference` — checks whether a cell's current reference is legal for its placed location; if illegal, finds a legal reference from its variant cell group and swaps it. By default variant support auto-detects mode/settings; use the command directly for other cells or complex scenarios.
4. **Two grouping modes**: `track_pattern` mode (variant type ID derived from first-track offset + pitch) and `siteId_based` mode (variant/flipped mapping IDs defined per cell group via `report_cell_groups`; sub-flows: 2-Variants and N-Variant).
5. **Run/place**: `add_group_repeaters` / `place_group_repeaters` display a summary report of variant cell swaps for the cell collections processed.

## Fixing Multivoltage Violations

`fix_mv_design` identifies/fixes isolation and voltage violations from buffer trees and diodes. Must specify `-buffer` or `-diode`. If UPF isn't committed yet, the command auto-commits it first. **Netlist changes from `fix_mv_design` are not guaranteed placement/timing legal — verify after running.**

### Fixing buffers (`fix_mv_design -buffer`)
Fixes: isolation violations in buffer trees, illegal library cell settings (PVT, purpose/subset, bias voltage), power-domain/voltage-area mismatches. Can: swap buffer cells for legal ones, swap single-rail↔dual-rail, change backup supplies, change level-shifter in/out supplies, insert physical/logical feedthrough to fix domain/voltage-area (or gas-station) mismatches. Keeps original placement/repeater strategy; only uses supplies available in that voltage area/region; does NOT insert new isolation/level-shifter cells and does not introduce new violations.
```tcl
fix_mv_design -buffer -from <net_or_driver_pin> -lib_cells {<single_rail_cells> <dual_rail_cells>} \
  [-minimize_dual_rail] [-level_shifter] [-report_only]
```
- `-from`: net or driver pin defining the (partial) buffer tree to fix; wildcards supported
- `-lib_cells`: allowed replacement buffer/inverter cells
- `-minimize_dual_rail`: try to minimize dual-rail usage (area)
- New inserted cell priority: same library as original → similarly-named library → similarly-named cell
- Buffer trees stop at level shifters by default; `-level_shifter` lets the command also adjust level-shifter input/output supplies (lib cell itself unchanged)
- `-report_only`: report recommended changes without modifying the netlist

### Fixing diodes (`fix_mv_design -diode`)
Fixes power-domain/voltage-area mismatches for all diodes (including those from `create_cell`, `create_diodes`, `add_port_protection_diodes`, and antenna-fix routing commands). On mismatch, assigns the power domain from the voltage area; if multiple domains share a voltage area, any is acceptable (all diodes single-rail, same primary supply).
```tcl
fix_mv_design -diode [-report_only] [-verbose]
```
Only `-report_only` and `-verbose` are valid with `-diode`.

## Key Commands Reference

| Command | Description |
|---------|--------------|
| `eco_netlist -by_verilog_file <golden.v> \| -block <golden_block>` | Compares working design to a golden netlist/block; writes a Tcl change file (`-write_changes`) implementing functional diffs. `-golden_lib`, `-working_block`, `-working_lib` select libraries/designs; `-compare_physical_only_cells` and `-extract_timing_eco_changes` widen what's compared (by default physical-only-cell diffs, timing ECO diffs, and PG object diffs are ignored) |
| `design.eco_freeze_silicon_mode` (app option) | Set `true` before `eco_netlist`/netlist-editing commands when using freeze-silicon flow |
| `write_split_net_eco` | Push branching of a physical multi-fanout net up to the top level |
| `write_push_down_eco` | Push a tree of standard cells down one hierarchy level |
| `write_spare_ports_eco` | Create spare ports/nets on a child block |
| `size_cell U21 -lib_cell AND2X4` | Resize a cell; in freeze-silicon mode, checks a compatible spare cell is within 5x unit site height first (`-max_distance_to_spare_cell`, `-not_spare_cell_aware` to disable) |
| `revert_cell_sizing` | Revert `size_cell` changes; `-include_adjacent_sized_cells`, `-adjacent_cell_distance` |
| `add_buffer` | Add buffers/inverter pairs on nets at specified pins. Options: `-new_net_names`, `-new_cell_names`, `-inverter_pair`, `-respect_voltage_areas` (mutually exclusive with `-snap`), `-no_of_cells`, `-object_list`, `-lib_cell` (required; mutually exclusive w/ `buffer_lib_cell`), `-snap` |
| `add_buffer_on_route` | Add buffers/inverter pairs on a fully routed net — see location methods below |
| `-user_specified_buffers {instance_name lib_cell x y layer ...}` | Exact buffer configuration on one net (with `add_buffer_on_route`); `-detect_layer` auto-finds nearest routing shape |
| `-location {x1 y1 layer1 ...}` + `-lib_cell` | Buffers at exact locations on one net |
| `-first_distance` / `-last_distance` / `-repeater_distance` | Buffers at a fixed interval; `-last_distance` requires `-repeater_distance` or `-repeater_distance_length_ratio`; `-scaled_by_layer` / `-scaled_by_width` scale spacing |
| `-first_distance_length_ratio` / `-repeater_distance_length_ratio` | Buffers at an interval that's a ratio of total net length |
| `create_eco_bus_buffer_pattern -name <n> -first_buffer {top\|left\|right} -measure_from {left\|top} -distance <d> -repeat_after <n>` or `-user_specified_distance {...}` | Define staggered buffer pattern for a bus |
| `report_eco_bus_buffer_patterns` / `get_eco_bus_buffer_patterns` / `remove_eco_bus_buffer_patterns` | Manage bus buffer patterns |
| `add_buffer_on_route ... -user_specified_bus_buffers {pattern_name lib_cell x y ...}` | Apply a bus buffer pattern |
| `-dont_allow_insertion_over_cell` / `-respect_blockages` (+ `-allow_insertion_over_cell`) | Control buffer placement over macros/blockages |
| `-only_global_routed_nets` | Only buffer nets that are global-routed (no tracks/detail routing) |
| `-on_top_hierarchy` | Add buffers at highest possible hierarchy level (default: lowest common level) |
| `-punch_port` | Allow buffers on route segments that would otherwise need new ports due to logical/physical topology mismatch |
| `-respect_voltage_areas` / `-voltage_area_specific_lib_cells {va1 lib_cell1 ...}` / `-select_mv_buffers {va1 single1 dual1 ...}` | Multivoltage-aware buffer insertion (`DEFAULT_VA` = default voltage area) |
| `-allow_physical_feedthrough_buffer <voltage_areas>` | Allow buffers on physical feedthrough nets of a (primary) voltage area; follow up with `set_eco_power_intention` |
| `-respect_gas_station <supply_net>` (+ `-max_distance_route_to_gas_station`) | Add cells within gas stations (constant-supply areas) of a supply net |
| `split_fanout -net\|-driver ... -lib_cell ... -max_fanout\|-load [-hierarchy] [-on_route] [-max_distance_for_incomplete_route] [-respect_blockages] [-cell_prefix] [-net_prefix]` | Add buffers to optimize/limit a net's fanout |
| `report_cell_feasible_space [-voltage_areas \| -boundary]` | Report available sites for placing ECO cells |
| `report_eco_physical_changes` | Identify large-displacement ECO changes from `size_cell`/`add_buffer`/`add_buffer_on_route` |
| `revert_eco_changes -cells <cells>` | Revert nonoptimal ECO changes from `size_cell`/`add_buffer`/`add_buffer_on_route` |
| `place_eco_cells` | Place/legalize ECO cells. `-unplaced_cells`, `-cells`, `-eco_changed_cells` (status: create_cell/change_link/add_buffer/size_cell), `-channel_aware`, `-fixed_connection_net_weight`, `-honor_user_net_weight` (+ `set_eco_placement_net_weight`/`report_eco_placement_net_weight`), `-use_virtual_connection` (+ `create_virtual_connection`/`remove_virtual_connections`/`get_virtual_connections`), `-max_fanout`, `-ignore_pin_connection`, `-moveable_distance` |
| `place_eco_cells -legalize_mode {free_site_only\|allow_move_other_cells\|minimum_physical_impact}` | Legalization mode; `-displacement_threshold`/`-max_displacement_threshold` reject/flag large moves into `epl_legalizer_rejected_cells`/`epl_max_displacement_cells` collections; `-no_legalize`, `-legalize_only`, `-remove_filler_references` |
| `place.legalize.enable_advanced_legalizer` (app option) | Enables Advanced Legalizer to remove violating filler cells during legalization (`-min_filler_distance` ignored when set) |
| `eco.placement.optimized_legalization` (app option) | Enable optimized legalization; use with `place_eco_cells -moveable_distance` |
| `legalize_eco_cells -cells <cells> -displacement_tolerance_level {low\|high}` | Simplified MPI legalization (equivalent to `optimized_legalization=true` + `place_eco_cells -legalize_mode minimum_physical_impact -legalize_only`) |
| `eco_update_supply_net [-cells <cells>]` | Update supply nets for ECO cells added by `size_cell` (freeze-silicon), `add_buffer`, `add_eco_repeater`, `split_fanout`, `add_buffer_on_route` |
| `record_layout_editing -start` / `-stop -output <file.tcl>` | Record manual layout edits (Tcl/set_attribute/GUI moves) to a replayable Tcl file; enables parallel multi-user ECO on different layout regions |
| `elevate_pg_nets -lib_cells {TIEHI TIELO} -rtl_mode` | Insert power-elevation tie cells and promote outputs to RTL-defined power ports (mutually exclusive with `-pitch`/`-bbox`) |
| `elevate_signals -nets {...} -lib_cell <buf>` | Elevate signals to ports (buffered or terminal-only); auto-connects to predefined RTL ports |
| `record_signoff_eco_changes -start -input <pt_eco.tcl>` / `-stop` | Incremental signoff ECO: incorporate + track PT ECO changes, generate incremental StarRC/PT data |
| `set_pt_options -pt_exec <path> -host_option <opt> [-pre_link_script] [-post_link_script]` | Configure PT executable/distributed settings for ECO Fusion flow |
| `set_host_options -name <opt> -submit_command "<bsub ...>"` | Define a host option (e.g. LSF submit command) for use with `set_pt_options` |
| `set_starrc_options -config <file>` | Configure StarRC extraction for ECO Fusion flow |
| `extract.starrc_mode` (app option: `fusion_adv` [default] \| `in-design` \| `none`) | Select StarRC extraction mode (`none` = native extractor) |
| `eco_opt [-pba_mode exhaustive] [-types {timing drc}] [-write_change_file_only] [-type power_integrity]` | Run PT-based ECO optimization inside FC (timing/DRC/power by default) |
| `check_pt_qor` | Analyze PT QoR after `eco_opt` |
| `check_consistency_settings` | Identify differences between FC and PT timing-analysis settings |
| `analyze_rail -voltage_drop {dynamic_vcd \| dynamic_vectorless} [-all_nets] [-switching_activity {VCD <file> <top>}]` | RedHawk Fusion rail (voltage-drop) analysis; needs `rail.database` app option set first |
| `route_eco` | Perform ECO routing (or reroute affected nets manually) |
| `create_stdcell_fillers [-post_eco]` | Insert metal filler cells; `-post_eco` marks them for fast-path DRC |
| `remove_stdcell_fillers_with_violation [-post_eco]` | Remove DRC-violating filler cells; `-post_eco` limits DRC check to post-ECO cells |
| `check_freeze_silicon` | Analyze ECO-cell-to-spare-cell mapping feasibility (freeze silicon mode) |

## Gotchas / Notes

- **Freeze silicon mode must be enabled before editing the netlist**: set `design.eco_freeze_silicon_mode = true` before running `eco_netlist` or netlist-editing commands if you're doing a freeze-silicon ECO.
- **`eco_netlist` ignores by default**: physical-only-cell differences, timing-ECO changes (resized cells, added/removed repeaters), and power/ground object differences — opt in with `-compare_physical_only_cells` / `-extract_timing_eco_changes`.
- **`record_signoff_eco_changes`**: do NOT perform functional ECO changes while tracking is active — doing so stops the tracking.
- **`size_cell` in freeze-silicon mode**: by default checks for a compatible spare cell within 5x unit site height before sizing; if none found, the cell is NOT resized (control via `-max_distance_to_spare_cell`, disable via `-not_spare_cell_aware`). Same 5x-site-height spare-cell check applies to `add_buffer_on_route` in freeze-silicon mode.
- **`add_buffer_on_route -last_distance`**: requires `-repeater_distance` or `-repeater_distance_length_ratio`; cannot combine with `-location`, `-user_specified_buffers`, or `-user_specified_bus_buffers`; using it makes the tool ignore the `eco.add_buffer_on_route.min_distance_buffer_to_load` app option.
- **`-voltage_area_specific_lib_cells` / `-select_mv_buffers`**: require `-lib_cell` to also be set; `-allow_physical_feedthrough_buffer` only works with `-respect_voltage_areas` or `-voltage_area_specific_lib_cells`, and the voltage area given must be primary.
- **Legalization collections**: `epl_legalizer_rejected_cells` holds ECO cells that exceeded `-displacement_threshold` and were not legalized; `epl_max_displacement_cells` (subset) holds cells exceeding `-max_displacement_threshold` — use these to re-run legalization (e.g. with `allow_move_other_cells`) or to flag ECO changes for rejection.
- **`-legalize_mode allow_move_other_cells`**: cannot be combined with `-displacement_threshold`/`-max_displacement_threshold`.
- **Mapping to spare cells**: `-filler_map_strategy`, `-map_file`, and `-advanced_nodes` are mutually exclusive in various combinations — `-filler_map_strategy` only works with `-eco_cell`/`-spare_cell` (not `-map_file`); `-advanced_nodes` excludes both `-filler_map_strategy` and `-map_file`.
- **Group repeater prerequisite check** (`-check_prerequisites`) catches design errors early: missing site rows, multi-driver nets, unplaced pins, un-routed supernets, route ends >5 µm from driver/load, missing vias, non-physical repeater lib cells, etc.
- **Preview repeater groups**: before previewing again, you must clear prior annotation objects with `gui_remove_annotations` or `gui_remove_all_annotations`.
- **`unplace_group_repeaters`**: cannot mix cells added by `add_group_repeaters` with cells placed by `place_group_repeaters` in the same call (ECO-272); will error if there are no placed cells to unplace (ECO-273).
- **Common group-repeater troubleshooting codes** (Table 78): ECO-220 (failed route connection — check pin/route shapes), ECO-227/228 (failed to place repeaters for driver(s) — use `query_objects`/`get_ports`/`get_pins`/`get_cells` to inspect), ECO-231 (invalid/missing cutline — set via `set_repeater_group`), ECO-232 (invalid cutline format — must be `{{x1 y}{x2 y}}` or `{{x y1}{x y2}}`), ECO-233/274 (cells already placed — use `unplace_group_repeaters` first), ECO-241 (`-cells` option invalid when `eco.placement.eco_enable_virtual_connection` is true — use `-repeater_groups` instead), ECO-243/244 (cells have no driver or load), CMD-013 (generic error — run `error_info` for details).
- **`fix_mv_design`**: changes are not guaranteed placement/timing legal — always check the design afterward. Only `-buffer` or `-diode` may be specified (not both at once per the described usage); `-diode` only accepts `-report_only` and `-verbose`.
- **ECO Fusion flow convergence**: for `eco_opt` to converge well, FC's postroute timing-analysis settings (derating, OCV, etc.) must be consistent with PT's — verify with `check_consistency_settings`.
- **ECO Fusion power integrity**: `eco_opt -type power_integrity` only helps if aggressor cells are not timing/DRC-critical and the library has smaller aggressor variants without `dont_use`/`dont_touch` set.
