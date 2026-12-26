# External inputs and outputs of LEF-only RAMs have no driving diffusion
# in this GDS. Connect the library's physical antenna pad at each receiver.
set block [ord::get_db_block]
set diode [[ord::get_db] findMaster ANTENNA_X1]
if {$diode eq "NULL"} {error "ANTENNA_X1 is required"}
set sources {}
foreach port [$block getBTerms] {
  if {[$port getIoType] eq "INPUT"} {
    lappend sources [$port getNet]
  }
}
foreach inst [$block getInsts] {
  if {![string match fakeram45* [[$inst getMaster] getName]]} {continue}
  foreach pin [$inst getITerms] {
    if {[[$pin getMTerm] getIoType] eq "OUTPUT" && [$pin getNet] ne "NULL"} {
      lappend sources [$pin getNet]
    }
  }
}
set count 0
set covered 0
set pass_name [expr {[info exists antenna_stage] ? $antenna_stage : "cts"}]
foreach net $sources {
  if {$net eq "NULL"} {continue}
  set present 0
  foreach pin [$net getITerms] {
    if {[[[$pin getInst] getMaster] getName] eq "ANTENNA_X1"} {
      set present 1
      break
    }
  }
  if {$present} {incr covered;continue}
  foreach pin [$net getITerms] {
    if {[[$pin getMTerm] getIoType] ne "INPUT"} {continue}
    set sink [$pin getInst]
    if {[[$sink getMaster] isBlock]} {continue}
    lassign [$sink getLocation] x y
    set cell [odb::dbInst_create $block $diode protect_${pass_name}_[incr count]]
    $cell setOrient [$sink getOrient]
    $cell setLocation [expr {$x+2*[[$sink getMaster] getWidth]}] $y
    $cell setPlacementStatus PLACED
    [$cell findITerm A] connect $net
    break
  }
}
if {$count+$covered<1100} {error "Too few protected nets, added $count with $covered already protected"}
global_connect
detailed_placement -quiet
check_placement -placeable -verbose
puts "ANTENNA_PADS $pass_name added=$count retained=$covered"
