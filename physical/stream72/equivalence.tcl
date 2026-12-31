# Compare the Boolean logic on both sides of placement and routing.
# State, memory and hard-block outputs are independent common inputs.
# Their data, clock, reset and enable pins are all compared as outputs.
yosys -import
set root [file normalize [file join [file dirname [info script]] ../..]]
set std $::env(PDK)/lib/NangateOpenCellLibrary_typical.lib
set top $::env(TOP)
set folder $::env(FINAL_DIR)
set clocks {}

proc get_clocks_in_design {name top} {
  tee -q -o $name.clocks select -list $top/t:CLKGATE_X*
  set f [open $name.clocks r]
  set result {}
  while {[gets $f line] >= 0} {
    if {[string first $top/ $line] != 0} {error "Clock gate name $line"}
    lappend result [string range $line [expr {[string length $top]+1}] end]
  }
  close $f
  return $result
}

foreach {version stage} {gold 1_synth_lec gate 6_final} {
  read_liberty -lib $std
  read_verilog -sv -lib -nooverwrite $root/physical/stream72/models.sv
  switch -- $top {
    fc1_column {}
    fc1_bridge {
      if {![info exists ::env(STREAM24_PNR)]} {
        read_verilog -sv -lib -DSYNTHESIS $root/soc/stream72/rtl/fc1_array.sv
      }
    }
    kwt_e203_soc_top {
      set flags {}
      if {[info exists ::env(STREAM24_PNR)]} {lappend flags -DFC1_STREAM24}
      read_verilog -sv -lib {*}$flags $root/soc/stream72/rtl/fc1_bridge.sv
    }
    default {error "Unknown proof target $top"}
  }
  read_verilog -sv $folder/$stage.v
  hierarchy -check -top $top
  check -assert
  tee -o $version.cells.json stat -json
  dict set clocks $version [get_clocks_in_design $version $top]
  foreach family {DFF DFFR DFFS DFFRS DLH DLL CLKGATE} {
    expose -evert -sep __${family}__ $top/t:${family}_X*
  }
  foreach module {fc1_column fc1_bridge fakeram45_1024x32 fakeram45_128x32} {
    expose -evert -sep __${module}__ $top/t:$module
  }
  check -assert
  read_liberty -overwrite -ignore_miss_func -ignore_miss_data_latch $std
  hierarchy -check -top $top
  flatten -noscopeinfo
  opt
  check -assert
  scc -expect 0
  tee -o $version.logic.json stat -json
  yosys rename $top $version
  design -stash $version
}

design -copy-from gold gold
design -copy-from gate gate
set copies 0
foreach name [dict get $clocks gold] {
  if {$name ni [dict get $clocks gate]} {error "Lost clock gate $name"}
}
foreach name [dict get $clocks gate] {
  if {$name in [dict get $clocks gold]} {continue}
  if {![regexp {^splitgate_(.+)_[0-9]+$} $name _ src] &&
      ![regexp {^clone_[0-9]+_(.+)$} $name _ src]} {error "Unmatched clock gate $name"}
  if {$src ni [dict get $clocks gold]} {error "Unknown source for $name"}
  # A split clock can use the original gated clock as its cut input
  # only when the copy has the same CK and E. Prove those two equalities
  # explicitly in the same miter, including every physical copy.
  foreach pin {CK E} {
    add -output ${name}__CLKGATE__${pin} 1 gold
    connect -nomap -nounset -set ${name}__CLKGATE__${pin} ${src}__CLKGATE__${pin} gold
  }
  delete -input gate/w:${name}__CLKGATE__GCK
  connect -nomap -nounset -set ${name}__CLKGATE__GCK ${src}__CLKGATE__GCK gate
  incr copies
}
check -assert
tee -q -o gold.outputs select -list gold/o:*
tee -q -o gate.outputs select -list gate/o:*
miter -equiv -flatten gold gate comparison
hierarchy -check -top comparison
opt -purge
check -assert
scc -expect 0
tee -o miter.json stat -json
tee -o proof.log sat -verify -enable_undef -set-def-inputs -prove trigger 0 -show trigger
puts "ENDPOINT_CHECK $top original=[llength [dict get $clocks gold]] additional=$copies"
