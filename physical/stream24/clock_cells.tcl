# Use library cells with legal contact enclosures on all branches,
# including copies introduced by CTS, before estimating routing RC.
set changed 0
set block [ord::get_db_block]
if {[$block getName] ne "fc1_bridge"} {error "Expected the accelerator"}
foreach gate [$block getInsts] {
  if {[[$gate getMaster] getName] in {CLKGATE_X1 CLKGATE_X2}} {
    replace_cell [$gate getName] NangateOpenCellLibrary/CLKGATE_X4
    incr changed
  }
}
set_dont_use [get_lib_cells {NangateOpenCellLibrary/CLKGATE_X1 NangateOpenCellLibrary/CLKGATE_X2}]
global_connect
detailed_placement -quiet
check_placement -placeable -verbose
puts "BRIDGE_CLOCK_GATE_SIZING $changed"
