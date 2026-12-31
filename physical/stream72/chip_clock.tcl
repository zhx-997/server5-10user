# Enter through the open channel between the ITCM and DTCM banks.
set_placement_padding -global -left 2 -right 2
set dbtop [ord::get_db_block]
set scale [$dbtop getDbUnitsPerMicron]
place_pin -pin_name hfextclk -layer metal5 -location {0 1710} -force_to_die_boundary
set pin [$dbtop findBTerm hfextclk]
set box [$pin getBBox]
if {[llength [$pin getBPins]]!=1 || [$box xMax]>$scale} {error "Check hfextclk placement"}

# Translate the two gates and their OR cell as a group, keeping the
# glitch-free selector close to the central trunk of the bus clock.
set prefix u_e203_subsys_top.u_e203_subsys_main.u_e203_subsys_hclkgen
# A mapped net can have a different name after hierarchy extraction.
# Identify the selector by the two gate outputs and the OR input pins.
set cluster {}
set merges {}
set inputs {}
foreach edge {0 1} {
  set cell [$dbtop findInst ${prefix}.u_e203_subsys_gfcm.u_clk${edge}_clkgate.gate]
  if {$cell eq "NULL"} {error "Missing clock gate"}
  lappend cluster $cell
  set driver [$cell findITerm GCK]
  set visited {}
  while {1} {
    if {$driver eq "NULL" || [$driver getNet] eq "NULL"} {error "Disconnected clock selector"}
    set net [$driver getNet]
    if {[$net getName] in $visited} {error "Cycle in clock selector"}
    lappend visited [$net getName]
    set loads {}
    foreach term [$net getITerms] {
      if {[[$term getMTerm] getIoType] eq "INPUT"} {lappend loads $term}
    }
    if {[llength $loads] != 1} {error "Expected one receiver on [$net getName]"}
    set sink [lindex $loads 0]
    set receiver [$sink getInst]
    set kind [[$receiver getMaster] getName]
    if {[string match OR2_X* $kind]} {
      lappend merges [$receiver getName]
      lappend inputs [[$sink getMTerm] getName]
      break
    }
    if {![regexp {^(CLK)?BUF_X[0-9]+$} $kind]} {error "Unexpected clock cell $kind"}
    set driver [$receiver findITerm Z]
  }
}
if {[llength [lsort -unique $merges]] != 1 || [lsort $inputs] ne {A1 A2}} {
  error "The clock gates must drive the two inputs of the same OR gate"
}
set merge [$dbtop findInst [lindex $merges 0]]
set outnet [[$merge findITerm ZN] getNet]
if {$outnet eq "NULL"} {error "Unconnected bus clock"}
set cluster [linsert $cluster 0 $merge]
puts "CLOCK_SELECTOR [$merge getName] [$outnet getName]"
lassign [$merge getLocation] originX originY
set offsetX [expr {round(1650*$scale)-$originX}]
set offsetY [expr {round(1727*$scale)-$originY}]
foreach inst $cluster {
  lassign [$inst getLocation] ix iy
  if {[$inst isFixed]} {error "Clock cell is fixed"}
  $inst setLocation [expr {$ix+$offsetX}] [expr {$iy+$offsetY}]
}
replace_cell [$merge getName] OR2_X4
detailed_placement -quiet
check_placement -placeable -verbose
source [file join [file dirname [info script]] antennas.tcl]
