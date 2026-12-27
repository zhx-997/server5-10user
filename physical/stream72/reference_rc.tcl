# The first detailed route provides per-net parasitics for the second pass.
set kit $::env(PDK)
set src $::env(FINAL_DIR)
set dst $::env(REFERENCE_DIR)
read_liberty $kit/lib/NangateOpenCellLibrary_typical.lib
read_liberty $kit/lib/fakeram45_1024x32.lib
read_liberty $::env(BRIDGE_DIR)/fc1_bridge_typ.lib
read_db $src/5_route.odb
if {[[ord::get_db_block] getName] ne "kwt_e203_soc_top"} {error "SoC required"}
read_sdc [file join [file dirname [info script]] soc.sdc]
source $kit/setRC.tcl
set_propagated_clock [all_clocks]
global_connect
define_process_corner -ext_model_index 0 X
set_extraction_rules_file $kit/rcx_patterns.rules
extract_parasitics
write_spef $dst/measured.spef
read_spef $dst/measured.spef
check_setup -verbose > $dst/coverage.rpt
if {[file size $dst/coverage.rpt]} {error "Check the clocks and endpoints"}
report_check_types -max_slew -max_capacitance -max_fanout -violators -max_count 500000 \
  -digits 6 -no_line_splits > $dst/limits.rpt
report_checks -path_delay max -group_path_count 10 -format full_clock_expanded -digits 6 > $dst/setup.rpt
report_checks -path_delay min -group_path_count 10 -format full_clock_expanded -digits 6 > $dst/hold.rpt
report_worst_slack -max -digits 8
report_worst_slack -min -digits 8
report_tns -max -digits 8
report_tns -min -digits 8
