set pdk $::env(PDK)
set top $::env(TOP)
read_lef $pdk/lef/NangateOpenCellLibrary.tech.lef
read_lef $pdk/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $pdk/lib/NangateOpenCellLibrary_typical.lib
foreach ram {fakeram45_128x32 fakeram45_1024x32 fakeram45_64x32 fakeram45_128x64} {
    read_lef $pdk/lef/$ram.lef
    read_liberty $pdk/lib/$ram.lib
}
read_verilog named.v
link_design $top
set clk [expr {$top eq "kwt_nice_core" ? "nice_clk" : "clk"}]
create_clock -period 6.666666667 -name core [get_ports $clk]
set_clock_transition 0.100 [get_clocks core]
set_input_transition 0.100 [all_inputs -no_clock]
set_load 3.898 [all_outputs]
initialize_floorplan -utilization 35 -aspect_ratio 1 -core_space 10 -site FreePDK45_38x28_10R_NP_162NW_34O
set_wire_rc -layer metal3
report_design_area
read_saif -scope dut activity.saif
report_activity_annotation -report_unannotated > coverage.rpt
report_activity_annotation
report_power -digits 8
