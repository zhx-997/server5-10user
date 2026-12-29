# Centers of the bus interface pins in the placed FC1 macro, in micrometres.
read_db $::env(PLACED_ODB)
set block [ord::get_db_block]
if {[$block getName] ne "fc1_bridge"} {error "Expected the routed FC1 macro"}
set scale [expr {double([$block getDbUnitsPerMicron])}]
set selected {c_ready c_rsp c_valid c_accept p_valid p_ready p_accept p_rsp p_read m_read m_valid m_ready m_rsp m_accept}
set result [open [file join $::env(GEOMETRY) pins.tsv] w]
puts $result "pin\tmetal\tx\ty"
set seen {}
foreach term [$block getBTerms] {
  set name [$term getName]
  if {$name ni $selected} {continue}
  foreach pin [$term getBPins] {
    foreach rect [$pin getBoxes] {
      if {$name in $seen} {error "Multiple shapes on $name"}
      set metal [[$rect getTechLayer] getRoutingLevel]
      set x [expr {([$rect xMin]+[$rect xMax])/(2*$scale)}]
      set y [expr {([$rect yMin]+[$rect yMax])/(2*$scale)}]
      puts $result [join [list $name $metal $x $y] "\t"]
      lappend seen $name
    }
  }
}
close $result
if {[lsort $seen] ne [lsort $selected]} {error "Missing pins"}
puts "PIN_GEOMETRY [llength $seen]"
