set totals [dict create itcm 0 dtcm 0 shared 0 bridge 0]
foreach inst [[ord::get_db_block] getInsts] {
  set type [[$inst getMaster] getName]
  if {$type ni {fc1_bridge fakeram45_1024x32}} { continue }
  set name [$inst getName]
  set key [string map [list "\\" ""] $name]
  if {$type eq "fc1_bridge"} {
    set x 1830
    set y 1000
    dict incr totals bridge
  } elseif {[regexp {u_shared_sram.*bank\[([0-9]+)\]} $key _ i]} {
    set x [expr {78+211*($i%16)}]
    set y [expr {($i<64?55:2890)+138*(($i%64)/16)}]
    dict incr totals shared
  } elseif {[regexp {u_e203_([id]tcm)_ram.*row\[([0-9]+)\].*word\[([01])\]} $key _ which i j]} {
    # ITCM uses two 32-bit slices, DTCM one. Separate northern and southern
    # arrays leave a continuous placement channel for the CPU.
    set n [expr {$which eq "itcm"?2*$i+$j:$i}]
    set x [expr {90+197*($n%8)}]
    set y [expr {($which eq "itcm"?1790:630)+134*($n/8)}]
    dict incr totals $which
  } else {error "unexpected SRAM name $name"}
  place_macro -macro_name $name -location [list $x $y] -orientation R0
}
foreach {kind count} {itcm 64 dtcm 64 shared 128 bridge 1} {
  if {[dict get $totals $kind]!=$count} {error "wrong $kind count $totals"}
}
puts "SOC_MACROS $totals"
