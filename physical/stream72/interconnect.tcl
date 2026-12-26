# Re-evaluate load after CTS and the first set of global routes. Budget for
# the extra detours and via capacitance introduced by the detail router.
set wire_limit [expr {$::env(DESIGN_NAME) eq "kwt_e203_soc_top" ? 400 : 240}]
for {set pass 0} {$pass < 2} {incr pass} {
  estimate_parasitics -global_routing
  global_route -start_incremental
  repair_design -max_wire_length $wire_limit -slew_margin 24 -cap_margin 25
  detailed_placement_helper -quiet
  global_route -end_incremental
}
estimate_parasitics -global_routing
global_route -start_incremental
repair_timing -hold -hold_margin 0.045 -max_buffer_percent 40
detailed_placement_helper -quiet
global_route -end_incremental
# Buffer insertion can separate a previously protected receiver from its
# primary input or memory output. Protect the source side after that split.
global_route -start_incremental
set antenna_stage routed
source [file join [file dirname [info script]] antennas.tcl]
global_route -end_incremental
estimate_parasitics -global_routing
check_placement -placeable -verbose
write_guides $::env(RESULTS_DIR)/route.guide
report_metrics 5 "after interconnect repair"
