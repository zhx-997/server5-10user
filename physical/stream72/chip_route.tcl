# Keep long top-level nets away from metal10. The Nangate45 interconnect
# model assigns it 0.737095 fF/um, versus 0.094535 fF/um for metal8.
set_routing_layers -signal metal2-metal9 -clock metal4-metal9
set parent_block [ord::get_db_block]
if {[info exists ::env(STREAM24_PNR)]} {
  source [file join [file dirname [info script]] ../stream24/boot_pin.tcl]
  stream24_boot_pin place
}
set tile [$parent_block findInst u_e203_subsys_top.u_e203_subsys_main.u_stream]
if {$tile eq "NULL" || [[$tile getMaster] getName] ne "fc1_bridge"} {
  error "The routed accelerator macro is required"
}
set extent [$tile getBBox]
set units [$parent_block getDbUnitsPerMicron]
set xl [expr {double([$extent xMin])/$units+4.0}]
set yl [expr {double([$extent yMin])/$units+4.0}]
set xh [expr {double([$extent xMax])/$units-4.0}]
set yh [expr {double([$extent yMax])/$units-4.0}]
# The hard block's routed pins are on its perimeter. Reserve the first
# six layers in its interior, keeping the upper-layer PDN openings.
foreach layer {metal1 metal2 metal3 metal4 metal5 metal6} {
  create_obstruction -region [list $xl $yl $xh $yh] -layer $layer -except_pg
}

# The peripheral read mux is several hundred microns from some PPI
# outputs. Put a repeater next to each bit so the fixed macro drivers
# see a local load even when routes detour around the adjacent SRAMs.
set copies 0
foreach term [$tile getITerms] {
  set port [$term getMTerm]
  if {![regexp {^g_rdata\[([0-9]+)\]$} [$port getName] _ bit]} {continue}
  if {[$port getIoType] ne "OUTPUT" || [$term getNet] eq "NULL"} {error "PPI output $bit"}
  set box [$term getBBox]
  set x [expr {double([$extent xMin])/$units-10.0}]
  set y [expr {0.5*([$box yMin]+[$box yMax])/$units}]
  if {[$box xMin]-[$extent xMin] > 2*$units} {error "PPI pin placement changed"}
  insert_buffer -net [sta::db_net_to_sta [$term getNet]] \
    -buffer_cell NangateOpenCellLibrary/BUF_X4 -buffer_name ppi_out_$bit \
    -net_name ppi_return_$bit -location [list $x $y]
  incr copies
}
if {$copies!=32} {error "Expected 32 peripheral return bits"}
global_connect
detailed_placement -quiet
check_placement -verbose
puts "PPI_BUFFERS $copies"
