# Inspect the individual bits of the mapped logic. Bus aliases in the
# Verilator scheduling graph can include a vector on both sides of an assign.
yosys -import
set source $::env(SOC_SOURCE)
set top $::env(TOP)
if {$top ni {kwt_e203_soc_top kwt_ffn1_soc}} {error "Expected an integrated design"}
set models [file normalize [file join [file dirname [info script]] ../stream72/models.sv]]
read_verilog -sv $source/../power/cells.v
read_verilog -sv -lib $models
read_verilog -sv $source/hierarchical.v
hierarchy -check -top $top
yosys proc
if {$top eq "kwt_e203_soc_top"} {
  set names {fc1_loader stream24_lane}
} else {
  set names {kwt_weight_unpack kwt_tile_core kwt_tile_mac}
}
# Inline the standard cells once in each flagged module definition. Keep
# child instances separate, including the repeated array lanes.
foreach name $names {
  set scope *$name*
  select -assert-mod-count 1 $scope
  select -assert-any $scope/t:*_X?
  flatten -noscopeinfo $scope/t:*_X? $scope/t:*_X??
  opt_clean $scope
  select -assert-none $scope/t:*_X? $scope/t:*_X?? %u $scope/t:CLKGATE_X1 %d
  check -assert $scope
  scc -expect 0 $scope
  stat $scope
  puts "NO_LOGIC_LOOPS $top $name"
}
