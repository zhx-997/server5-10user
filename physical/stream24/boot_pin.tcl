# Reserve the west-edge metal5 track 18 pitches below the clock input.
# The clock tree and the positions of all other pins stay unchanged.
proc stream24_boot_pin {mode} {
  if {$mode ni {place check}} {error "Invalid boot pin operation"}
  set block [ord::get_db_block]
  set dbu [$block getDbUnitsPerMicron]
  set clock [$block findBTerm hfextclk]
  set boot [$block findBTerm io_pads_bootrom_n_i_ival]
  if {$clock eq "NULL" || $boot eq "NULL"} {error "Expected clock and boot inputs"}
  set clock_box [$clock getBBox]
  set clock_y [expr {([$clock_box yMin]+[$clock_box yMax])/(2.0*$dbu)}]
  set target [expr {$clock_y-18*0.28}]
  if {$mode eq "place"} {
    place_pin -pin_name [$boot getName] -layer metal5 -location [list 0 $target] -force_to_die_boundary
  }
  foreach port [list $clock $boot] {
    set pins [$port getBPins]
    if {[llength $pins] != 1 || [[$port getBBox] xMin] != 0} {error "Invalid west port [$port getName]"}
    set shapes [[lindex $pins 0] getBoxes]
    if {[llength $shapes] != 1 || [[[lindex $shapes 0] getTechLayer] getName] ne "metal5"} {
      error "Expected one metal5 shape at [$port getName]"
    }
  }
  set box [$boot getBBox]
  set y [expr {([$box yMin]+[$box yMax])/(2.0*$dbu)}]
  if {abs($y-$target)>0.5/$dbu} {
    error "Unexpected boot pin placement"
  }
  foreach terminal [$block getBTerms] {
    if {[$terminal getName] eq [$boot getName] || [$terminal getSigType] in {POWER GROUND}} {continue}
    set other [$terminal getBBox]
    if {[$other xMin] > $dbu} {continue}
    set other_y [expr {([$other yMin]+[$other yMax])/(2.0*$dbu)}]
    if {abs($y-$other_y)<5.0} {error "Boot input too close to [$terminal getName]"}
  }
  puts [format "WEST_PINS clock_y_um=%.3f boot_y_um=%.3f" $clock_y $y]
}
