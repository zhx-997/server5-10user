set results $::env(FINAL_DIR)
set stage $::env(GRID_STAGE)
if {$stage ni {2_floorplan 6_final}} {error "Power grid stage"}
read_db $results/$stage.odb
if {[[ord::get_db_block] getName] ne $::env(TOP)} {error "Unexpected design"}
if {$stage eq "6_final" && $::env(TOP) eq "kwt_e203_soc_top"} {
  source [file join [file dirname [info script]] boot_pin.tcl]
  stream24_boot_pin check
}
foreach net {VDD VSS} {
  set errors $results/$stage.$net.errors
  if {$stage eq "2_floorplan"} {
    check_power_grid -floorplanning -net $net -error_file $errors
  } else {
    check_power_grid -net $net -error_file $errors
  }
  if {[file exists $errors] && [file size $errors]>0} {error "Open power net $net"}
  puts "RAIL_CHECK $stage $net"
}
