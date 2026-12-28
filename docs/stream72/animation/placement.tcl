# Read the post-route macro extents. The public SRAM GDS cells are empty.
read_db $::env(PLACED_ODB)
set block [ord::get_db_block]
set top [$block getName]
if {$top ni {fc1_bridge kwt_e203_soc_top}} {error "Unexpected block $top"}
set u [expr {double([$block getDbUnitsPerMicron])}]
set f [open [file join $::env(GEOMETRY) $top.tsv] w]
puts $f "cell\tinstance\tx\ty\twidth\theight"
set total 0
foreach inst [$block getInsts] {
  set macro [[$inst getMaster] getName]
  if {$macro ni {fc1_column fc1_bridge fakeram45_1024x32 fakeram45_128x32}} {continue}
  if {[$inst getOrient] ne "R0" || ![$inst isFixed]} {error "Unexpected orientation"}
  set b [$inst getBBox]
  puts $f [join [list $macro [$inst getName] [expr {[$b xMin]/$u}] [expr {[$b yMin]/$u}] \
                     [expr {[$b getDX]/$u}] [expr {[$b getDY]/$u}]] "\t"]
  incr total
}
close $f
if {$total!=($top eq "fc1_bridge"?88:257)} {error "Unexpected macro count $total"}
puts "MACRO_EXTENTS $top $total"
