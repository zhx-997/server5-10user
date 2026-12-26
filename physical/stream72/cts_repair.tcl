# Same timing targets as the placement pass, with space for short-path buffers.
if {$::env(DESIGN_NAME) eq "fc1_column"} {
  repair_clock_nets -max_wire_length 45
} elseif {$::env(DESIGN_NAME) eq "kwt_e203_soc_top"} {
  set_propagated_clock [all_clocks]
  repair_clock_nets -max_wire_length 500
} else {
  repair_clock_nets -max_wire_length 240
}
detailed_placement_helper -quiet
estimate_parasitics -placement
repair_timing_helper -max_buffer_percent 45
detailed_placement_helper -quiet
check_placement -placeable -verbose
estimate_parasitics -placement
if {$::env(DESIGN_NAME) eq "kwt_e203_soc_top"} {
  # Resolve short input paths even if unrelated output paths have
  # negative slack. Recheck both setup and hold after legalization.
  repair_timing -hold -hold_margin 0.045 -allow_setup_violations \
    -max_buffer_percent 15 -max_iterations 22000 -verbose
  detailed_placement_helper -quiet
  check_placement -placeable -verbose
  estimate_parasitics -placement
  report_worst_slack -max -digits 6
  report_worst_slack -min -digits 6
  report_tns -max -digits 6
  report_tns -min -digits 6
}
report_metrics 4 "after hold buffering"
