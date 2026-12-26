set base [file dirname [info script]]
set kit $::env(PDK)
set out $::env(POWER_DIR)
set db $::env(SOC_DB)
set activity $::env(ACTIVITY)
file mkdir $out
read_liberty $kit/lib/NangateOpenCellLibrary_typical.lib
foreach ram {fakeram45_128x32 fakeram45_1024x32} {
  read_liberty $kit/lib/$ram.lib
}
read_db $db
read_sdc $base/soc.sdc
set_max_fanout 20 [current_design]
source $kit/setRC.tcl
read_saif -scope TOP/stream_tb/dut $activity
report_activity_annotation > $out/coverage.rpt
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
set memories [get_cells -hierarchical -filter {ref_name =~ fakeram45*} *]
if {[llength $memories]!=328} {error "SoC SRAM inventory mismatch"}
report_power -digits 9 > $out/total.rpt
report_power -instances $memories -digits 9 > $out/memories.rpt
set leaves [get_cells -hierarchical -filter {is_hierarchical == 0} *]
set inst_count [llength [[ord::get_db_block] getInsts]]
if {[llength $leaves] != $inst_count} {
  error "Leaf count differs from the physical database: [llength $leaves] vs $inst_count"
}
puts "POWER_INSTANCES $inst_count"
report_power -instances $leaves -digits 9 > $out/instances.rpt
report_design_area
