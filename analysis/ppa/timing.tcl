set pdk $::env(PDK)
set top $::env(TOP)
set out $::env(RUN)
read_lef $pdk/lef/NangateOpenCellLibrary.tech.lef
read_lef $pdk/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $pdk/lib/NangateOpenCellLibrary_typical.lib
foreach ram {fakeram45_128x32 fakeram45_1024x32} {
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
set_output_delay -clock core -min 0.100 [all_outputs]
set_load 3.898 [all_outputs]
set_power_activity -input -activity 0.10 -duty 0.50
set_power_activity -input_ports [get_ports $rst] -activity 0 -duty 1
check_setup -verbose > $out/coverage.rpt
foreach mode {max min} {
    report_checks -path_delay $mode -group_path_count 3 -fields {slew cap input fanout} -digits 5 > $out/$mode.rpt
}
report_units > $out/summary.rpt
report_worst_slack -max -digits 6 >> $out/summary.rpt
report_worst_slack -min -digits 6 >> $out/summary.rpt
report_tns -max -digits 5 >> $out/summary.rpt
report_tns -min -digits 5 >> $out/summary.rpt
report_power -digits 6 >> $out/summary.rpt
report_check_types -max_slew -max_capacitance -violators > $out/electrical.rpt
