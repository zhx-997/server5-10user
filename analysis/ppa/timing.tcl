set pdk $::env(PDK)
set top $::env(TOP)
set out $::env(RUN)
read_lef $pdk/lef/NangateOpenCellLibrary.tech.lef
read_lef $pdk/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $pdk/lib/NangateOpenCellLibrary_typical.lib
set memories {fakeram45_128x32 fakeram45_1024x32}
if {[info exists ::env(PACKED_SRAM)] && $::env(PACKED_SRAM) && $top eq "kwt_nice_core"} {
    lappend memories fakeram45_64x32 fakeram45_128x64
}
foreach ram $memories {
    read_lef $pdk/lef/$ram.lef
    read_liberty $pdk/lib/$ram.lib
}
read_verilog $out/mapped.v
link_design $top
set clk [expr {$top eq "kwt_nice_core" ? "nice_clk" : "clk"}]
set rst [expr {$top eq "kwt_nice_core" ? "nice_rst_n" : "rst_n"}]
create_clock -name core -period 6.666666667 [get_ports $clk]
set_clock_uncertainty -setup 0.300 [get_clocks core]
set_clock_uncertainty -hold 0.100 [get_clocks core]
set_clock_transition 0.100 [get_clocks core]
set data [all_inputs -no_clock]
set_input_transition 0.100 $data
set_input_delay -clock core -max 1.000 $data
set_input_delay -clock core -min 0.100 $data
set_output_delay -clock core -max 1.000 [all_outputs]
set_output_delay -clock core -min -0.100 [all_outputs]
set_load 3.898 [all_outputs]
set_power_activity -input -activity 0.10 -duty 0.50
set_power_activity -input_ports [get_ports $rst] -activity 0 -duty 1
puts "BEFORE_REPAIR $top"
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
report_tns -max -digits 5
report_tns -min -digits 5
puts "END_BEFORE"
# Pre-placement experiment. No generated clocks, path exclusions or
# multicycle exceptions. Hold buffers are a synthesis estimate, before CTS.
initialize_floorplan -utilization 35 -aspect_ratio 1 -core_space 10 -site FreePDK45_38x28_10R_NP_162NW_34O
set_wire_rc -layer metal3
set_max_fanout 32 [current_design]
# Keep the combinational arbiter's port-to-port paths controllable.
if {$top ne "kwt_nice_core"} {
    buffer_ports -inputs
    buffer_ports -outputs
}
repair_design -pre_placement
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
repair_timing -hold -hold_margin 0.010 -max_buffer_percent 95
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
if {$top eq "kwt_shared_sram"} {
    repair_design -pre_placement -slew_margin 10 -cap_margin 10
    repair_timing -hold -hold_margin 0.010 -max_buffer_percent 95
}
check_setup -verbose > $out/coverage.rpt
foreach mode {max min} {
    report_checks -path_delay $mode -group_path_count 3 -fields {slew cap input fanout} -digits 5 > $out/$mode.rpt
}
puts "PPA_REPORT $top"
report_units
report_design_area
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
report_tns -max -digits 5
report_tns -min -digits 5
source analysis/ppa/annotate.tcl
report_power -digits 6
puts "END_REPORT"
write_verilog $out/buffered.v
report_check_types -max_slew -max_capacitance -max_fanout -violators > $out/electrical.rpt
