# Use detailed-route capacitances on the original global-route database.
# Keep the clock and input / output delays unchanged.
if {[[ord::get_db_block] getName] ne "fc1_bridge"} {error "Expected the accelerator"}
set_propagated_clock [all_clocks]
read_spef $::env(FC1_PASS_SPEF)
set_dont_use [get_lib_cells {NangateOpenCellLibrary/CLKGATE_X1 NangateOpenCellLibrary/CLKGATE_X2}]
set near [find_timing_paths -path_delay min -slack_max 0.045 -group_path_count 20000 \
  -endpoint_path_count 1 -unique_paths_to_endpoint]
if {[llength $near] >= 20000} {error "Increase the path count to cover all short endpoints"}
set log [open $::env(REPORTS_DIR)/reference_short_paths.tsv w]
puts $log "endpoint\tslack_ns"
foreach path $near {
  puts $log "[get_full_name [get_property $path endpoint]]\t[get_property $path slack]"
}
close $log
puts "BRIDGE_RCX_ENDPOINTS [llength $near]"
report_worst_slack -max -digits 8
report_worst_slack -min -digits 8
report_tns -min -digits 8
global_route -start_incremental
repair_timing -hold -hold_margin 0.045 -max_buffer_percent 15 -verbose
global_connect
detailed_placement -incremental -quiet
check_placement -placeable -verbose
global_route -end_incremental
global_route -start_incremental
set antenna_stage extracted
source [file join [file dirname [info script]] ../stream72/antennas.tcl]
global_route -end_incremental
write_guides $::env(RESULTS_DIR)/route.guide
puts "BRIDGE_RCX_ROUTED"
