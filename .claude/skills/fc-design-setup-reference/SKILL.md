---
name: fc-design-setup-reference
description: >
  Use when looking up Fusion Compiler (fc_shell) commands for design setup:
  search paths, library setup, reading RTL/netlists, floorplan import, UPF/power
  intent, multivoltage design, timing/DRC/placement/legalization constraints,
  routing resources, and mega-switch settings. Trigger phrases: "how do I read
  a netlist in FC", "fc_shell UPF commands", "set up voltage areas", "FC keepout
  margin syntax", "create_voltage_area options", "fc_shell placement blockage
  command". Reference/cheat-sheet only, not a workflow skill.
allowed-tools: Read, Grep, Glob, Bash
---

# Fusion Compiler Design Setup Reference

This skill is a command/concept cheat sheet for Fusion Compiler (`fc_shell`) design-setup
tasks. It lets you recall exact command syntax without re-reading the user guide. Source:
**Synopsys Fusion Compiler User Guide Y-2026.03, Chapter 4 "Preparing the Design"**.

This is a lookup reference, not a tutorial — command syntax is verbatim from the source;
concepts mentioned without exact syntax are described as concepts only.

## Search Paths and Library Setup

The search path controls how the tool resolves relative/unqualified file paths.

| Command | Description |
|---|---|
| `set_app_var search_path {dir1 dir2 ...}` | Sets the ordered list of directories to search |
| `lappend search_path ./mylibdir` | Appends a directory to the default search path |

A design library is a collection of related blocks plus technology data; it can reference
lower-level **reference libraries**.

| Command | Description |
|---|---|
| `create_lib my_libA` | Creates a library in memory, sets it current |
| `create_lib lib_B -ref_libs {../LIBS/lib_c ../STND/stdhvt.ndm}` | Creates a library with reference libraries |
| `open_lib my_libA` | Opens a library and its reference libraries |
| `current_lib my_libA` | Sets/reports the current library |
| `save_lib lib_A` | Saves a library to disk |
| `close_lib` | Closes the current library |
| `set_ref_libs -ref_libs {...}` | Sets reference libraries on an existing (open) library |
| `report_ref_libs` | Reports reference libraries, paths, locations |
| `set_ref_libs -rebind` | Rebinds reference library paths against `search_path` |
| `link_block -rebind` | Rebinds blocks already in the design library to an updated ref-lib list |

### Restricting library cell usage

| Command | Description |
|---|---|
| `set_lib_cell_purpose -include {all\|cts\|hold\|optimization\|none} lib_cells` | Allows cells for specified purposes |
| `set_lib_cell_purpose -exclude {...} lib_cells` | Excludes cells from specified purposes |
| `set_synlib_dont_use` | Excludes synthetic modules (needed alongside wildcard `get_lib_cells` queries, since `set_lib_cell_purpose` excludes synthetic modules by default) |
| `set_target_library_subset -objects {...} [-clock\|-data] [-dont_use ...] [-only_here ...] [get_libs ...]` | Restricts which libraries/cells CTS and optimization may use for a hierarchy subtree |
| `set_app_options -name opt.common.enable_target_library_subset_opt -value 1` | Enables target library subset restriction |
| `report_target_library_subset` | Reports defined subsets |
| `remove_target_library_subset` | Removes a subset restriction |
| `define_libcell_subset -libcell_list "..." -family_name name` | Groups leaf library cells into a named subset (for sequential/instantiated combinational cells only) |
| `set_libcell_subset -object_list "..." -family_name name` | Restricts mapping/optimization of specified leaf cells to a subset |
| `report_libcell_subset` / `remove_libcell_subset` | Report / remove leaf-cell library subset restrictions |

### Pin Access Checker (PAC) and library analysis

| Command | Description |
|---|---|
| `create_pin_check_lib myTest.nlib -ref_libs ... -technology ...` | Creates/opens a PAC library |
| `check_libcell_pin_access -mode {analyze_lib_cell\|analyze_lib_pin\|design_under_test}` | Runs pin access checks |
| `translate_pin_check_ui -from old.tcl -to new.tcl` | Migrates legacy PAC Tcl scripts |
| `report_cell_pin_access` | Reports pin access when router-routability reporting is disabled |
| `create_libset -name myLibset -libs {lib1 lib2}` | Groups libraries for analysis/comparison |
| `create_environment -name env1 -libset myLibset -ppvt {{SS1p 1.0 0.6 125}}` | Defines PVT analysis environment (also `-op_conds`, `-corners`, `-auto_infer_design`) |
| `set_lib_cell_naming_convention -library $lib -column N -pattern {...} -attribute "..."` | Defines lexical naming convention columns |
| `classify_lib_cell_attributes -libset myLibset` | Performs lexical classification |
| `report_lib_cell_classification_attributes` / `report_lexical_unclassified_lib_cells` | Reports classification results / unclassified cells |
| `set_use_for_library_analysis $cells false` | Excludes cells (e.g. `dont_use`) from library analysis |
| `report_lexical_ignored_lib_cells` | Reports excluded cells |
| `identify_lib_cell_families` / `define_lib_cell_family` | Auto-identify / manually define cell families |
| `report_lib_cell_families -all_initial \| -all_userdef` | Reports tool-identified / user-defined families |
| `run_library_analysis -name run1 -environment env1` | Runs the library analysis |
| `find_library_redundancies -analysis run1` | Finds redundant/outlier/equivalent cells |
| `find_library_gaps -analysis run1` | Finds gaps in drive-strength families |
| `report_library_analysis -analysis run1 -analysis_type {redundancy\|outlier\|equivalent\|gap} -detail` | Reports library analysis results |
| `gui_plot_lib_cells_attributes -libset myLibset -lib_cell_type all -x_attrib_name ... -y_attrib_name ... -chart_type scatter` | Plots cell attributes |
| `compare_libraries -ref_lib $a -ref_lib_analysis sa -target_lib $b -target_lib_analysis sa -verbose -plot` | Compares two libraries (add `-lex_attr_mapping file` or `-custom_pairs file` for name-mismatch cases) |
| `set_app_options -name libra.complib.match_full_cell_name -value false` | Relaxes exact-name matching for `compare_libraries` |

## Reading and Elaborating RTL/Netlists

The tool reads SystemVerilog/Verilog/VHDL RTL and Verilog gate-level netlists.
Core block commands: `create_block`, `open_block`, `current_block`, `save_block`, `close_blocks`.

| Command | Description |
|---|---|
| `analyze -format vhdl -hdl_library LIBNAME file.vhd` | Reads/compiles RTL into an HDL template library (default library `WORK`) |
| `elaborate top` | Builds the named module without linking the full design (must run `set_top_module` after) |
| `set_top_module top` | Links the entire design using the given elaborated module as top; creates the synthesis block |
| `define_hdl_library BOT_HDL_LIB -path ./TEMPLATES/BOT_HDL_LIB` | Explicitly sets HDL template library location on disk |
| `analyze -vcs "-verilog -y mylibdir1 +libext+.v -v myfile1 +incdir+myincludedir1 -f mycmdfile2" top.v` | Reads designs using VCS command-line style options |
| `analyze -vcs "+systemverilogext+.sv" -format verilog ...` | Mixes `.sv`/Verilog reading in one `analyze` call |
| `read_verilog top.netlist.v` | Reads a Verilog gate-level netlist (not for RTL) |
| `read_verilog -top top2 netlists.v` | Specifies top module when file has multiple independent modules |
| `read_verilog -top my_top -design desA ../my_data/my_des.v` | Specifies a custom block/design name |
| `elaborate -parameters "N=8,M=3" top` | Elaborates a parameterized module (naming controlled by `hdlin.naming.template_*` options) |

Mixed netlist+RTL reads: use `read_verilog` for netlist files and `analyze`/`elaborate` for RTL
files, then a single `set_top_module` to link everything.

Application options controlling RTL reading all use the `hdlin` prefix (e.g.
`hdlin.hdl_library.default_dirname`, `hdlin.hdl_library.default_name`).

### Embedding Tcl in RTL

Use `// synopsys fc_tcl_script_begin` / `// synopsys fc_tcl_script_end` comment pairs. Allowed
embedded commands: `set_attribute`, `set_ungroup`, `set_size_only`, `set_dont_touch`,
`set_dont_retime`, `set_implementation`, `set_optimize_registers`, `get_modules`, `get_cells`,
`get_pins`, `get_nets`, `get_ports`.

### Design mismatches

Mismatch configuration lets the tool link a block despite pin/data inconsistencies (for
feasibility analysis only) — see the Fusion Compiler Data Model User Guide for the mismatch
configuration commands themselves (not detailed with exact syntax in this chapter).

## Importing the Floorplan (DEF) and Auto Floorplanning

| Command | Description |
|---|---|
| `read_def block.def` | Reads floorplan info from a DEF file onto the current (or `-design`) block, incrementally by default |
| `read_def -no_incremental block.def` | Clears existing floorplan info before loading |
| `read_def -add_def_only_objects {cells\|nets\|ports\|all}` | Allows creation of new non-PG objects from the DEF |
| `read_def -convert_sites { {CORE unit} } block.def` | Maps mismatched DEF site names to technology site names |
| `read_def -syntax_only block.def` | Validates DEF without annotating (check-only mode) |
| `check_duplicates -remove` | Removes duplicate shapes/vias after a DEF read |
| `set_app_var file.def.rule_based_name_matching false` | Disables automatic rule-based name matching between DEF and block |

`read_def` extracts: Placement Area, Port Locations, Cell Locations, Placement Blockages, Site
Rows, Routing Tracks, Placement Bounds, Routing Blockages, Preroutes.

### Automatic floorplanning (`compile_fusion`)

| Command/Option | Description |
|---|---|
| `set_auto_floorplan_constraints -core_utilization 0.8` | Sets auto-floorplan constraints (default core utilization 0.7) |
| `report_auto_floorplan_constraints` | Reports auto-floorplan constraints |
| `set_macro_constraints`, `create_macro_array`, `create_keepout_margin` | Macro placement constraints |
| `set_block_pin_constraints`, `set_individual_pin_constraints` | Pin placement constraints |
| `set_shaping_options` | Voltage-area shaping constraints |
| `compile.auto_floorplan.initialize` (`auto`\|`true`\|`false`) | Controls whether core/boundary are auto-created |
| `compile.auto_floorplan.place_pins` / `place_ios` / `place_hard_macros` / `shape_voltage_areas` (`all`\|`unfixed`\|`unplaced`/`unshaped`\|`none`) | Controls placing/shaping of fixed vs. placed vs. unplaced objects |
| `compile.auto_floorplan.keep_bounds` / `keep_placement_blockages` (`auto`\|`true`\|`false`) | Controls whether existing bounds/blockages are kept |

## Power Intent (UPF) and Multivoltage Design

| Command | Description |
|---|---|
| `load_upf block.upf` | Reads a UPF file |
| `load_upf <file>.upf -scope {inst1 inst2 inst3}` | Applies one UPF file to multiple hierarchical scopes in one call (each element must resolve to exactly one valid UPF scope instance) |
| `read_name_map block.nmf` | Reads a golden-UPF name-mapping file |
| `resolve_pg_nets -check_only` | Verifies UPF consistency / identifies PG conflicts without committing |
| `commit_upf` | Globally checks UPF consistency, resolves PG conflicts, associates power strategies |
| `report_mv_path` | Reports multivoltage cell associations (and failure causes) |
| `reset_upf` | Removes existing UPF spec so it can be reloaded (required before further UPF edits post-commit) |
| `save_upf top.upf` | Writes out an updated UPF file, annotated per source input file |

After `commit_upf`, only these UPF-adjacent commands remain legal: `set_related_supply_net`,
`connect_supply_net`, `set_design_attributes`, `set_port_attributes`, `find_objects`, `set_scope`.

### Multi-net acknowledge ports (power switches)

| Command | Description |
|---|---|
| `create_power_switch ... -ack_port {ACK net1 EN} -ack_port {ACK net2 EN} -ctrl_port {EN net3}` | Connects multiple acknowledge nets to one ack port |
| `set_design_attributes -elements psw_and -attribute {switch_ack_structure AND}` | Describes AND/OR/AOI/NAND/NOR acknowledge logic structure |

### Early Data Check Manager (incomplete UPF)

| Command | Description |
|---|---|
| `set_early_data_check_policy -policy {strict\|lenient} -check <name-or-glob>` | Sets violation-handling policy for data checks |
| `report_early_data_checks [-check name]` | Reports data-check violations |
| `get_early_data_check_records` | Returns a Tcl collection of violations |
| `write_early_data_check_config` | Saves settings to a file |
| `remove_early_data_check_records` | Clears recorded violations |

### Physical-only cells and saving UPF

| Command | Description |
|---|---|
| `save_upf -include {diode_cells\|pad_cells\|physical_only_cells\|...}` / `-exclude {...}` | Filters which cell-type UPF commands get written |
| Guard with `if {[info exists snps_handle_physical_only] && $snps_handle_physical_only} { ... }` | Standard idiom so physical-only-cell UPF constraints are ignored by tools without `snps_handle_physical_only` set |

### PG network setup

| Command | Description |
|---|---|
| `connect_pg_net -automatic` | Derives PG nets/pins/tie-offs from the UPF spec automatically |
| `connect_pg_net -net VDD [get_pins */vdd]` | Manually connects a specific net to specified pins/ports |
| `connect_pg_net -pg` / `-tie` | Restricts connections to PG pins only / tie-off pins only |
| `resolve_pg_netx` | Resolves PG conflicts for single-voltage designs (no UPF commit path) |
| `set_app_options -name mv.pg.create_floating_pg -value true` | Enables creation of floating (unconnected-to-pin) logical supply nets |
| UPF: `set_design_attributes -elements VDD -attribute supply_net_pg_type power` | Declares a supply net's PG type for floating-net creation |

### Voltage areas

| Command | Description |
|---|---|
| `create_voltage_area -power_domains {PD1} -region {{{llx lly} {urx ury}} ...} [-name ...] [-guard_band {{h v} ...}] [-nwell ...] [-pwell ...] [-merge_regions]` | Defines a voltage area (region shapes, guard bands, gas-station well supplies) |
| `create_voltage_area_shape` | Adds a shape to an existing voltage area |
| `remove_voltage_area_shapes` | Removes shapes from a voltage area |
| `set_voltage_area -add_power_domains / -remove_power_domains / -name / -merge_regions` | Modifies an existing voltage area |
| `set_voltage_area_shape -raise \| -lower \| -top \| -bottom \| -above \| -below` | Changes voltage-area shape stacking order |
| `get_voltage_areas` / `report_voltage_areas [-verbose]` | Queries / reports voltage areas |
| `remove_voltage_areas -all` (or named) | Removes voltage areas |
| `create_voltage_area_rule -allow_pass_through false -name N -voltage_areas VA1` | Disallows physical-feedthrough nets through a voltage area |
| `create_voltage_area_rule -allow_physical_feedthrough true ...` | Allows physical-feedthrough buffering |
| `create_voltage_area_rule -allow_logical_feedthrough true [-include_logical_feedthrough_hierarchy {...}] [-exclude_logical_feedthrough_hierarchy {...}]` | Allows/scopes logical-feedthrough buffering |
| `create_voltage_area_rule -default_rule -allow_physical_feedthrough true` | Sets the default rule for voltage areas without a specific rule |
| `report_voltage_area_rules` / `remove_voltage_area_rules` | Report / remove voltage-area rules |
| `set_freeze_ports` | Prevents a block from getting new boundary ports (blocks logical-feedthrough buffering there) |

### Multivoltage cell insertion

| Command | Description |
|---|---|
| `create_mv_cells` | Inserts level shifters / isolation cells per UPF strategy (generic lib by default; `-mapped` restricts to user logic lib) |
| `analyze_mv_design -level_shifter [-through net_or_pin]` | Diagnoses why a level shifter wasn't inserted |
| `set_app_options -name mv.upf.ls_auto_insertion_sink_domain_support -value true` | Prefers inserting level shifters in the sink (load) power domain |
| `set_app_options -name mv.cells.connect_iso_control_directly -value true` | Connects an isolation cell's control pin directly to the original control signal |
| `associate_mv_cells` | Associates power strategies with pre-existing multivoltage cells |
| `set_power_strategy_attribute` | Manually fixes incorrect power-strategy associations |
| `get_power_strategies` | Returns the power strategies for a power domain |
| `set_app_options -name place.coarse.enable_advanced_mv_cell_placement -value true` | Places MV cells closer to voltage-area boundaries to shorten MV nets |
| `set_app_options -name opt.buffering.enable_hierarchy_mapping -value true` | Improved buffering technique for multivoltage-net logical-DRC fixing |

### Multivoltage checking/reporting

| Command | Description |
|---|---|
| `check_mv_design [-isolation] [-pg_pin] ...` | Checks for multivoltage design violations |
| `report_mv_design` / `report_mv_cells` / `report_mv_lib_cells` / `report_mv_path` / `report_power_domains` / `report_voltage_areas` | Summary / cell / lib-cell / path / domain / voltage-area reports |
| `check_equivalent_power_domains` / `get_equivalent_power_domains` | Checks / lists equivalent power domains |

## Logical Design Rule and Clock-Gating Constraints

| Command | Description |
|---|---|
| `set_min_capacitance`, `set_max_capacitance`, `set_max_transition` | Set stricter DRC constraints than the library defaults |
| `remove_min_capacitance`, `remove_max_capacitance`, `remove_max_transition` | Remove user-specified DRC constraints |
| `report_constraints -min_capacitance \| -max_capacitance \| -max_transition` | Reports DRC violations |
| `set_connection_class` (ports) / `set_attribute -name connection_class` (pins) | Specifies network connection requirements |
| `set_app_options -name opt.common.max_fanout -value N` | Soft max-fanout optimization goal (FC does not honor a hard max-fanout DRC) |

### Clock gating

| Command | Description |
|---|---|
| `set_clock_gate_style -test_point {none\|before\|after} -observation_output ... -target {pos_edge_flip_flop\|neg_edge_flip_flop} -objects ...` | Selects integrated clock-gating cell style |
| `set_clock_gating_options minimum_bitwidth N max_fanout N` | Sets netlist structure of inserted ICG cells (defaults: min bitwidth 3, max fanout infinite) |
| `set_clock_gating_objects -include {...} \| -exclude {...} \| -clear \| -reset` | Overrides default clock-gating behavior per object |

Clock gating cannot be disabled; one extra level is inserted at leaf level by default during
compile if no constraints are set.

## Physical Constraints for Placement and Legalization

### Keepout margins

| Command | Description |
|---|---|
| `create_keepout_margin -outer {lx by rx ty} macro` | Explicit outer keepout margin on a macro/hier/leaf cell |
| `create_keepout_margin -tracks_per_macro_pin 0.6 -min_padding_per_macro 0.1 -max_padding_per_macro 0.2 macro` | Derives outer keepout margin from pin count/track ratio (always hard) |
| `create_keepout_margin -inner {lx by rx ty} hcell` | Inner keepout margin (hierarchical cells only) |
| `set_keepout_margin -type soft` | Creates a soft keepout margin (default is hard) |

### Placement blockages

| Command | Description |
|---|---|
| `create_placement_blockage -boundary {...} [-type hard\|hard_macro\|soft\|partial\|category\|register\|rp_group\|allow_rp_only\|allow_buffer_only] [-blocked_percentage N] [-category attr] [-name ...]` | Creates a placement blockage (hard is the default type) |
| `get_placement_blockages` | Queries placement blockages |
| `remove_placement_blockages -all` (or named) | Removes placement blockages |
| `define_user_attribute -type boolean -classes lib_cell attr_name` + `set_attribute` | Defines the attribute used by a `-type category` blockage |
| `set_app_options -name place.coarse.enable_enhanced_soft_blockages -value true` | Prevents cells added during legalization/opt/CTS from later moving out of a soft blockage |

Blockage-honoring stages vary by type — hard: placement+legalization+optimization+CTS;
hard_macro: placement+legalization+optimization; soft/partial/category/register/rp_group/
allow_rp_only/allow_buffer_only: placement only.

### Placement bounds

| Command | Description |
|---|---|
| `create_bound -name b1 -boundary {llx lly urx ury} [-type soft\|hard] [-effort low\|medium\|high\|ultra] [objects]` | Move bound (soft honored at coarse placement only; hard also at legalization) |
| `create_bound -name b3 -exclusive -boundary {...} [objects]` | Exclusive move bound (only listed cells inside, all others outside) |
| `create_bound -name b4 -dimensions {width height} [objects]` | Soft/hard group bound (floating region) |
| `create_bound -name b6 -effort high [objects]` | Dimensionless group bound (no fixed shape, cells placed closer together) |
| `create_bound_shape` / `remove_bound_shapes` | Add/remove shapes on an existing move bound |
| `add_to_bound` / `remove_from_bound` | Add/remove objects from an existing bound |
| `report_bounds` / `get_bounds` / `get_bound_shapes` | Query placement bounds |
| `remove_bounds -all` (or named) | Removes placement bounds |

### Placement attractions

| Command | Description |
|---|---|
| `create_placement_attraction -name N [-region {...}] cells` | Soft constraint to place a group of cells near each other/a region/line/point |
| `add_to_placement_attraction` / `remove_from_placement_attraction` | Modify membership |
| `report_placement_attractions` / `get_placement_attractions` / `remove_placement_attractions` | Report / query / remove |

### Unmapped cell locations and cell spacing

| Command | Description |
|---|---|
| `set_cell_location -coordinates {x y} cell [-fixed] [-ignore_fixed]` | Fixes an unmapped leaf cell's location so it isn't moved during compile |
| `set_placement_spacing_label -name X -lib_cells {...} -side right\|left\|both` | Labels library cell sides for spacing rules |
| `set_placement_spacing_rule -labels {X Y} {min max}` | Defines invalid spacing range between two labels (or `SNPS_BOUNDARY`) |
| `report_placement_spacing_rules` | Reports spacing labels/rules |
| `remove_placement_spacing_rules -all \| -label L \| -rule {X Y}` | Removes spacing rules |

Note: cell spacing constraints are **session-only** — not saved with the block; must be
redefined every session.

## Placement and Legalization Settings (Application Options)

Selected application options (all set via `set_app_options -name <opt> -value <v>`):

| Option | Purpose |
|---|---|
| `place.coarse.handle_early_data` | Continues coarse placement despite inaccurate/overutilized constraints |
| `place.coarse.icg_auto_bound` / `icg_auto_bound_fanout_limit` | Auto group-bounds for ICG cells + fanout limit (default 40) |
| `place.coarse.max_density` / `congestion_driven_max_util` / `auto_density_control` | Controls placement density / congestion-driven max utilization |
| `place.coarse.cong_restruct_effort` / `cong_restruct_depth_aware` | Congestion-driven net restructuring effort / depth limiting |
| `place.coarse.congestion_layer_aware` | Per-layer congestion awareness |
| `place.coarse.increased_cell_expansion` / `congestion_expansion_direction` | Expands cell virtual area in low-routing-resource areas |
| `route.global.export_soft_congestion_maps` | Includes soft-routing-rule congestion in the map used for cell expansion |
| `place.coarse.wide_cell_use_model` | Wide-cell density modeling for advanced nodes |
| `place.coarse.pin_cost_aware` / `pin_density_aware` | Pin-cost-aware vs. pin-density-aware placement (node-dependent defaults, see Table 11) |
| `place.coarse.ndr_area_aware` | Accounts for NDR clock-net congestion during placement |
| `place.coarse.seq_array_icg_aware` | Accounts for sequential-array ICG placement |
| `place.coarse.enhanced_legalizer_driven_placement` | Legalization-aware coarse placement |
| `place.coarse.enable_dft_modeling` (`auto`) | DFT-connectivity-aware placement |
| `place.coarse.enhanced_low_power_effort` (`none\|low\|medium\|high`) | Dynamic-power-driven placement effort |
| `place.coarse.ir_drop_aware` + `ir_drop_default_target_high/low_percentage` / `_population` | IR-drop-aware placement cell categorization (requires Digital-AF + `SNPS_INDESIGN_RH_RAIL` license) |
| `set_placement_ir_drop_target VA high|low pct [-irdrop]` / `get_` / `report_` / `reset_placement_ir_drop_target` | Per-voltage-area IR-drop placement targets |
| `place.coarse.spread_repeater_paths` | Spreads repeater-cell chains to reduce clumping/congestion |
| `place.legalize.optimize_orientations` / `stream_place` (+`stream_effort`/`stream_effort_limit`) | Reduces large cell displacement during legalization |
| `place.legalize.optimize_pin_access_using_cell_spacing` | Pin-access-aware legalization (advanced nodes) |
| `place.legalize.enable_cldr` | Concurrent Legalize and Detail Route (pin-access DRC convergence) |
| `place.legalize.enable_advanced_prerouted_net_check` (+ `advanced_layer_access_check`, `advanced_libpin_access_check`) | Advanced PG-net physical DRC checks (advanced nodes) |
| `place.legalize.enable_advanced_legalizer` / `enable_advanced_legalizer_rules` / `optimize_pin_access_strategies` (`horizontal_align`, `avoid_high_pin_density`) | Advanced legalization algorithms |
| `place.legalize.enable_multi_cell_pnet_checks` / `enable_multi_cell_access_check` / `enable_multi_cell_track_capacity_check` | Multi-cell PG-net DRC checks |
| `place.legalize.enable_threaded_advanced_legalizer` | Multithreaded advanced legalization |
| `place.legalize.enable_variant_aware` (+ `enable_prerouted_net_check`, `enable_pin_color_alignment_check`, `pin_color_alignment_layers`) | Variant-aware legalization (swap cell variant instead of moving it) |

| Command | Description |
|---|---|
| `check_legality` | Checks legality (used with multithreaded advanced legalization) |
| `create_cell_groups` / `create_cell_group -name A [get_lib_cells ...]` (Library Manager, `lm_shell`) | Defines equivalent-cell variant groups during library prep |
| `report_cell_groups` | Reports equivalent cell groups (FC or Library Manager) |
| `analyze_lib_cell_placement -lib_cells [...] [-region ...] [-trials N] [-no_pdc] [-no_adv] [-threshold pct] [-max_cells N]` | Checks whether specific library cells are legally placeable; reports pass rate |

## Optimization Controls for Cells, Nets, Pins, Ports

| Command | Description |
|---|---|
| `uniquify {A1 A2 A3}` | Resolves multiply-referenced designs (except `dont_touch`) into unique copies; naming via `design.uniquify_naming_style` (default `%s_%d`) |
| `set_dont_touch [get_cells A] true \| false` | Preserves (or un-preserves) cells/nets/modules/designs during optimization |
| `report_dont_touch` / `remove_attributes <objs> dont_touch` | Reports / removes the `dont_touch` attribute |
| `set_size_only [get_cells name] true \| false` | Restricts a cell/instance to sizing only during optimization |
| `report_size_only -all` | Reports all `size_only` settings |
| `set_dont_touch_network [get_clocks CLK] [-clock_only] [-clear]` | Preserves a clock/data network (transitive fanout) during optimization |
| `set_ideal_network [all_fanout -flat -clock_tree]` | Marks clock fanout as ideal (pre-CTS) |
| `remove_ideal_network` | Removes ideal-network marking before CTS |
| `set_clock_uncertainty`, `set_clock_latency`, `set_clock_transition` | Model clock-tree effects pre-CTS for ideal-clock optimization |
| `set_auto_disable_drc_nets -none \| -all \| -constant {t\|f} \| -on_clock_network {t\|f} \| -scan {t\|f}` | Controls DRC checking on clock/constant/scan nets |
| `set_app_options -name opt.common.preserve_pin_names -value always \| never` | Restricts sizing to pin-name-equivalent cells only |
| `set_freeze_ports -clock \| -data \| -all [get_cells ...] true` | Prevents new ports being added to an existing hierarchical block |
| `report_freeze_ports` | Reports freeze-port settings |
| `set_isolate_ports {in3 out1} [-driver LIBCELL_BUFF] [-force] [-type inverter]` | Inserts isolation buffers/inverters at specified ports for timing-model accuracy |
| `set_fix_multiple_port_nets -all \| -feedthroughs \| -default [-buffer_constants]` | Fixes feedthrough/multi-output-port nets during early `compile_fusion` stages |
| `set_app_options -name opt.port.eliminate_verilog_assign -value true` | Fixes multiple-port nets during later `compile_fusion` stages |
| `set_allow_new_cells [get_modules M1] false` | Prevents new cells being added to a module/hierarchical cell |
| `create_voltage_area_rule -name N -allow_new_cells false -voltage_areas VA1` | Prevents new cells being added to a voltage area |
| `set_app_options -name opt.common.user_instance_name_prefix -value "CF_"` | Sets a name prefix for cells added on data nets (per-command: before `compile_fusion`/`clock_opt`/`route_opt`) |

## Preroute Optimization, Power, and Routing-Resource Settings

### Preroute optimization / RC estimation / via ladders / NDR

| Command / Option | Description |
|---|---|
| `set_app_options -name opt.common.use_route_aware_estimation -value auto\|true` | Global-route-layer-based (GRLB) RC estimation |
| `remove_route_aware_estimation` | Removes GRLB estimation before routing |
| `set_app_options -name opt.common.enable_rde -value true` | Route-driven estimation (RDE); auto-enabled under 16nm |
| `set_via_ladder_candidate [get_lib_pins ...] -ladder_name "VP4"` | Specifies via ladder candidates for a library pin (priority = call order) |
| `set_attribute [get_lib_pins ...] is_em_via_ladder_required true` | Requires an electromigration via ladder on a pin |
| `set_attribute [get_via_rules EMVP1] for_electro_migration true` | Marks a via rule as an EM via ladder |
| `set_app_options -name opt.common.enable_via_ladder_insertion -value true` | Enables via-ladder insertion for critical paths |
| `set_app_options -name route.global.insert_gr_via_ladders -value true` | Global-route-based via ladders |
| `create_routing_rule "ndr_1w2s" -multiplier_spacing 2` | Defines a nondefault routing rule |
| `report_routing_rules` | Reports routing rules |
| `set_app_options -name opt.common.optimize_ndr_user_rule_names -value {rule1 rule2}` | Prioritized NDR list for automatic assignment |
| `set_app_options -name compile.flow.optimize_ndr -value compile_fusion` | Enables automatic NDR assignment to critical nets |
| `set_app_options -name compile.flow.optimize_ndr_critical_range -value y` | Slack-range fraction of WNS for NDR candidate nets (default 0.05) |
| `set_app_options -name compile.flow.optimize_ndr_max_nets -value N` | Max nets considered for NDR assignment (default 2000) |
| `set_app_options -name opt.common.small_region_area_recovery -value true` | Area recovery in high-utilization regions |
| `set_app_options -name opt.common.advanced_logic_restructuring_mode -value none\|area\|timing\|power\|area_timing\|timing_power\|area_power\|area_timing_power` | Advanced logic restructuring target |
| `set_app_options -name opt.common.advanced_logic_restructuring_wirelength_costing -value high\|medium\|none` | Wirelength-cost tolerance during restructuring |

### Power setup

| Command | Description |
|---|---|
| `read_saif top.saif` | Reads a switching activity file (scenario-specific) |
| `set_switching_activity -mode \| -corner \| -scenario ...` | Manually sets switching activity |
| `report_activity` / `reset_switching_activity` | Reports / clears switching activity |
| `saif_map -start` | Starts RTL-to-gate name-mapping database (after read/elaborate) |
| `saif_map -write_map` / `-read_map` / `-write_map -type primepower -essential` | Persist/reload name-mapping; export for PrimePower |
| `saif_map -set_name \| -add_name [-inverted] \| -change_name \| -report \| -remove_name \| -reset \| -get_saif_names \| -get_object_names` | Manual control of the SAIF name-mapping database |
| `set_app_options -name power.use_generated_clock_scaling_factor -value on` + `set_power_clock_scaling -ratio 5 {CLK1 CLK2}` | Scales switching activity for clock-frequency mismatches |
| `write_saif top.saif` | Writes out (scaled) switching activity |
| `set_supply_net_probability -static_probability` [+ `-modes`/`-corners`/`-scenarios`] | Sets supply-net switching (on-state) probability for leakage scaling |
| `get_supply_net_probability` / `reset_supply_net_probability` | Query / reset supply probability |
| `set_app_options -name power.scale_dynamic_power_at_power_off -value true\|false` (default false) | Scales dynamic power by supply switching activity |
| `set_app_options -name power.scale_leakage_power_at_power_off -value true\|false` (default true) | Scales leakage power by supply switching activity |
| `set_scenario_status -leakage_power true SC1` | Enables leakage-power optimization for a scenario |
| `set_attribute [get_lib_cells ...] threshold_voltage_group HVT` | Tags library cells by Vt group |
| `set_threshold_voltage_group_type -type high_vt\|low_vt\|normal_vt {GROUP ...}` | Maps custom Vt groups to the 3 built-in types |
| `report_power` | Reports power (leakage mode via `power.leakage_mode` = `average`/state-dependent default) |
| `report_threshold_voltage_groups [-summary] [-detailed] [-hierarchy] [-hier_vt_groups ...] [-hier_threshold N] [-datapath_cells_only] [-standard_cells_only]` | Reports Vt-group cell usage |
| `set_scenario_status -dynamic_power true` | Enables dynamic-power optimization for a scenario |
| `set_qor_strategy -metric leakage_power\|total_power` + `-mode balanced\|extreme_power` | Power-flow optimization target/effort |
| `remove_attributes -quiet [get_lib_cells -quiet */*] threshold_voltage_group` + `set_attribute ... threshold_voltage_group LVT` | Sets up percentage-LVT-based optimization grouping |
| `set_multi_vth_constraint -low_vt_percentage -cost cell_count\|area` | Sets LVT percentage limit |
| `reset_multi_vth_constraint` / `report_multi_vth_constraint` | Reset / report LVT constraint |
| `set_indesign_primepower_options -fsdb ... -pwr_shell ...` (also `-ztdb`, `-num_processes`, `-submit_command`/`-host_names`, `-max_cores`, `-fsdbs`/`-ztdbs`, `-delay_shifted_event_analysis`) | Configures PrimePower In-Design activity update |
| `update_indesign_activity` | Runs PrimePower In-Design analysis, back-annotates gate-level SAIF |
| `set_app_options -name opt.common.power_integrity -value true` | Enables recommended power-integrity flow (DPS + IR-drop-aware placement) |
| `set_app_options -name opt.common.power_integrity_effort -value low` (default high) | Lowers power-integrity effort (won't sacrifice timing QoR as much) |
| `set_app_options -name opt.common.ir_drop_threshold -value pct` (default 8%) | Max voltage-drop target under power-integrity flow |
| `set_app_options -name clock_opt.flow.enable_irdrivenopt -value true` | Enables IR-driven sizing (needs RedHawk dynamic analysis results) |
| `set_app_options -name ccd.dps.focus_power_scenario -value {{S1 S2}}` | Scopes dynamic power shaping (DPS) to specific scenarios |
| `set_app_options -name ccd.dps.use_case_type -value autovector\|activity` | DPS internal power-analysis mode |
| `set_app_options -name ccd.dps.optimize_power_target_modes -value global_peak\|stepped_psgs` (default `stepped_psgs`) | DPS optimization goal |
| `set_app_options -name ccd.dps.optimize_setup_tradeoff_level -value low\|medium\|high` / `optimize_hold_tradeoff_level` | DPS power-vs-timing tradeoff |
| `set_app_options -name rail.analysis_type -value static\|dynamic\|dynamic_vcd\|dynamic_vectorless` | Voltage-drop analysis type for voltage-drop-aware placement |
| `analyze_rail -voltage_drop static -nets {VDD VSS}` | Runs RedHawk Fusion static/dynamic voltage-drop analysis |
| Manual DPS/IR-aware placement toggles: `opt.common.power_integrity` (false) + `compile.flow.enable_dps` / `compile.flow.enable_irap` / `clock_opt.flow.enable_irap` (true) | Manually enable DPS or IR-drop-aware placement per command instead of the mega flag |

### Routing resources

| Command | Description |
|---|---|
| `set_ignored_layers -min_routing_layer M2 -max_routing_layer M7 [-rc_congestion_ignored_layers {...}]` | Global min/max routing layer constraints (soft by default) |
| `route.common.global_min_layer_mode` / `global_max_layer_mode` (`allow_pin_connection`\|`hard`) | Changes global layer constraint strength |
| `report_ignored_layers` | Reports global layer constraints |
| `remove_ignored_layers -min_routing_layer \| -max_routing_layer \| -all \| -rc_congestion_ignored_layers {...}` | Removes global layer constraints |
| `set_routing_rule [get_nets n1] -min_routing_layer M2 -max_routing_layer M7 [-min_layer_mode ...] [-max_layer_mode ...] [-min_layer_mode_soft_cost ...] [-max_layer_mode_soft_cost ...]` | Net-specific layer constraints (min soft / max hard by default) |
| `route.common.net_min_layer_mode` / `net_max_layer_mode` (`soft`\|`allow_pin_connection`\|`hard`) + `_soft_cost` (`low`\|`medium`\|`high`) | Global default net-layer-constraint strength/cost |
| `set_routing_rule -clear` | Removes net-specific layer constraints (and any assigned NDR) |
| `set_clock_routing_rules -clocks CLK1 -net_type root\|internal\|sink -min_routing_layer M4 -max_routing_layer M7` (or `-nets {...}`) | Clock-tree layer constraints by net role |
| `set_clock_tree_options -root_ndr_fanout_limit 300` / `remove_clock_tree_options -root_ndr_fanout_limit` | Transitive-fanout threshold for classifying clock root nets |
| `set_app_options -list {cts.compile.topological_ndr true}` | Enables level-based (topologically sorted) clock NDR assignment |
| `set_attribute -objects [get_layers {M5 M7}] -name routing_direction -value vertical\|horizontal` | Sets/overrides a layer's preferred routing direction for the current block |
| `create_routing_guide -switch_preferred_direction` | Overrides `routing_direction` within a routing-guide area |

## Mega-Switch Commands and Early Data Check Manager

Mega-switch commands apply many setting changes at once for a specific situation.

| Command | Description |
|---|---|
| `set_technology -node 7 \| 12 \| ...` | Applies placement/legalization/routing/extraction settings for advanced nodes (cannot be changed once set; saved with `save_lib`) |
| `set_technology -report_only` | Reports technology-node settings without applying |
| `set_hpc_options -core A72 -stage clock_opt_cts \| clock_opt_opto \| route_auto \| route_opt` | Applies high-performance-core tuned settings per flow stage |
| `set_hpc_options -list` | Lists supported core types/stages |
| `set_qor_strategy -stage synthesis -metric timing\|leakage_power\|total_power [-mode balanced\|early_design\|extreme_power]` | Applies settings tuned for a target QoR metric |
| `set_qor_strategy -output script.tcl \| -report_only \| -diff_only` | Reviews the settings a QoR-strategy call would apply |

### Early Data Check Manager (general, beyond UPF)

Same commands as under UPF above (`set_early_data_check_policy`, `report_early_data_checks`,
`get_early_data_check_records`, `write_early_data_check_config`,
`remove_early_data_check_records`) — also covers design planning, optimization, placement,
legalization, and hierarchical-implementation data checks, not just UPF/multivoltage checks.

## Gotchas / Notes

- **`search_path` is first-match-wins**: the tool uses the first matching file found scanning
  left to right through `search_path`.
- **Library names cannot contain `/` or `:`** (enforced by `create_lib`).
- **Rebinding reference libraries does not rebind existing blocks** — `set_ref_libs -rebind`
  only updates the reference-library list; use `link_block -rebind` to update blocks already
  loaded in the design library.
- **`set_lib_cell_purpose` with wildcards excludes synthetic modules by default** — pair wildcard
  cell-usage restriction with `set_synlib_dont_use` to also cover synthetic (DesignWare) cells.
- **Target library subsets apply to hierarchical cells, not leaf cells**; `define_libcell_subset`/
  `set_libcell_subset` restrictions apply to leaf cells only (the two subset mechanisms are
  complementary, not interchangeable). A lower-level target library subset always supersedes a
  higher-level one.
- **`analyze`/`elaborate` vs. `read_verilog`**: `analyze`+`elaborate` is RTL-only; `read_verilog`
  is a specialized gate-level netlist reader and must never be used for RTL.
- **DEF version matters**: use DEF v5.8+ where possible — it supports more physical object/
  obstruction types. DEF 5.6 soft blockages require manually adding the
  `#SNPS_SOFT_BLOCKAGE` pragma (not needed from DEF 5.7 onward).
- **`read_def` ignores DEF objects that don't already exist in the block** except PG objects,
  unless `-add_def_only_objects` is specified.
- **UPF commands are locked down after `commit_upf`** — only `set_related_supply_net`,
  `connect_supply_net`, `set_design_attributes`, `set_port_attributes`, `find_objects`, and
  `set_scope` remain usable; to make further UPF changes you must `reset_upf` and reload.
- **`load_upf -scope` list rules are strict**: every element must resolve to exactly one valid
  (non-leaf-cell) instance, or the command errors and stops without applying UPF to *any* scope in
  the list (except the leaf-cell case, which just skips that one scope with a warning). Duplicate
  instance names reload UPF on the same scope and can produce expected redefinition errors.
  Wildcards that match more than one instance are rejected.
- **Single-voltage designs have an implicit UPF**: the default power domain created by
  `read_verilog` acts as the UPF spec; use `resolve_pg_netx` (not `commit_upf`) to resolve PG
  conflicts for single-voltage designs.
- **Isolation cells should be instantiated at RTL**, not solely inserted by FC — RTL instantiation
  avoids formal-verification errors, even though `create_mv_cells` can insert them.
- **Level shifters cannot be inserted inside a physical sub-block boundary** — the tool falls back
  to the source/parent domain in that case, and `ls_auto_insertion_sink_domain_support` is
  incompatible with any UPF `set_level_shifter` strategy (issues MV-665 and is ignored if one
  exists).
- **Voltage area stacking order matters for overlaps**: the *last-defined* shape is on top and
  wins the overlapped region; define outer voltage areas before inner ones for correct nesting,
  or the inner one gets masked/ignored.
- **Guard bands are included in a voltage area's effective boundary but NOT in its effective
  placeable area** — abutting shapes with guard bands become overlapping, not abutting.
- **Exclusive hard move bounds are not strictly exclusive during buffering** by default — the
  tool may add new cells into one if it improves QoR; set
  `opt.buffering.exclusive_hard_bound_buffering_mode` to 0 to honor it strictly.
- **Soft/partial/category/register/rp_group/allow_rp_only/allow_buffer_only placement blockages
  are honored during placement only** — not legalization, optimization, or CTS. Only hard and
  hard_macro blockages are honored more broadly (see table above) — a frequent source of
  "why did a cell end up inside my blockage" confusion.
- **Cell spacing constraints (`set_placement_spacing_label`/`set_spacing_label_rule`) are session-
  only** and are not saved with the block — must be redefined every session.
- **`dont_touch` prevents hierarchy ungrouping** and a child cell cannot have its `dont_touch`
  attribute removed while its parent module retains it; `dont_touch` has higher precedence than
  `boundary_optimization` and `size_only`.
- **Max fanout is a soft optimization goal only** — Fusion Compiler does not honor a hard maximum
  fanout DRC; `opt.common.max_fanout` is the closest equivalent and is a soft constraint.
- **Clock gating cannot be disabled** — if you don't specify clock-gating constraints, the tool
  still inserts one extra level of leaf-level ICG cells using default settings during compile.
- **Via-ladder priority is call order**: when you call `set_via_ladder_candidate` multiple times
  for the same pin, earlier calls have higher priority than later ones.
- **`uniquify` is destructive to collections**: the original (multiply-referenced) design is
  removed from memory after uniquification — any existing Tcl collections referencing it or its
  objects become invalid.
- **IR-drop-aware placement requires licenses**: Digital-AF and `SNPS_INDESIGN_RH_RAIL` license
  keys are required to perform IR-drop-aware placement.
- **Route-driven estimation (RDE) overrides GRLB**: when `opt.common.enable_rde` is enabled, the
  tool ignores `opt.common.use_route_aware_estimation` entirely.
- **`extreme_power` mode is metric-restricted**: specifying `set_qor_strategy -mode extreme_power`
  together with `-metric timing` is silently ignored in favor of `balanced` mode — it is only
  valid with `-metric leakage_power` or `-metric total_power`.
- **Once set, `set_technology -node` cannot be changed** for the rest of the session/library.
