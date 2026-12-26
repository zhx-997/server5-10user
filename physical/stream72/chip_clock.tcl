# Enter through the open channel between the ITCM and DTCM banks. The
# original east-side route crossed the 1.48 mm accelerator hard block.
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
set outnet [$dbtop findNet ${prefix}.gfcm_clk]
if {$outnet eq "NULL"} {error "Missing bus clock"}
set drivers {}
foreach term [$outnet getITerms] {
  if {[[$term getMTerm] getIoType] eq "OUTPUT"} {lappend drivers [$term getInst]}
}
if {[llength $drivers] != 1} {error "Clock source count"}
set merge [lindex $drivers 0]
if {![string match OR2_X* [[$merge getMaster] getName]]} {error "Unexpected clock selector"}
set cluster [list $merge]
foreach edge {0 1} {
  set cell [$dbtop findInst ${prefix}.u_e203_subsys_gfcm.u_clk${edge}_clkgate.gate]
  if {$cell eq "NULL"} {error "Missing clock gate"}
  lappend cluster $cell
}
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
