# Called on the same global-route database that produced the reference
# SPEF. Keep all clocks and I/O budgets unchanged across detailed routes.
set_propagated_clock [all_clocks]
read_spef $::env(FC1_PASS_SPEF)
set_routing_layers -signal metal2-metal9 -clock metal4-metal9
report_worst_slack -max -digits 8
report_worst_slack -min -digits 8
report_tns -min -digits 8
set near [find_timing_paths -path_delay min -slack_max 0.030 -group_path_count 5000 \
    -endpoint_path_count 1 -unique_paths_to_endpoint]
puts "RCX_SHORT_PATHS [llength $near]"
set log [open $::env(REPORTS_DIR)/reference_short_paths.tsv w]
puts $log "endpoint\tslack_ns"
foreach path $near {
  puts $log "[get_full_name [get_property $path endpoint]]\t[get_property $path slack]"
}
close $log
# A changed route can add capacitance to a previously legal net.
# Inspect all drivers and reserve 25% of each library limit for detours.
set limits $::env(REPORTS_DIR)/reference_capacitance.rpt
report_check_types -max_capacitance -max_count 500000 -no_line_splits -digits 6 > $limits
set changes {}
set inspected 0
set failures 0
set db [ord::get_db]
set block [ord::get_db_block]
set units [$block getDbUnitsPerMicron]
# The west-edge pins are on metal5. Keep the top-level metal4 landings
# off this edge so a via4 cannot sit one 280 nm track from an internal
# cut (140 nm width + 160 nm spacing). Leave the metal5 pins accessible.
set macro [$block findInst u_e203_subsys_top.u_e203_subsys_main.u_stream]
if {$macro eq "NULL" || [[$macro getMaster] getName] ne "fc1_bridge"} {
  error "Expected a routed FC1 macro"
}
set bounds [$macro getBBox]
set west [expr {double([$bounds xMin])/$units}]
set ymin [expr {double([$bounds yMin])/$units + 4.0}]
set ymax [expr {double([$bounds yMax])/$units - 4.0}]
create_obstruction -layer metal4 -except_pg \
  -region [list [expr {$west-0.35}] $ymin [expr {$west+4.0}] $ymax]
set f [open $limits]
while {[gets $f line] >= 0} {
  if {![regexp {\((?:VIOLATED|MET)\)$} $line]} {continue}
  set fields [regexp -all -inline {\S+} $line]
  if {[llength $fields] != 5} {error "Unexpected capacitance entry: $line"}
  lassign $fields pin limit actual slack status
  incr inspected
  if {$status eq "(VIOLATED)"} {incr failures}
  if {$actual < 0.75*$limit} {continue}
  set inst [$block findInst [file dirname $pin]]
  if {$inst eq "NULL"} {error "Unknown driver $pin"}
  set term [$inst findITerm [file tail $pin]]
  if {$term eq "NULL" || [$term getNet] eq "NULL"} {error "Unconnected driver $pin"}
  set type [[$inst getMaster] getName]
  set choice buffer
  if {[regexp {^(.+)_X([0-9]+)$} $type _ family drive] &&
      ![regexp {^(DFF|SDFF|CLKGATE|DLH|DLL)} $type]} {
    set larger ${family}_X[expr {2*$drive}]
    if {[$db findMaster $larger] ne "NULL"} {set choice $larger}
  }
  lappend changes [list [$inst getName] [file tail $pin] $type $choice $actual $limit]
}
close $f
if {$inspected == 0 || $inspected >= 500000} {error "Incomplete driver report"}
puts "RCX_LOADS checked=$inspected over_limit=$failures selected=[llength $changes]"
set log [open $::env(REPORTS_DIR)/drive_changes.tsv w]
puts $log "instance\tpin\toriginal\trepair\tload_fF\tlimit_fF"
set added 0
global_route -start_incremental
foreach row $changes {
  lassign $row instance pin type choice
  puts $log [join $row "\t"]
  if {$choice eq "buffer"} {
    # Leave sequential cells and fixed macros intact. Move the wire
    # load onto a new buffer close to the source pin.
    set term [[$block findInst $instance] findITerm $pin]
    set b [$term getBBox]
    set x [expr {0.5*([$b xMin]+[$b xMax])/$units}]
    set y [expr {0.5*([$b yMin]+[$b yMax])/$units}]
    incr added
    insert_buffer -net [sta::db_net_to_sta [$term getNet]] \
      -buffer_cell NangateOpenCellLibrary/BUF_X4 -buffer_name rc_buffer_$added \
      -net_name rc_branch_$added -location [list $x $y]
  } else {
    replace_cell $instance NangateOpenCellLibrary/$choice
  }
}
close $log
puts "RCX_DRIVERS resized=[expr {[llength $changes]-$added}] buffered=$added"
# Library GDS contact enclosure checks select the X4 and X8 versions
# of this latch-based clock gate. Preserve CK, E and GCK connections.
set reclocked 0
foreach inst [$block getInsts] {
  if {[[$inst getMaster] getName] in {CLKGATE_X1 CLKGATE_X2}} {
    replace_cell [$inst getName] NangateOpenCellLibrary/CLKGATE_X4
    incr reclocked
  }
}
puts "RCX_CLOCK_GATE_SIZING $reclocked"
repair_timing -hold -hold_margin 0.030 -max_buffer_percent 15 -verbose
global_connect
detailed_placement -incremental -quiet
check_placement -placeable -verbose
global_route -end_incremental
write_guides $::env(RESULTS_DIR)/route.guide
puts "RCX_REPAIR_ROUTED"
