# Same timing targets as the placement pass, with space for short-path buffers.
if {$::env(DESIGN_NAME) eq "fc1_column"} {
  repair_clock_nets -max_wire_length 45
} else {
  repair_clock_nets -max_wire_length 240
}
detailed_placement_helper -quiet
estimate_parasitics -placement
repair_timing_helper -max_buffer_percent 45
detailed_placement_helper -quiet
check_placement -placeable -verbose
estimate_parasitics -placement
report_metrics 4 "after hold buffering"
