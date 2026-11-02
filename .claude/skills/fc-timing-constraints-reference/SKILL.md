---
name: fc-timing-constraints-reference
description: >
  Use when doing hands-on timing debugging or constraint work in fc_shell: defining
  modes/corners/scenarios, creating clocks (real/virtual/generated), constraining
  timing paths (path groups, exceptions, input/output delays), setting operating
  conditions and derating (OCV/AOCV/POCV), constraining ports/nets (ideal networks),
  parasitic extraction (TLUPlus/StarRC/Fusion Signoff), and running timing analysis
  (report_timing, get_timing_paths, path-based analysis). Trigger phrases:
  "report_timing options", "how do I create a generated clock", "set_clock_groups",
  "multicycle path syntax", "AOCV vs POCV", "StarRC in-design extraction",
  "column order in timing report", "why is my path unconstrained". Reference
  extracted from the Synopsys Fusion Compiler Timing Analysis User Guide Y-2026.03.
allowed-tools: Read, Grep, Glob, Bash
---

# Fusion Compiler Timing Analysis Reference

Extracted from the Synopsys **Fusion Compiler Timing Analysis User Guide** (Y-2026.03) — a
companion volume to the main Fusion Compiler User Guide (covered by the `fc-overview-and-invocation`
and other `fc-*-reference` skills in this same skills directory). This skill is the deep-dive
reference for constraint authoring and timing debugging in `fc_shell`: modes/corners/scenarios,
clock definitions, path constraints/exceptions, PVT/derating, port/net constraints, parasitic
extraction, and `report_timing`/analysis commands. All commands below are copied verbatim from
the source guide.

## Modes, Corners, and Scenarios

A **mode** represents a functional mode; a **corner** represents a set of operating conditions
(PVT); a **scenario** is a mode+corner combination used for analysis/optimization.

```tcl
fc_shell> create_mode mode1
fc_shell> current_mode mode1
fc_shell> remove_modes {mode1 mode2}          ;# -all to remove all; removes associated scenarios too

fc_shell> create_corner corner1
fc_shell> current_corner corner1
fc_shell> remove_corners {corner1 corner2}    ;# -all to remove all; removes associated scenarios too

fc_shell> create_scenario -mode mode1 -corner corner1 -name scenario1
fc_shell> remove_scenarios {scenario1 scenario2}   ;# -all to remove all
```

Querying:
```tcl
current_mode                      ;# no args -> current mode
get_modes                         ;# -design, -filter, -of_objects
report_modes {mode1 mode2}        ;# no args -> all modes; shows associated scenarios + analysis types

current_corner
get_corners                       ;# -design, -filter, -of_objects
report_corners {corner1 corner2}

current_scenario
get_scenarios                     ;# -filter, -corners, -modes
report_scenarios -scenarios {scenario1 scenario2}   ;# or -modes / -corners
```

**Active analysis types** — `set_scenario_status`:

| Analysis type | Option |
|---|---|
| All | `-all` |
| None | `-none` |
| Setup time | `-setup true\|false` |
| Hold time | `-hold true\|false` |
| Leakage power | `-leakage_power true\|false` |
| Dynamic power | `-dynamic_power true\|false` |
| Max transition | `-max_transition true\|false` |
| Max capacitance | `-max_capacitance true\|false` |
| Min capacitance | `-min_capacitance true\|false` |
| Cell electromigration | `-cell_em true\|false` |
| Signal electromigration | `-signal_em true\|false` |

`-active false` temporarily disables ALL analysis for a scenario (settings retained); `-active true` re-enables them.

**Removing duplicates** (improves runtime/capacity):
```tcl
remove_duplicate_timing_contexts
```
Removes duplicate scenarios (same status), reassigns duplicate modes/corners to a common one. Does
not consider annotated switching activity when finding duplicate modes — reapply switching activity
after running it. If using `set_block_to_top_map`, manually update the mapping afterward; check with
`report_block_to_top_map`.

### Fusion Compiler Timing Constraints — classification

| Class | Examples | Scope |
|---|---|---|
| Mode-specific | clock definitions, max/min delay constraints | affects timing graph |
| Corner-specific | operating conditions, port load caps, parasitics/scaling, derating | affects calculated delay |
| Scenario-specific | input/output delays, clock latency/uncertainty/transition | mode+corner combo |
| Netlist-specific | ideal network settings (`set_ideal_network`) | all corners/modes/scenarios |

### Setting Timing Constraints

```tcl
fc_shell> read_sdc block.sdc
```
Caution: if the SDC file has no unit settings, units derive from the main logic library; if it does,
they must match the main logic library's units.

Recommended flow for a block with modes M1/M2, corner C, scenarios M1@C/M2@C:
```tcl
create_mode M1
create_mode M2
create_corner C
create_scenario -mode M1 -corner C -name M1@C
create_scenario -mode M2 -corner C -name M2@C

current_mode M1
read_sdc M1_mode.sdc
current_mode M2
read_sdc M2_mode.sdc
current_corner C
read_sdc C_corner.sdc;
current_scenario M1@C
read_sdc M1@C_scenario.sdc
current_scenario M2@C
read_sdc M2@C_scenario.sdc
```

### Converting an SDC File (BCWC -> OCV)

FC supports only OCV analysis. To split a best-case/worst-case SDC:
```tcl
fc_shell> create_mode my_mode

fc_shell> create_corner bc_corner
fc_shell> create_scenario -mode my_mode -corner bc_corner -name bc_scenario
fc_shell> set_scenario_status -setup false bc_scenario   ;# BC not used for setup

fc_shell> set_app_options -name time.convert_constraint_from_bc_wc -value bc_only
fc_shell> read_sdc bc_wc.sdc

fc_shell> create_corner wc_corner
fc_shell> create_scenario -mode my_mode -corner wc_corner -name wc_scenario
fc_shell> set_scenario_status -hold false wc_scenario    ;# WC not used for hold

fc_shell> set_app_options -name time.convert_constraint_from_bc_wc -value wc_only
fc_shell> read_sdc bc_wc.sdc

fc_shell> set_app_options -name time.convert_constraint_from_bc_wc -value none
```

### Importing Constraints From Design Compiler / IC Compiler

```tcl
dc_shell> write_timing_context -scenarios [get_scenarios -active true] -output BLK1_const
fc_shell> open_block BLK1
fc_shell> source BLK1_const/top.tcl
```
Output directory contains `top.tcl` (creates modes/corners/scenarios + populates constraints),
`scenario_<name>.tcl` (per-scenario constraints), `design.tcl` (scenario-independent design constraints).

### Removing SDC Constraints

```tcl
fc_shell> remove_sdc -modes M1 -corners {C1 C2} -scenarios {M1C1 M1C2}
fc_shell> remove_sdc -include case_analysis
fc_shell> remove_sdc -exclude ideal_network
```
`-design` removes design-specific constraints not tied to any mode/corner/scenario. See the
`remove_sdc` man page for valid `-include`/`-exclude` values.

## Defining Clocks

### Real Clocks
```tcl
fc_shell> create_clock -period 5.0 [get_ports CLK]
fc_shell> create_clock -period 4.0 -waveform {1.0 2.0} -name CLK_1 -add [get_ports CLK]
```
Default waveform: 50% duty cycle, rising edge at 0, falling edge at half-period. Without source
objects, `create_clock` creates a **virtual clock** instead.

### Virtual Clocks
```tcl
fc_shell> create_clock -period 5.0 -name CLK_VIR
```

### Generated Clocks
```tcl
fc_shell> create_generated_clock -name DIV2A -source [get_ports CLKA] -divide_by 2 [get_pins U15/Q]
fc_shell> create_generated_clock -name DIV2A_INV -source [get_ports CLKA] -divide_by 2 -invert [get_pins U15/QN]
fc_shell> create_generated_clock -name MULT2B -duty_cycle 75 -source [get_ports CLKB] -multiply_by 2 [get_pins U29/GC]
fc_shell> create_clock -period 2.2 -name CLKC [get_ports CLKC]
fc_shell> create_generated_clock -name DIV3C -edges {3 5 9} -edge_shift {2.2 2.2 2.2} -source [get_ports SYSCLK] [get_pins U41/QN]]
fc_shell> create_generated_clock -name CLKD_INV -divide_by 1 -combinational -source [get_ports CLKD] [get_pins U52/Y]
```
Key options: `-source` (master clock), `-divide_by`/`-multiply_by`/`-edges` (how waveform is
derived — pick exactly one method), `-name`, `-add` with `-master_clock` (additional generated
clock on same source), `-combinational` (only combinational paths considered for source latency),
`-invert`, `-preinvert`, `-duty_cycle` (with `-multiply_by`), `-edge_shift` (with `-edges`).

`report_clocks` shows `p` (propagated_clock), `G` (generated clock) attribute flags.

### Clock Network Effects

- **Latency** = source latency (clock source -> clock definition pin) + network latency (clock
  definition point -> register clock pin). Ideal network latency = estimated/explicit; propagated
  network latency = computed by the tool (use only after CTS).
- **Uncertainty** = clock jitter (variation between successive edges) + clock skew (different
  propagation delays) — skew only applies before CTS; after CTS it's covered by propagated latency.
- **Transition time** = rise/fall time of the clock signal.

### Specifying Clock Source Latency
```tcl
fc_shell> set_clock_latency 1.5 -source -early -dynamic 0.5 [get_clocks CLK1]
fc_shell> set_clock_latency 2.5 -source -late -dynamic 0.5 [get_clocks CLK1]
```
`-early`/`-late` give the most restrictive source-latency applied per startpoint/endpoint (setup:
late at startpoint, early at endpoint; hold: early at startpoint, late at endpoint). `-dynamic` =
cycle-to-cycle variation component. Scope: `-modes`, `-corners`, `-modes`+`-corners`, or `-scenarios`
(current scenario only by default). Remove: `remove_clock_latency`.

### Specifying Ideal Network Latency
```tcl
fc_shell> set_ideal_network ...                       ;# mark clock as ideal (do until CTS complete)
fc_shell> set_clock_latency -rise 1.2 [get_clocks CLK1]
fc_shell> set_clock_latency -fall 0.9 [get_clocks CLK1]
```
Must specify `-clock` if objects are pins/ports. `-rise`/`-fall` and `-min`/`-max` scope the
setting. If specified on both a pin/port and its clock object, the pin/port value wins and applies
to all downstream register clock pins. Remove: `remove_clock_latency`.

### Specifying Clock Uncertainty
```tcl
fc_shell> set_clock_uncertainty -setup 0.21 [get_clocks CLK1]
fc_shell> set_clock_uncertainty -hold 0.33 [get_clocks CLK1]
fc_shell> set_clock_uncertainty 2 -from [get_clocks CLKA] -to [get_clocks CLKB]
fc_shell> set_clock_uncertainty 2 -from [get_clocks CLKB] -to [get_clocks CLKA]
```
Simple uncertainty = single clock/port/pin object list. Interclock uncertainty = `-from`/`-rise_from`/
`-fall_from` and `-to`/`-rise_to`/`-fall_to` — must specify BOTH directions if paths exist both ways.
Remove: `remove_clock_uncertainty`.

### Specifying Clock Jitter
```tcl
set_clock_jitter       ;# cycle jitter (multi-cycle edges) vs duty-cycle jitter (0.5,1.5,... apart)
report_clock_jitter
remove_clock_jitter     ;# also removes from generated clocks automatically
```

### Specifying Ideal Clock Transition
```tcl
fc_shell> set_clock_transition 0.64 [get_clocks CLK1]
```
Default ideal transition = zero. `-rise`/`-fall`, `-min`/`-max` scoping; applies to all register
clock pins in the clock's transitive fanout. Remove: `remove_clock_transition`.

### Controlling the Clock Marking Behavior
```tcl
fc_shell> get_pins -filter "is_clock_used_as_data==true"
```
Pins where clock network crosses to data are "clock-to-data" pins (`is_clock_used_as_data=true`);
pure clock pins have `is_clock_used_as_clock=true`. To match PrimeTime's marking behavior:
```tcl
time.clock_marking = primetime     ;# default: native
```

### Enabling Clock-to-Data Analysis for Ideal Clocks
```tcl
time.enable_clock_to_data_analysis = true
```
By default an ideal clock's latency/transition is NOT used as the data arrival time/transition at
a clock-to-data pin; set this option to true to use it (propagated clocks always use it).

### Unateness of Clocks and Propagating a Specific Clock Sense
Clock signal can be positive unate, negative unate, or non-unate (e.g. through an XOR). Resolve
ambiguity with `set_sense`:
```tcl
fc_shell> set_sense -positive -clocks [get_clocks CLK1] [get_pins U29/z]
fc_shell> set_sense -negative -clocks [get_clocks CLK2] [get_pins U29/z]
fc_shell> set_sense -rise -clocks CLK1 inv2/Y
fc_shell> set_sense -fall -clocks CLK1 inv2/Y
fc_shell> set_sense -stop_propagation [get_pins U32/z]
```

### Creating Pulse Clocks
```tcl
fc_shell> create_generated_clock -name CLKP -source CLK -edges {1 1 3} [get_pins U21/z]
```
Edge-repeat convention: `{1 1 3}` = rising edge triggers high pulse, `{2 2 4}` = falling edge
triggers high pulse, `{1 3 3}` = rising edge triggers low pulse, `{2 4 4}` = falling edge triggers
low pulse.

Or, without a new clock domain:
```tcl
prompt> set_sense -pulse rise_triggered_high_pulse [get_pins U21/z]
```
Valid `-pulse` values: `rise_triggered_high_pulse`, `rise_triggered_low_pulse`,
`fall_triggered_high_pulse`, `fall_triggered_low_pulse`.

Nominal pulse width is 0 unless explicit source latency is given:
```
(high pulse width) = (fall network latency) - (rise network latency)
(low pulse width)  = (rise network latency) - (fall network latency)
```
```tcl
fc_shell> set_clock_latency -rise 0.6 [get_pins and2/z]
fc_shell> set_clock_latency -fall 1.1 [get_pins and2/z]
```

### Setting and Reporting Minimum Pulse Width Constraints
```tcl
set_min_pulse_width -high 0.6 reg1/CK
set_min_pulse_width -low 1.0 reg1/CK
report_min_pulse_width
report_constraints -min_pulse_width
remove_min_pulse_width
```

### Checking the Minimum Period
```tcl
report_min_period [-verbose] ...
report_constraints -min_period [-verbose] ...
fc_shell report_min_period -path_type full_clock uff2/CP ...
```
Report shows "open edge clock latency" (latest arrival of first edge, max delays) vs "close edge
clock latency" (earliest arrival of second edge, min delays, plus CRPR, minus clock uncertainty);
`actual period = close - open`; violates if less than the cell's `min_period` library constraint.

### Defining the Relationship Between Clock Groups
```tcl
fc_shell> set_clock_groups -physically_exclusive -group {CK1}
fc_shell> set_clock_groups -logically_exclusive -group {CK2 CK3} -group {CK4 CK5}
fc_shell> set_clock_groups -asynchronous -group {CK6} -group {CK7} -group {CK8}
```
`-physically_exclusive` (no coexistence, no path/crosstalk checks), `-logically_exclusive` (no
fixed phase relationship, no path checks, crosstalk still checked), `-asynchronous` (same as
logically exclusive but crosstalk uses infinite arrival windows). One `-group` = vs. all other
clocks; 2+ `-group`s = pairwise relationship. `-name`, `-allow_paths` (enable specific paths within
an asynchronous group). Remove: `remove_clock_groups`.

### Multiplexed Clock Exclusivity Points
```tcl
fc_shell> set_clock_exclusivity -type mux -output "U15/Z"
fc_shell> set_clock_exclusivity -type mux -output "U23/Z"
fc_shell> set_clock_exclusivity -type user_defined -inputs "OR1/A OR1/B" -output OR1/Z
fc_shell> set_app_options -name time.enable_auto_mux_clock_exclusivity -value true
fc_shell> set_disable_auto_mux_clock_exclusivity MUX32/Z
```
Manual exclusivity (`set_clock_exclusivity`) works regardless of the auto-mux option. Auto
inference only works for cells with `is_mux_cell` true (not random-logic muxes). Remove:
`remove_clock_exclusivity`.

Reporting:
```tcl
fc_shell> report_clocks -exclusivity
fc_shell> get_attribute -class pin [get_pins U53/Z] is_clock_exclusivity
```

### Reporting Clock Information
```tcl
fc_shell> report_clocks [get_clocks -filter "period <= 15.0" *]
```
By default: period, waveform, attrs, sources for all clocks; master source/name/waveform
modification for generated clocks. Options: clock names, `-skew` (ideal network characteristics:
latency/uncertainty/transition), `-group` (clock grouping info), `-modes`. Use `get_clocks`/
`all_clocks` to build collections; `get_clocks` vs `get_ports` disambiguates same-named objects.

### Removing Clocks
```tcl
remove_clocks            ;# real/virtual clocks from create_clock
remove_generated_clocks   ;# generated clocks from create_generated_clock
```

## Constraining Timing Paths

### Timing Paths and Path Groups
A path runs from a startpoint (register clock pin or input port) through combinational logic to
an endpoint (register data pin or output port). Paths are grouped into **path groups** (default:
one per clock, plus `**default**` for uncategorized/feedthrough/async paths) — optimized
independently, starting from the most critical path in each group.

### Creating Path Groups
```tcl
fc_shell> group_path -name slct -weight 2.5 -critical_range 5 -from [get_cells slct_reg]
fc_shell> group_path -name slct -from [get_ports slct_nxt]
fc_shell> group_path -default [get_ports slct_nxt] -through [get_pins U29/A] -through [get_pins U54/Y]
```
`-name` (create/assign group), `-default` (return paths to default group), `-from`/`-rise_from`/
`-fall_from`, `-through`/`-rise_through`/`-fall_through` (repeatable), `-to`/`-rise_to`/`-fall_to`,
`-weight`, `-critical_range`. Reporting/removal: `report_path_groups`, `remove_path_groups`.

### Path Delay Analysis for the Same Launch and Capture Clock
Setup checks data arrives in time for the next capture edge; hold checks data doesn't arrive
before the previous capture edge's data. Clock network delays (source/network latency,
uncertainty) apply on both launch and capture sides.

### Path Delay Analysis for Different Launch and Capture Clocks
```tcl
fc_shell> create_clock -period 10 -waveform {0 5} CLK1
fc_shell> create_clock -period 25 -waveform {5 12.5} CLK2
```
**Setup**: tool examines edge relationships over the LCM of the two periods; for each capture
edge, the launch edge is the nearest source-clock edge strictly before it; the most restrictive
relationship sets the max allowed path delay.
**Hold**: for each valid setup relationship, two hold checks — data launched by the setup launch
edge must not beat the previous capture edge; data launched by the next launch edge must not beat
the setup capture edge. Most restrictive sets the min allowed path delay.

### Introduction to Input and Output Delays
`set_input_delay` (arrival time relative to a launching clock) and `set_output_delay` (required
time relative to a capturing clock at an external device) must constrain every startpoint/endpoint
that is a port.

### Latch Loop Breaker
Aligns FC's latch-loop-breaker pins with PrimeTime's for correlation.
```tcl
report_latch_loop_groups
get_latch_loop_groups                 ;# -loop_breakers_only
report_qor
report_timing
```
Attribute: `is_latch_loop_breaker`.
```tcl
foreach a_loop_group [get_latch_loop_groups] {report_timing -from $a_loop_group -to $a_loop_group}
set_latch_loop_breaker -pin [get_pins latch1/D latch2/D]
report_latch_loop_groups
```

### Setting Input and Output Delays for Ports
```tcl
fc_shell> set_input_delay 4.5 -clock CLK1 [get_ports IN1]
fc_shell> set_input_delay 2.3 -clock CLK2 [get_ports IN1] -add_delay
fc_shell> set_output_delay 4.3 -clock CLK1 [get_ports OUT1]
```
`-clock` (rising edge reference; `-clock_fall` with `-clock` for falling edge; adds reference
clock's source/network latency unless `-source_latency_included`/`-network_latency_included` say
it's already included — `-network_latency_included` ignored for propagated clocks) OR
`-reference_pin` (uses all clocks reaching that pin unless `-clock` also given). `-rise`/`-fall`,
`-max`/`-min`, `-level_sensitive` (latch instead of edge FF), `-add_delay` (don't overwrite — needed
for multiple relative clocks on one port). Scope: `-modes`, `-corners`, `-modes`+`-corners`,
`-scenarios`. Remove: `remove_input_delay`, `remove_output_delay`.

#### Considering the Effect of Delays Through Driving Cells
```tcl
fc_shell> set_driving_cell -lib_cell AND2 -from_pin A [get_ports I1]
```

#### Effect of Input Delay on Clock Ports
Avoid:
```tcl
fc_shell> set_input_delay 2 -clock CLK [all_inputs]   ;# WRONG - includes clock ports
```
Instead:
```tcl
fc_shell> set_input_delay 2 -clock CLK [remove_from_collection [all_inputs] [get_ports CLK]]
```
Use `set_clock_latency -source` to define actual source latency on a propagated clock's source
pin/port (input delay on it is otherwise treated as source latency).

### Specifying Timing Exceptions
Four types: `set_false_path`, `set_max_delay`/`set_min_delay`, `set_multicycle_path`,
`set_path_margin`. Report: `report_exceptions`. Restore default: `reset_paths` or each command's
`-reset_path` option.

### Specifying False Path Exceptions
```tcl
fc_shell> set_false_path -from [get_pins reg2/CP] -through [get_pins U31/Z] -through [get_pins U15/Z] -to [get_pins reg7/D]
fc_shell> set_false_path -from [get_clocks ck1] -to [get_clocks ck2]
fc_shell> set_false_path -from [get_clocks ck2] -to [get_clocks ck1]
```
`-from`/`-rise_from`/`-fall_from` (clocks, sequential cells, clock pins, latch data pins,
input/inout ports, input-delay pins), `-through`/`-rise_through`/`-fall_through` (pins/ports/cells/
nets — if ALL paths through a point are false, prefer `set_disable_timing`), `-to`/`-rise_to`/
`-fall_to` (clocks, sequential cells, data pins, output/inout ports, output-delay pins). `-setup`/
`-hold`, `-rise`/`-fall` (default both). For whole clock-pair exclusion, `set_clock_groups` can be
more efficient. Remove: `set_false_path -reset_path` or `reset_paths`.

### Specifying Maximum and Minimum Path Delay Exceptions
```tcl
fc_shell> set_max_delay 12.0 -from [get_cells REGA] -to [get_cells REGB]
fc_shell> set_min_delay 2.0 -from [get_cells REGA] -to [get_cells REGB]
```
Same `-from`/`-through`/`-to` path-spec family. `-setup`/`-hold`, `-rise`/`-fall`. By default uses
clock latencies of clocked start/endpoints; `-ignore_clock_latency` ignores them. Remove:
`-reset_path` or `reset_paths`.

### Specifying Multicycle Path Exceptions
```tcl
fc_shell> set_multicycle_path -setup 2 -from [get_cells Reg4] -to [get_cells Reg5]
fc_shell> set_multicycle_path -hold 1 -from [get_cells Reg4] -to [get_cells Reg5]
```
Number of cycles + `-start`/`-end` (basis clock when launch/capture clocks differ — default: setup
relative to capture clock, hold relative to launch clock). `-setup N` (cycles for the path, default
1), `-hold N` (cycles to shift capture edge back relative to the valid setup relationship, default
0). `-rise`/`-fall`. Remove: `-reset_path` or `reset_paths`.

Hold-cycle formula: `(hold cycles) = (setup value) - 1 - (hold value)`.

### Specifying Path Timing Margin Exceptions
```tcl
fc_shell> set_path_margin 1.2 -from [get_cells Reg4] -to [get_cells Reg5]
```
Positive margin = tighter check; negative = looser. `-setup`/`-hold`, `-rise`/`-fall`. Stacks with
min/max-delay or multicycle exceptions; a false-path exception on the same path wins and the
margin is ignored. Remove: `set_path_margin -reset_path`.

### Specifying Exceptions Efficiently
Before reaching for `set_false_path`, consider `set_case_analysis`, `set_clock_groups`
(exclusive), or `set_disable_timing` — often cheaper. Avoid broad `-through`/wildcard specs.
Most-to-least efficient way to exclude all CLK2->CLK3 paths:
```tcl
fc_shell> set_false_path -from [get_clocks CLK2] -to [get_clocks CLK3]     ;# best: clock-domain only
```
vs. per-bit pin pairs, vs. wildcard pin collections — both far less efficient.

### Order of Precedence for Exceptions

**By exception type** (conflict priority, highest first): `set_false_path` > `set_max_delay`/
`set_min_delay` > `set_multicycle_path`. Non-conflicting pairs: two false-paths; min_delay +
max_delay; multicycle `-setup` + `-hold`; path_margin + any min/max/multicycle setting.

**By path specification** (highest to lowest): `-from pin` > `-to pin` > `-through` > `-from
clock` > `-to clock`. Combination priority (highest to lowest): `-from pin -to pin` > `-from pin
-to clock` > `-from pin` > `-from clock -to pin` > `-to pin` > `-from clock -to clock` > `-from
clock` > `-to clock`.

```tcl
fc_shell> set_max_delay 12 -from [get_clocks CLK1]
fc_shell> set_max_delay 15 -from [get_clocks CLK1] -to [get_clocks CLK2]   ;# wins for CLK1->CLK2 (more specific)
```

### Disabling Timing Paths Within Lower-Level Blocks
```tcl
set_timing_paths_disabled_blocks       ;# list subblocks, or -all_sub_blocks
remove_timing_paths_disabled_blocks
```

### Using Case Analysis
```tcl
fc_shell> set_case_analysis 0 [get_ports TEST_EN]
fc_shell> set_case_analysis rising [get_ports RESET]
```
Application options: `time.case_analysis_propagate_through_icg` (default stops at clock-gating
cells), `time.case_analysis_sequential_propagation` (default `never`),
`time.disable_case_analysis_ti_hi_lo`, `time.disable_case_analysis`. Report:
`report_case_analysis`, `report_disable_timing`. Remove: `remove_case_analysis`.

### Disabling Timing Arcs
```tcl
fc_shell> set_disable_timing my_lib/AND3
fc_shell> set_disable_timing {U17} -from A2 -to ZN
fc_shell> set_disable_timing {U37/A U51/Z}
```
Disabling applies a `size_only` attribute to the cell (keeps it from being removed, but it can
still be resized). Report: `report_disable_timing`.

### Enabling Preset and Clear Timing
```tcl
fc_shell> set_app_options -name time.enable_preset_clear_arcs -value true
```

### Introduction to / Specifying Data-to-Data Checks
```tcl
fc_shell> set_data_check -rise_from D2 -to D1 -setup 3.5
fc_shell> set_data_check -rise_from D2 -to D1 -hold 6.0
fc_shell> set_data_check -from D2 -to D1 -setup 3.5
fc_shell> set_data_check -from D2 -to D1 -hold 6.0
fc_shell> set_data_check -rise_from D2 -to D1 -setup 3.5
fc_shell> set_data_check -fall_from D2 -to D1 -hold 3.0
```
`-from`/`-rise_from`/`-fall_from` (related pin), `-to`/`-rise_to`/`-fall_to` (constrained pin),
`-setup`/`-hold`, `-clock` (names the clock launching the related-pin signal). Data checks don't
break the timing path unless the related-pin signal is itself a clock. Remove: `remove_data_check`
(does not remove library-defined checks).

### Library-Based Data Checks
Automatic for cells with nonsequential `timing_type` constraints (`non_seq_setup_rising`,
`non_seq_setup_falling`, `non_seq_hold_rising`, `non_seq_hold_falling`) as long as the related pin
isn't a clock. Controlled by:
```tcl
fc_shell> set_app_options -name time.enable_non_sequential_checks -value false   ;# default true
```
More accurate than `set_data_check` (slew-sensitive). Differs from PrimeTime (which always honors
these).

### Clock-Gating Checks
```tcl
fc_shell> set_clock_gating_check -setup 0.2 -hold 0.4 CLK1
```
By default applies to all gating elements; can scope to objects. `-setup`/`-hold` (default 0),
`-rise`/`-fall` (default both), `-high`/`-low` (override auto level detection based on
AND/NAND/OR/NOR gating logic). Only applies between a clock signal and a nonclock signal. Remove:
`remove_clock_gating_check`. Disable per-cell: `set_disable_clock_gating_check` /
`remove_disable_clock_gating_check`.

### Fanin-Based Sequential Clock Gating and Self-Gating (RTLA)
```
rtl_opt.clockgate.fanin_sequential = true     ;# enable fanin-based sequential clock gating
rtl_opt.clockgate.self_gating = true          ;# enable self-gating
```
Configure: `set_fanin_sequential_clock_gating_options`, `set_fanin_sequential_clock_gating_objects`,
`set_self_gating_objects`, `set_self_gating_options`, `set_global_self_gating_options`.
Report: `report_fanin_sequential_clock_gating_options`,
`report_fanin_sequential_clock_gating_objects`, `report_clock_gating`,
`report_self_gating_objects`, `report_self_gating_options`, `report_global_self_gating_options`.

## Operating Conditions and Derating

### Specifying the Operating Conditions
```tcl
set_process_number     ;# -early/-late (default both)
set_voltage             ;# -min for a different early value
set_temperature         ;# -min for a different early value
```
These apply to the current corner by default; `-corners` and `-object_list` scope them. Or specify
directly:
```tcl
set_operating_conditions   ;# -min/-max for early/late only; current corner only
```
`report_lib` lists conditions available in a library. Recommendation: pick one method; if
combining, call `set_operating_conditions` first, then override with the individual commands.

### Creating and Using Scaling Groups
```tcl
fc_shell> define_scaling_lib_group {typ_v1t1.db typ_v1t2.db typ_v2t1.db typ_v2t2.db}
```
`-reflib` (restrict library search), `-name` (default auto-named `slg_n`). Interpolation:
```tcl
time.nonlinear_scaling = true    ;# nonlinear (needs >=3 libs, better low-V/advanced-node correlation)
                                   ;# false (default) = linear
```
```tcl
fc_shell> write_script -include scaling_lib_groups -output blk1_slg   ;# or -exclude scaling_lib_groups
```
Remove: `remove_scaling_lib_group`. Usage:
```tcl
fc_shell> set_scaling_lib_group -corners C1 SG1
fc_shell> set_scaling_lib_group -corners C2 -none      ;# or -all
```
`-min`/`-max` scope to delay direction. Report: `report_corners`.

### Using Process Labels for PVT Matching
```tcl
icc2_lm_shell> read_db -process_label fast fast_lib_0p95v125c.db
fc_shell> create_corner c_fast
fc_shell> set_process_label -corners c_fast fast
```

### Reporting PVT Information
```tcl
report_pvt
```
Attributes: `process_label_early/late`, `process_number_early/late`, `voltage_early/late`,
`temperature_early/late`, `effective_*` equivalents, and `*_mismatches` counts.

### On-Chip Variation (OCV) Delay Analysis
OCV applies min/max delays simultaneously to different path legs:

| | Launch clock path | Data path | Capture clock path |
|---|---|---|---|
| **Setup** | late clock, max delay, late derate, worst-case OpCond | max delay, late derate, max OpCond | early clock, min delay, early derate, min OpCond |
| **Hold** | early clock, min delay, early derate, best-case OpCond | min delay, early derate, min OpCond | late clock, max delay, late derate, max OpCond |

### Specifying the Timing Derating Factors
```tcl
fc_shell> set_timing_derate -early 0.9 -late 1.2
```
`-early`/`-late` (required), object scope (leaf/hierarchical cell, lib cell — default current
block), `-rise`/`-fall`, `-min_pulse_width`/`-min_period`, `-clock`/`-data` (default both),
`-net_delay`/`-cell_delay`/`-cell_check` (default all), `-dynamic`/`-static` (net_delay
sub-components), `-corners`, `-increment`. Report: `report_timing_derate`,
`report_min_pulse_width -derate`, `report_min_period -derate`. Reset: `reset_timing_derate`.

### Introduction to AOCV
Applies derate factors that vary with path depth (levels of logic) or physical distance instead
of a flat OCV factor — longer/deeper paths get less pessimistic derating. Flow: set up ->
apply data -> verify data -> analyze/optimize.

#### Setting Up for AOCV Analysis
```
time.aocvm_enable_analysis = true
time.aocvm_analysis_mode = separate_launch_capture_depth   ;# default
                           | combined_launch_capture_depth
                           | separate_data_and_clock_metrics
time.ocvm_enable_distance_analysis = true   ;# default false — adds physical-distance derating
time.aocvm_enable_single_path_metrics = true
time.ocvm_precedence_compatibility = true    ;# ignore OCV derate where AOCV derate exists
```
Default precedence (highest to lowest) when both exist: OCV-on-leaf-cell > AOCV-on-lib-cell >
OCV-on-lib-cell > AOCV-on-hier-cell > OCV-on-hier-cell > AOCV-on-design > OCV-on-design.

#### Setting/Resetting AOCV Table Groups
```tcl
fc_shell> set_aocvm_table_group A1 {cell1 cell2 cell3}
fc_shell> reset_aocvm_table_group cell1
```

#### Applying AOCV Data
```tcl
fc_shell> read_ocvm -corners [all_corners] IST.aocvm
fc_shell> set_timing_derate -aocvm_guardband -early 0.95
fc_shell> set_timing_derate -aocvm_guardband -late 1.05
fc_shell> set_aocvm_coefficient 1.5 [get_lib_cells lib_fast/MGX16]
```
Remove: `remove_ocvm`. Precedence (file-based, highest to lowest): lib-cell > hier-cell > design.

#### File-Based AOCV Data
Binary/compressed, produced by PrimeTime's `write_binary_aocvm`. Plain-text fields: `version`,
`ocvm_type: aocvm`, `group_name`, `object_type` (`design|cell|lib_cell`), `rf_type`, `delay_type`
(`cell|net`), `derate_type` (`early|late`), `path_type` (`clock|data`), `object_spec`, `voltage`,
`depth`, `distance`, `table`. Comments via `//`.
```
version        4.0
ocvm_type:     aocvm
group_name:    core_tables
object_type:   design
rf_type:       rise fall
delay_type:    cell
derate_type:   late
path_type:     clock
object_spec:
voltage:       1.2
depth:         123
distance:      100 1000
table:         1.21 1.11 1.23 1.16 \
               1.09 \
               1.14
```

#### Verifying AOCV Data
```tcl
fc_shell> report_ocvm -type aocvm [get_timing_arcs -from U57/A -to U57/Z]
fc_shell> report_ocvm -type aocvm [get_lib_cells liba/inv2x]
fc_shell> report_delay_calculation -derate
```

### Parametric On-Chip Variation (POCV)
Statistical mode: `delay = nominal_delay + s*P` where sigma either comes from the library or is
computed from a file coefficient `C`: `sigma = C * nominal_delay`. Default reported slack =
`nominal_slack - 3*sigma`.

Key application options: `time.enable_constraint_variation`, `time.enable_slew_variation`,
`time.enable_via_variation`, `time.ocvm_enable_distance_analysis`, `time.pocvm_corner_sigma`,
`time.pocvm_enable_analysis`, `time.pocvm_enable_extended_moments`,
`time.pocvm_enable_delay_slew_correlation`, `timing_pocvm_max_transition_sigma`,
`time.pocvm_precedence`, `timing_use_slew_variation_in_constraint_arcs`.

Key commands: `read_ocvm`, `read_ivm`, `report_delay_calculation -derate`, `report_ocvm -type
pocvm`, `report_ivm`, `report_timing -variation`, `report_timing_derate
-pocvm_coefficient_scale_factor`, `report_timing_derate -pocvm_guardband`, `reset_timing_derate
-pocvm_coefficient_scale_factor`, `reset_timing_derate -pocvm_guardband`, `set_timing_derate
-pocvm_coefficient_scale_factor`, `set_timing_derate -pocvm_guardband`, `set_timing_derate
-pocvm_subtract_sigma_factor_from_nominal`.

Data sources: library-based (LVF tables in `.db`, needs Library Manager K-2015.06-SP1+) or
file-based (`read_ocvm`, delay-only, one coefficient per cell/design). Precedence controlled by
`time.pocvm_precedence` = `file` (default) | `library` | `lib_cell_in_file`.

Converting AOCV->POCV:
```tcl
fc_shell> set_app_options -name time.aocvm_enable_analysis -value false
fc_shell> set_app_options -name time.pocvm_enable_analysis -value true
fc_shell> read_ocvm -corners [all_corners] ./aocv.txt
fc_shell> convert_aocv_pocv -depth 1 -corners [all_corners]
```

Full setup example:
```tcl
fc_shell> set_app_options -name time.pocvm_enable_analysis -value true
fc_shell> set_app_options -name time.pocvm_corner_sigma -value 3.5 -block [current_block]
fc_shell> set_pocvm_corner_sigma -corners corner1 4.0
fc_shell> set_app_options -name time.enable_slew_variation -value true
fc_shell> set_app_options -name time.enable_constraint_variation -value true
fc_shell> set_app_options -name time.pocvm_enable_extended_moments -value true
fc_shell> set_app_options -name time.ocvm_enable_distance_analysis -value true
fc_shell> foreach_in_collection corner [all_corners] { current_corner $corner ; read_ocvm $corner.distance_derate.pocv }
fc_shell> read_ocvm coefs.pocv
fc_shell> set_timing_derate -cell_delay -pocvm_guardband -early 0.98
fc_shell> set_timing_derate -cell_delay -pocvm_guardband -late 1.03
fc_shell> set_timing_derate -net_delay -pocvm_coefficient_scale_factor -early 0.86
fc_shell> set_timing_derate -net_delay -pocvm_coefficient_scale_factor -late 1.16
fc_shell> set_timing_derate -cell_check -early -pocvm_subtract_sigma_factor_from_nominal 0.75
fc_shell> report_timing -variation -derate
```
Query POCV statistical attributes (`.mean`, `.std_dev`, `.skewness`):
```tcl
fc_shell> set path [get_timing_path -to reg_14/D]
fc_shell> get_attribute $path variation_slack.mean
fc_shell> foreach_in_collection p [get_attribute $path points] { echo [get_object_name [get_attribute $p object]] [get_attribute $p variation_arrival.mean] }
```
Attributes: `variation_arrival`, `variation_common_path_pessimism`,
`variation_endpoint_clock_latency`, `variation_endpoint_hold_time_value`,
`variation_endpoint_recovery_time_value`, `variation_endpoint_removal_time_value`,
`variation_endpoint_setup_time_value`, `variation_increment`, `variation_required`,
`variation_slack`, `variation_startpoint_clock_latency`, `variation_transition`.

### Clock Reconvergence Pessimism Removal (CRPR)
```
time.remove_clock_reconvergence_pessimism = true   ;# default false — increases runtime/memory
time.clock_reconvergence_pessimism = same_transition | normal (default)
time.crpr_remove_clock_to_data_crp = true          ;# default false
```
```tcl
fc_shell> report_crpr -from [get_pins ffa/CP] -to [get_pins ffd/CP] -setup
```
Note: CRP shown by `report_crpr` can differ slightly from `report_timing` (which merges nearby
points for efficiency).

### Thermal-Aware Static Timing Analysis
```tcl
fc_shell> set_app_options -name time.enable_thermal_analysis -value true

fc_shell> set_app_options -name thermal.tech_file -value test.ITF
fc_shell> set_app_options -name thermal.grid_resolution -value {10 10}
fc_shell> set_app_options -name thermal.database -value <scenario_name>.THB
fc_shell> analyze_thermal

fc_shell> open_fusion_thermal_result -result /path/to/thermal_map_dir

fc_shell> read_thermal_info -derate ./thermal_derate_side_file
fc_shell> remove_thermal_info -derate

fc_shell> report_thermal_info -derate
fc_shell> report_timing -derate
fc_shell> report_delay_calculation -derate -from U9/I -to U9/Z

fc_shell> set_scenario_status [get_scenarios *] -thermal true
```

## Constraining Ports and Nets

### Drive Characteristics at Input/Inout Ports
```tcl
fc_shell> set_driving_cell [get_ports I2] -lib_cell AND2 -from_pin A -input_transition_rise 0.5 -input_transition_fall 0.5
fc_shell> set_drive 2.0 {A B C}
fc_shell> set_input_transition 0.5 {A B C}
```
`set_driving_cell` is more accurate (tool derives drive resistance/transition + DRC inheritance
from the external cell). `-lib_cell`/`-library`, `-rise`/`-fall`, `-min`/`-max`, `-pin`,
`-from_pin`, `-input_transition_rise`/`-input_transition_fall`, `-dont_scale`, `-no_design_rule`,
`-multiply_by`. If both methods used, driving-cell values win. Scope: `-modes`, `-corners`,
`-modes`+`-corners`, `-scenarios`. Report: `report_ports -drive`.

**Removing drive info:**

| To remove | Use |
|---|---|
| Driving cell | `remove_driving_cell` |
| Drive resistance | `set_drive 0.0` |
| Input transition | `set_input_transition 0.0` |
| All drive/user data | `reset_design` |

### Specifying Port Load Capacitance
```tcl
fc_shell> set_load 3.5 [all_inputs]
fc_shell> set_load 5 [all_outputs]
```
`-rise`/`-fall`, `-min`/`-max`, `-wire_load` (or with `-pin_load` for both; default is pin load).

### Introduction to Ideal Networks
An **ideal network** is exempt from timing updates, optimization, and DRC fixing (zero ideal
capacitance by default). Source object propagates through fanout until it hits a sequential cell,
a point with no forward timing arc, or a non-ideal object. If overlapping a clock network, clock
timing settings override ideal timing on the overlap.

```tcl
fc_shell> set_ideal_network [get_ports P1]     ;# -no_propagate to stop at logic gates
report_ideal_network
remove_ideal_network
```
Retrieving ideal objects:
```tcl
get_nets -filter "ideal_net == true"
get_pins -filter "ideal_network_source == true"            ;# add ideal_network_options == 1 for -no_propagate sources only
get_ports -filter "ideal_network_source == true"
```
Ideal latency/transition:
```tcl
set_ideal_latency
set_ideal_transition
remove_ideal_latency
remove_ideal_transition
```
`set_input_delay` is still applicable on ideal networks (treated as off-block/source latency).

### Ignoring Net Delays During Timing Analysis
```
time.delay_calculation_style = zero_interconnect   ;# ignore net delay, cell delay only
time.delay_calculation_style = auto                ;# reset to default
```

## Parasitic Extraction

Three postroute engines: native **TLUPlus** (`extract.starrc_mode = none`), default **Fusion
Signoff Extraction** (StarRC engine, `extract.starrc_mode = fusion_adv`), and **StarRC In-Design
Extraction** (`extract.starrc_mode = in_design`, requires StarRC license). Preroute/partially
routed always uses native TLUPlus.

### TLUPlus Extraction
```tcl
fc_shell> read_parasitic_tech -tlup my.tlup -layermap my.layermap -name para1
fc_shell> set_parasitic_parameters -early_spec para1
```
`read_parasitic_tech`: `-tlup` (required), `-layermap`, `-sanity_check none|advanced` (default
basic), `-name` (default: TLUPlus base filename). Note: StarRC N-2017.12+ `nxtgrd` files can also
be read here.
`set_parasitic_parameters`: `-corners` (default current corner), `-early_spec`/`-late_spec`,
`-early_temperature`/`-late_temperature`, `-library` (default: current design library). Only one
early + one late model per corner — can be changed at any time (e.g. switch to non-emulation
TLUPlus after metal fill insertion).
```tcl
update_timing     ;# triggers extraction automatically; explicit call if needed
```

Two TLUPlus file kinds: **emulation** (used before metal fill insertion) and **non-emulation**
(usable before and after — metal impact modeled via virtual metal fill pre-insertion, real metal
fill post-insertion). Relative/no-path filenames are located via the `search_path` variable.

#### TLUPlus Layer Mapping File

Needed when TLUPlus layer names don't match the technology file's layer names (`-layermap` option
on `read_parasitic_tech`). Syntax:
```
conducting_layers
tf_metal_layer_name1 ... tf_metal_layer_namen
ITF_metal_layer_name1 ... ITF_metal_layer_namen

via_layers
tf_via_layer_name1 ... tf_via_layer_namen
ITF_via_layer_name1 ... ITF_via_layer_namen
```
Comments: lines starting with `*` or `#`.

### Fusion Signoff Extraction
```
extract.starrc_mode = fusion_adv
extract.incremental_fusion = 1     ;# set before routing, reuses GPD RC data for ECO route
```
```tcl
fc_shell> set_starrc_in_design -config <file>
fc_shell> report_starrc_in_design
fc_shell> update_timing -full     ;# force reextraction before report_timing/report_qor/write_parasitics
```
Config file keys: `CORNER_GRD_FILE`, `MAPPING_FILE`. Note: if `starrc_mode = fusion_adv`,
`-honor_mask_constraints` of `set_extraction_options` must be `true`.

### StarRC In-Design Extraction
```
extract.starrc_mode = in_design
```
```tcl
fc_shell> set_starrc_in_design -mode icc2_centric -config <file>   ;# or -mode starrc_centric
fc_shell> check_starrc_in_design -effort low|medium|high
```
Config keys: `SIGNOFF_IMAGE`, `CORNER_GRD_FILE`, plus `MAPPING_FILE` (implementation mode) or
`COMMAND_FILE` (signoff mode).
`check_starrc_in_design -effort low` (default) checks file paths only; `medium` additionally
writes the generated StarRC command file to `Check_StarRC_moduleName_nnnnn`; `high` additionally
invokes StarRC there.

### Parasitic Scaling Factors
```tcl
fc_shell> set_extraction_options -late_cap_scale 1.1 -early_cap_scale 0.95
```
Default 1.0 for all scaling factors. Report: `report_extraction_options`. Saved with `save_block`.

### Virtual Metal Fill (VMF)
```tcl
fc_shell> set_extraction_options -virtual_metalfill_extraction floating    ;# or grounded
fc_shell> set_extraction_options -virtual_metalfill_parameter_file vmf.param
```
Four VMF parameter-file formats (support varies by engine):

| Format | TLUPlus | Fusion Signoff | StarRC In-Design |
|---|---|---|---|
| Basic VMF | Yes | Yes (basic only) | No |
| Advanced VMF (StarRC VMF) | Yes (partial) | Yes | Yes |
| VMF option file | No | Yes (advanced only) | Yes |
| IC Validator `.rh` file | No | Yes (advanced only) | Yes |

Basic VMF format: `db_layer_name fill_width net_fill_space` (per row); needs no StarRC license.
Advanced VMF (StarRC VMF) adds ~15 parameters; requires StarRC license and:
```tcl
fc_shell> set_app_options -name extract.fusion_starrc_vfm -value advanced
fc_shell> set_extraction_options -real_metalfill_extraction none -virtual_metalfill_extraction floating -virtual_metalfill_parameter_file StarRC_vmf_parameter_file
```
`.rh` file is generated by `signoff_create_metal_fill`.

### Coupling Capacitance, Loop Breaking, Writing/Back-Annotating Parasitics
```tcl
fc_shell> set_app_options -name extract.enable_coupling_cap -value true   ;# coupling cap on detailed-routed nets
```
```
extract.cut_loop = false    ;# don't break resistance-network loops (improves StarRC correlation, slower)
```
```tcl
fc_shell> write_parasitics -output <name>            ;# -corner, -format gpd, -no_name_mapping, -hierarchical
fc_shell> read_parasitics -corner_spef {{C1 C2} TOP_C1C2.spef} -corner_spef {{C3 C4} TOP_C3C4.spef}
fc_shell> read_parasitics -block BLK -corner_spef {{C1 C2} BLK_C1C2.spef} -corner_spef {{C3 C4} BLK_C3C4.spef}
```
GPD back-annotation: `-gpd <path>` or `-gpd_attach` (reads parasitics attached in the current
block, skipping `update_timing` extraction). `write_parasitics` with Fusion Signoff Extraction
requires a StarRC license.

## Performing Timing Analysis

### Controlling Delay Calculation (PTDC)
With Library Manager O-2018.06+ cell libraries, FC automatically uses the PrimeTime delay
calculation engine during postroute `route_opt`. Older libraries trigger `TIM-260`. Use
`check_consistency_settings` to keep FC/PrimeTime settings aligned.

**Signal integrity (SI) delay analysis:**
```tcl
fc_shell> set_si_delay_analysis -ignore_arrival {net1 net2}
fc_shell> report_si_delay_analysis -ignored_arrival
fc_shell> remove_si_delay_analysis -all
```
`set_si_delay_analysis [-ignore_arrival <net_list>] [-scenarios <scenario_list>]` — makes the
analysis more conservative by giving ignored-arrival aggressors an infinite switching window.
`report_si_delay_analysis [-ignored_arrival] [-nosplit] [<net_list>]`.
`remove_si_delay_analysis [-ignore_arrival <net_list>] [-scenarios <scenario_list>] [-all]`.

### Ignoring Net Delay
```
time.delay_calculation_style = zero_interconnect
```

### Multiple-Input Switching Analysis
```tcl
fc_shell> set_multi_input_switching_coefficient ...
fc_shell> set_app_options -name time.enable_multi_input_switching_analysis -value true
fc_shell> set_app_options -name time.enable_multi_input_switching_timing_window_filter -value false
```

### Waveform Propagation Using CCS Models
```tcl
fc_shell> set_app_options -name time.enable_ccs_rcv_cap -value true
fc_shell> set_app_options -name time.delay_calc_waveform_analysis_mode -value full_design
```
Requires CCS data from Library Manager M-2016.12-SP2+.

### Identifying and Resolving Infeasible Paths
```tcl
fc_shell> compute_infeasible_path_overrides -verbose -output out.tcl
fc_shell> compute_infeasible_path_overrides -apply_override_constraints
```
Generated path margins are tagged `-comment SYNOPSYS_INFEASIBLE_PATH_OVERRIDE`; remove with:
```tcl
fc_shell> remove_path_margin -comment SYNOPSYS_INFEASIBLE_PATH_OVERRIDE
```

### Reporting Timing Paths — `report_timing` (most-used command)

Default: worst max-delay (setup) path across all setup-enabled scenarios in the current block.
Use `-delay_type` for min-delay (hold) analysis.

**Scope:** `-modes`, `-corners`, `-scenarios`.

**Path filtering:** `-groups`, `-from`/`-rise_from`/`-fall_from`, `-to`/`-rise_to`/`-fall_to`,
`-through`/`-rise_through`/`-fall_through`, `-start_end_pair`, `-max_paths`/`-nworst`,
`-slack_lesser_than`, `-exclude`, `-rise_exclude`, `-fall_exclude`.

**Content:** `-nets`, `-physical`, `-attributes`, `-input_pins`, `-include_hierarchical_pins`,
`-transition_time`, `-capacitance`, `-exception` (slower — reports dominant false-path/multicycle/
min-max-delay exception per path), `-process`, `-voltage`, `-temperature`, `-derate`,
`-crosstalk_delta`, `-variation` (POCV mean/sigma), `-skip_transparency_window`,
`-start_end_type`.

**Formatting:** `-path_type`, `-report_by`, `-sort_by`, `-significant_digits`, `-nosplit`.

```tcl
fc_shell> report_timing
```
Sample report header: `-path_type full -delay_type max -nworst 1 -max_paths 1 -report_by design
-nets -physical -attributes`. Attribute legend: `b` black-box, `s` size_only, `d` dont_touch, `u`
dont_use, `g` generic, `h` hierarchical, `i` ideal, `n` noncombinational, `E` extracted timing
model, `Q` Quick timing model.

#### Controlling the Column Order in a Timing Report
```tcl
fc_shell> set_app_options -name time.report_timing_column_order -value {point incr path cap fanout trans}
```
Valid values: `point`, `incr`, `path`, `cap`, `fanout`, `trans`, `derate`, `mean`, `sensit`.

#### Reporting Unconstrained Timing Paths
By default, `report_timing` and `get_timing_paths` skip unconstrained paths (slack = infinity).
```tcl
fc_shell> set_app_options -list {time.report_unconstrained_paths true}
fc_shell> report_timing [filter_collection [get_timing_paths -max_paths 200000 -to [all_outputs]] slack=="INFINITY"]
```

### Performing Path-Based Analysis (PBA)
Default is graph-based analysis (GBA, conservative — merges timing at reconverging nodes). Use
`-pba_mode` with `report_timing`, `report_global_timing`, `report_qor`, `get_timing_paths`:

| `-pba_mode` value | Behavior |
|---|---|
| `none` (default) | Graph-based analysis |
| `path` | GBA selects paths, PBA reports their timing |
| `exhaustive` | PBA used exhaustively to find+report paths (can be slow — limit with `time.pba_exhaustive_endpoint_path_limit`) |

`time.pba_derate_only_mode = true` restricts PBA to adjusting derate values only.

### Reporting the Logical DRC Violations
```tcl
fc_shell> report_constraints
```
Checks by default: `-min_delay` (hold), `-max_delay` (setup), `-max_transition`,
`-max_capacitance`, `-min_capacitance`. `-all_violators` shows every violation, not just the
worst per constraint.

### Generating a Global Summary of Timing Violations
```tcl
fc_shell> report_global_timing
```
Reports WNS/TNS/NUM, broken into reg->reg / in->reg / reg->out / in->out buckets, for setup and
hold separately. Scope: `-delay_type`, `-groups`, `-corners`, `-modes`, `-scenarios`.
`-enable_multiple_categories_per_endpoint` reports the worst slack per path category per endpoint
(an endpoint can have multiple categories).

### Reporting the QoR
```tcl
fc_shell> report_qor
```
Scope: `-modes`, `-corners`, `-scenarios`. Shows per-scenario path-group WNS/TNS/violation counts,
levels of logic, critical path length/slack/period, cell counts, area, and design-rule violation
counts. A leaf cell counts as a "macro" if non-hierarchical with `is_macro_cell` set.

### Generating and Analyzing a QoR Snapshot
```tcl
fc_shell> create_qor_snapshot -name func1 -scenarios func1
fc_shell> report_qor_snapshot
fc_shell> query_qor_snapshot -name func1 -display -filters "-wns -2.0,-1.0"
fc_shell> query_qor_snapshot -name func1 -display -filters "-logic_level 10, "
fc_shell> remove_qor_snapshot
```
Stored under `./snapshot` by default; change via `time.snapshot_storage_location`. `-display`
shows results in the FC GUI.

### Reporting Cells With Large Delays
```tcl
check_cell_delay          ;# -delay_threshold (default: cell delay > 30% of path slack up to that cell)
```

### Reporting the Delay of a Timing Arc
```tcl
fc_shell> report_delay_calculation -from u0_3/p0/mul0/m0_U1_INT_SUMR_reg_1_/CLK -to u0_3/p0/mul0/m0_U1_INT_SUMR_reg_1_/QN
```
`-from`/`-to` (cell input/output pins, or net driver/load pins). Default: current scenario;
`-mode`/`-corner` or `-scenario` to pick others.

### Reporting Clock/Data Arrival Time at Pins/Ports
```tcl
fc_shell> get_attribute [get_pins U50/Y] arrival_window
fc_shell> get_attribute [get_pins CT_BUF_7/Y] clock_arrival_window
```
`arrival_window` = data-net arrival (clock name, launch edge, min/max rise/fall times).
`clock_arrival_window` = clock-net arrival (clock name, active edge, min/max rise-or-fall time
based on active edge). Multiple clocks reaching the pin -> one window reported per clock.

### Checking Timing Constraints and Settings
```tcl
fc_shell> check_timing              ;# -all, -include, -exclude
fc_shell> check_design -checks timing
```
Default checks: `gated_clock`, `generated_clock`, `loops`, `no_clock`, `no_input_delay`,
`unconstrained_endpoints`. Not default (must `-include`): `clock_crossing`, `data_check`,
`multiple_clock`. `check_design -checks timing` also writes an Enhanced Messaging System (EMS)
database viewable in the FC GUI message browser.

### Checking for Consistency in Timing Analysis or Extraction Settings
```tcl
fc_shell> set_consistency_settings_options -exec_path /global/SNPS_tools -tool pt -script PT_top.tcl
fc_shell> check_consistency_settings -tool pt -output pt_consistency_check.rpt
fc_shell> check_consistency_settings -apply     ;# aligns FC options to match PT before correlation
fc_shell> set_consistency_settings_options -exec_path /global/SNPS_tools -tool starrc -script run_starrc.tc -corner max
fc_shell> check_consistency_settings -tool starrc -output starrc_consistency_check.rpt
```

### Analyzing Timing Correlation Between Fusion Compiler and PrimeTime
```tcl
fc_shell> analyze_timing_correlation -work_dir run_correlation -pt_exec_path /tools/SNPS/linux64/bin/pt_shell
```
`-work_dir` and `-pt_exec_path` are required. Flow: generate PT files per scenario -> run PT ->
generate FC timing data -> produce correlation report (% endpoints matching within a threshold,
default 3%, via `-pass_rate_threshold`; WNS/TNS/NVE comparison for both tools).

## Gotchas / Notes

- FC supports **only OCV** timing analysis — a BCWC SDC must be split into two OCV SDC files
  (separate corners/scenarios with setup/hold disabled as appropriate) before reading it in.
- SDC unit mismatches: if `read_sdc`'s file has no unit settings, units are inherited from the main
  logic library; if it does have unit settings, they must match the library's units or you get
  inconsistencies.
- `set_false_path -through` over many pins can be very inefficient; if ALL paths through a point
  are false, use `set_disable_timing` instead. Prefer clock-domain-level false paths
  (`-from [get_clocks ...] -to [get_clocks ...]`) over per-bit or wildcarded pin exceptions.
- Exception precedence is non-obvious: `set_false_path` always beats `set_max_delay`/
  `set_min_delay`, which always beats `set_multicycle_path` — regardless of how specific the
  less-priority exception's path spec is. Path-spec specificity (pin > through > clock) only
  breaks ties *within* the same exception type.
  `-network_latency_included` on `set_input_delay`/`set_output_delay` is silently ignored if the
  reference clock is already propagated.
- Never apply `set_input_delay` blindly via `[all_inputs]` — it will also land on clock ports and
  get misinterpreted as source latency; explicitly exclude clock ports with
  `remove_from_collection`.
- Automatic MUX clock-exclusivity inference (`time.enable_auto_mux_clock_exclusivity`) only works
  on cells with `is_mux_cell` true — a multiplexing function built from random logic needs a
  manual `set_clock_exclusivity -type user_defined`.
- `report_crpr` and `report_timing` can show slightly different CRP values because `report_timing`
  merges adjacent timing points when their CRP difference is small (an efficiency optimization).
- `report_timing`/`get_timing_paths` silently drop unconstrained (slack = infinity) paths unless
  `time.report_unconstrained_paths` is set to `true` — a common reason "missing" endpoints never
  show up in a report.
- PBA `-pba_mode exhaustive` can significantly increase runtime; bound it with
  `time.pba_exhaustive_endpoint_path_limit`.
- `write_parasitics -hierarchical` does **not** check whether extraction is current for lower-level
  blocks — run `update_timing` (or `update_timing -full` to force Fusion/StarRC re-extraction)
  first, or you'll write stale SPEF.
- If `extract.starrc_mode = fusion_adv` (Fusion Signoff Extraction), `-honor_mask_constraints` of
  `set_extraction_options` **must** be `true`; this is not required for `in_design` mode.
- VMF parameter-file support is engine-specific: the basic VMF format is not accepted by StarRC
  In-Design extraction, and the VMF option file / IC Validator `.rh` file formats are not accepted
  by native TLUPlus extraction — check the format-vs-engine support table before switching
  extraction engines.
- Library-based data checks are ignored entirely if the related-pin signal is a clock (unlike
  PrimeTime, which always honors nonsequential library arcs) — a known FC/PrimeTime correlation
  trap; use `check_consistency_settings` to catch option mismatches between the two tools before
  signoff.
- Cell libraries built before Library Manager O-2018.06 don't get automatic PrimeTime Delay
  Calculation (PTDC) during postroute `route_opt` and trigger a `TIM-260` warning — regenerate the
  library to get PTDC-quality correlation.
