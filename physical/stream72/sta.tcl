set base [file dirname [info script]]
set kit $::env(PDK)
set top $::env(TOP)
set out $::env(RUN)
read_lef $kit/lef/NangateOpenCellLibrary.tech.lef
read_lef $kit/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $kit/lib/NangateOpenCellLibrary_typical.lib
foreach ram {fakeram45_128x32 fakeram45_1024x32} {
  read_lef $kit/lef/$ram.lef
  read_liberty $kit/lib/$ram.lib
}
if {$top in {kwt_e203_soc_top kwt_ffn1_soc}} {
  read_verilog $out/tied.v
} else {
  read_verilog $out/mapped.v
}
link_design $top
if {$top eq "kwt_e203_soc_top"} {
  read_sdc $base/soc.sdc
} elseif {$top eq "kwt_ffn1_soc"} {
  read_sdc $base/../../analysis/refs/q128/soc.sdc
} else {
  read_sdc $base/stream.sdc
}
if {[info exists ::env(REPAIR)]} {
  initialize_floorplan -utilization 35 -aspect_ratio 1 -core_space 10 -site FreePDK45_38x28_10R_NP_162NW_34O
  source $kit/setRC.tcl
  set_max_fanout 20 [current_design]
  if {$top in {kwt_e203_soc_top kwt_ffn1_soc finals30248_components}} {
    repair_tie_fanout NangateOpenCellLibrary/LOGIC0_X1/Z
    repair_tie_fanout NangateOpenCellLibrary/LOGIC1_X1/Z
  }
  buffer_ports -inputs
  buffer_ports -outputs
  repair_design -pre_placement -slew_margin 10 -cap_margin 10
  report_worst_slack -max -digits 6
  report_worst_slack -min -digits 6
  repair_timing -setup -setup_margin 0.05 -repair_tns 100 -verbose
  repair_timing -hold -hold_margin 0.050 -max_buffer_percent 40 -verbose
  # Check the additional clock/reset loads introduced by short-path repair.
  repair_design -cap_margin 5 -slew_margin 5
  repair_timing -hold -hold_margin 0.030 -max_buffer_percent 40 -verbose
  repair_design -cap_margin 10 -slew_margin 5
  write_verilog $out/buffered.v
  write_sdc -no_timestamp $out/buffered.sdc
  write_db $out/buffered.odb
}
check_setup -verbose > $out/coverage.rpt
report_checks -path_delay max -group_path_count 6 -digits 6 > $out/setup.rpt
report_checks -path_delay min -group_path_count 6 -digits 6 > $out/hold.rpt
report_check_types -max_slew -max_capacitance -max_fanout -violators > $out/limits.rpt
report_design_area
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
report_tns -max -digits 5
report_tns -min -digits 5
