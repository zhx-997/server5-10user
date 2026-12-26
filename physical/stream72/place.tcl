# Four columns per row. Above each column sit its two W banks, below it
# its two output banks. The eight input stripes occupy the west edge.
set count 0
foreach inst [[ord::get_db_block] getInsts] {
  set type [[$inst getMaster] getName]
  if {$type ni {fc1_column fakeram45_128x32 fakeram45_1024x32}} { continue }
  set name [$inst getName]
  set key [string map [list "\\" ""] $name]
  if {[regexp {stripe\[([0-9]+)\]} $key _ i]} {
    set x 95
    set y [expr {82+167*$i}]
  } else {
    if {![regexp {column\[([0-9]+)\]} $key _ j]} { error "unknown column $name" }
    set x [expr {298+300*($j%4)}]
    set y [expr {114+345*($j/4)}]
    if {$type ne "fc1_column"} {
      if {![regexp {pages?\[([01])\]} $key _ bank]} { error "unknown page $name" }
      set x [expr {$x+109*$bank+5}]
      set y [expr {$y+([string match *weights* $key]?222:-65)}]
    }
  }
  place_macro -macro_name $name -location [list $x $y] -orientation R0
  incr count
}
if {$count!=88} {error "Expected 72 memories and 16 columns, got $count"}
puts "PLACED_COLUMNS 16 BANKS 72"
