# Keep long top-level nets away from metal10. The Nangate45 interconnect
# model assigns it 0.737095 fF/um, versus 0.094535 fF/um for metal8.
# Neither SRAM interface width nor the timing constraints are changed.
set_routing_layers -signal metal2-metal9 -clock metal4-metal9
set parent_block [ord::get_db_block]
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
