yosys -import
set kit $::env(PDK)
set src $::env(Q128_SRC)
set root [file normalize [file join [file dirname [info script]] ../../..]]
set base $root/physical/stream72
set lib $kit/lib/NangateOpenCellLibrary_typical.lib
set top kwt_ffn1_soc
read_liberty -lib $lib
read_verilog -sv -lib -nooverwrite $base/models.sv
set files [list $base/tcm.sv $base/clock.sv $root/analysis/refs/q128/memory.sv]
set list_file [open $src/filelists/soc.f r]
foreach line [split [string trim [read $list_file]] "\n"] {
    set rel [string trim $line]
    if {[file tail $rel] in {kwt_sram_clock_gate.sv kwt_banked_sram.sv e203_clkgate.v}} { continue }
    lappend files $src/$rel
}
close $list_file
read_verilog -sv -defer -DSYNTHESIS -DDISABLE_SV_ASSERTION -I$src/rtl -I$src/tests -I$src/vendor/e203/rtl/e203/core {*}$files
hierarchy -check -top $top
synth -top $top -noabc
check -assert
techmap -map $kit/cells_latch.v
dfflibmap -liberty $lib
abc -D 6000 -constr $base/load.constr -liberty $lib
yosys rename -hide {w:*$func$*}
yosys rename -enumerate -pattern q128_local_% {w:*$func$*}
select -assert-none {w:*$func$*}
write_verilog -noattr -noexpr -nohex -simple-lhs hierarchical.v
design -reset
source $root/analysis/refs/q128/area.tcl
