set x_ids {}
set w_ids {}
foreach inst [[ord::get_db_block] getInsts] {
  set type [[$inst getMaster] getName]
  if {$type ni {fakeram45_1024x32 fakeram45_128x32}} {continue}
  set name [$inst getName]
  set key [string map [list "\\" ""] $name]
  if {$type eq "fakeram45_1024x32" && [regexp {stripe\[([0-9]+)\]} $key _ i]} {
    set x 95
    set y [expr {58+139*$i}]
    lappend x_ids $i
  } elseif {$type eq "fakeram45_128x32" && [regexp {column\[([0-9]+)\]} $key _ j]} {
    set x [expr {350+222*($j%4)}]
    set y [expr {140+286*($j/4)}]
    lappend w_ids $j
  } else {error "Unmapped memory: $name"}
  place_macro -macro_name $name -location [list $x $y] -orientation R0
}
if {[lsort -integer $x_ids] ne {0 1 2 3 4 5 6 7} ||
    [lsort -integer $w_ids] ne {0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15}} {
  error "Check X/W bank locations"
}
puts "STREAM24_PLACED X=[llength $x_ids] W=[llength $w_ids]"
