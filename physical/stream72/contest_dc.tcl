# Run only with the licensed standard-cell, memory, Milkyway and RC views.
# STREAM72_PATHS supplies the library and technology paths listed in README.md.
set_app_var sh_continue_on_error false
set initial_errors [get_message_info -error_count]
if {![shell_is_in_topographical_mode]} {error "dc_shell -topographical_mode is required"}
source [file normalize $env(STREAM72_PATHS)]
set lists [file normalize $env(STREAM72_LISTS)]
proc read_paths {name} {
    set f [open $name r]
    set lines [split [string trim [read $f]] "\n"]
    close $f
    foreach path $lines {
        if {![file exists $path]} {error "Missing input $path"}
    }
    return $lines
}
set files [read_paths $lists/sources.f]
set inc [read_paths $lists/includes.f]
set flags {SYNTHESIS KWT_USE_FOUNDRY_SRAM DISABLE_SV_ASSERTION}
set fd [open $lists/defines.f r]
set extra [split [string trim [read $fd]] "\n"]
close $fd
set rows [lindex $extra 0]
if {$rows ni {FC1_ROWS=2 FC1_ROWS=4 FC1_ROWS=5 FC1_ROWS=8}} {error "Missing array size"}
lappend flags $rows
set extra [lrange $extra 1 end]
set small 64
set design_name stream72
if {[llength $extra]} {
    if {$rows ni {FC1_ROWS=4 FC1_ROWS=5} || [lindex $extra 0] ne "FC1_STREAM24" || [llength $extra]!=3 ||
        [lindex $extra 1] ni {FC1_BITS=14 FC1_BITS=16} ||
        [lindex $extra 2] ni {FC1_WEIGHT_BITS=11 FC1_WEIGHT_BITS=12 FC1_WEIGHT_BITS=13}} {
        error "Invalid build defines"
    }
    set flags [concat $flags $extra]
    set small 16
    set design_name stream24
} elseif {$rows eq "FC1_ROWS=5"} {error "Five rows require Stream24"}
set out [file join $RUN_ROOT ${design_name}_[clock seconds]_[pid]]
file mkdir $out/work $out/reports $out/scratch $out/netlist
cd $out
foreach key {TMPDIR TEMP TMP} {set env($key) $out/scratch}
set max_condition ss_v0p99_-40c
set min_condition ff_v1p21_125c
set slow $LIB_PATH/scc40nll_vhsc40_hvt_${max_condition}_basic.db
set fast $LIB_PATH/scc40nll_vhsc40_hvt_${min_condition}_basic.db
set max_libs [list $slow]
set min_libs [list $fast]
foreach cell {RAMSP128X16 RAMSP1024X16 RAMSP4KX64 RAMSP8KX32} {
    if {$cell in {RAMSP128X16 RAMSP1024X16}} {
        set dir $SMALL_SRAM_DERIVED
    } else {
        set dir $LARGE_SRAM_ROOT/$cell/db
    }
    lappend max_libs $dir/${cell}_ss_0p99v_0p99v_m40c.db
    lappend min_libs $dir/${cell}_ff_1p21v_1p21v_125c.db
}
foreach path [concat $max_libs $min_libs [list $TECHNOLOGY_FILE $MW_REFERENCE $TECH_MAP \
               $RC_DIRECTORY/CMAX.tluplus $RC_DIRECTORY/CMIN.tluplus]] {
    if {![file exists $path]} {error "Unavailable technology input $path"}
}
set_app_var search_path [concat $inc $search_path]
set_app_var target_library [list $slow]
set_app_var synthetic_library [list dw_foundation.sldb]
set_app_var link_library [concat [list *] $max_libs $min_libs [list dw_foundation.sldb]]
foreach a $max_libs b $min_libs {set_min_library $a -min_version $b}
create_mw_lib -technology $TECHNOLOGY_FILE -mw_reference_library [list $MW_REFERENCE] -open $out/mw
set_tlu_plus_files -max_tluplus $RC_DIRECTORY/CMAX.tluplus -min_tluplus $RC_DIRECTORY/CMIN.tluplus -tech2itf_map $TECH_MAP
if {![check_tlu_plus_files]} {error "Check the RC layer map"}
set_preferred_routing_direction -layers {M1 M3 M5 M7 TM2} -direction vertical
set_preferred_routing_direction -layers {M2 M4 M6 TM1 ALPA} -direction horizontal
set_ignored_layers -min_routing_layer M1 -max_routing_layer TM2
define_design_lib WORK -path $out/work
set_svf $out/netlist/soc.svf
if {![analyze -format sverilog -define $flags $files]} {
    error "$design_name HDL analysis failed"
}
elaborate kwt_e203_soc_top
current_design kwt_e203_soc_top
if {![link] || ![check_design]} {error "$design_name integration failed"}
set_operating_conditions -analysis_type bc_wc \
    -max_library [file rootname [file tail $slow]] -max $max_condition \
    -min_library [file rootname [file tail $fast]] -min $min_condition
create_clock -name core -period 6.666666667 [get_ports hfextclk]
create_clock -name aon -period 30517.578125 [get_ports lfextclk]
create_clock -name jtag -period 100 [get_ports io_pads_jtag_TCK_i_ival]
create_generated_clock -name system_out -source [get_ports hfextclk] -master_clock core -divide_by 1 [get_ports sys_clk]
set_clock_groups -asynchronous -group {core system_out} -group aon -group jtag
set_clock_uncertainty -setup 0.300 [all_clocks]
set_clock_uncertainty -hold 0.100 [all_clocks]
set_clock_transition 0.1 [all_clocks]
set_case_analysis 1 [get_ports {io_pads_dbgmode0_n_i_ival io_pads_dbgmode1_n_i_ival io_pads_dbgmode2_n_i_ival}]
set data_in [remove_from_collection [all_inputs] [get_ports {hfextclk lfextclk io_pads_jtag_TCK_i_ival}]]
foreach_in_collection p [add_to_collection $data_in [all_outputs]] {
    set name [get_object_name $p]
    set c core
    if {[string match io_pads_aon* $name] || [string match io_pads_bootrom* $name] ||
        [string match io_pads_dbgmode* $name] || $name eq "lfxoscen"} {set c aon}
    if {[string match io_pads_jtag* $name]} {set c jtag}
    if {[get_attribute $p direction] eq "in"} {
        set_input_delay -clock $c -max 1.000 $p
        set_input_delay -clock $c -min 0.100 $p
    } else {
        set_output_delay -clock $c -max 1.000 $p
        set_output_delay -clock $c -min -0.100 $p
    }
}
foreach sense {-min -max} library [list $fast $slow] {
    set_driving_cell $sense -library [file rootname [file tail $library]] -lib_cell INV1_12TH40 \
        -from_pin I -pin ZN -input_transition_rise 0.1 -input_transition_fall 0.1 $data_in
}
set_load 0.003396 [all_outputs]
set_max_transition 1.270 [current_design]
set_max_fanout 20 [current_design]
foreach {ref count} [list RAMSP128X16 $small RAMSP1024X16 8 RAMSP8KX32 24 RAMSP4KX64 8] {
    set cells [get_cells -hierarchical -filter "ref_name == $ref"]
    if {[sizeof_collection $cells]!=$count} {error "Unexpected count for $ref"}
    set_dont_touch $cells true
}
set bridge [get_cells -hierarchical -filter {full_name =~ */u_stream}]
if {[sizeof_collection $bridge]!=1} {error "Missing $design_name boundary"}
set_ungroup $bridge false
redirect -file reports/check_before.rpt {check_timing}
if {[get_message_info -error_count]>$initial_errors} {error "Constraints failed"}
compile_ultra -no_autoungroup
change_names -rules verilog -hierarchy
set_svf -off
write -format verilog -hierarchy -output netlist/soc.v
write -format ddc -hierarchy -output netlist/soc.ddc
write_sdc netlist/soc.sdc
write_sdf netlist/soc.sdf
redirect -file reports/design.rpt {check_design}
redirect -file reports/coverage.rpt {check_timing}
redirect -file reports/area.rpt {report_area -hierarchy}
redirect -file reports/references.rpt {report_reference -hierarchy}
redirect -file reports/constraints.rpt {report_constraint -all_violators}
redirect -file reports/units.rpt {report_units}
redirect -file reports/rc.rpt {report_tlu_plus_files}
redirect -file reports/qor.rpt {report_qor}
foreach delay {max min} {
    redirect -file reports/$delay.rpt {report_timing -delay_type $delay -max_paths 100 -nets -transition_time -capacitance -significant_digits 8}
}
if {[get_message_info -error_count]>$initial_errors} {error "Mapping failed"}
foreach delay {max min} {
    set path [get_timing_paths -delay_type $delay -max_paths 1]
    if {[sizeof_collection $path]!=1 || [get_attribute $path slack]<0} {error "Check $delay timing"}
}
exit
