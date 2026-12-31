yosys -import
set src $::env(PEER)/hardware/rtl
set top finals30248_components
set here [file dirname [info script]]
set base [file normalize [file join $here ../../../physical/stream72]]
set kit $::env(PDK)
set lib $kit/lib/NangateOpenCellLibrary_typical.lib
read_liberty -lib $lib
read_verilog -sv -lib -nooverwrite $base/models.sv
read_verilog -sv -defer -DSYNTHESIS $here/components.sv $here/../q128/memory.sv {*}[lsort [glob $src/*.sv]]
hierarchy -check -top $top
synth -top $top -noabc
check -assert
techmap -map $kit/cells_latch.v
dfflibmap -liberty $lib
abc -D 6000 -constr $base/load.constr -liberty $lib
# Assign stable instance names to ABC cells before flattening so the
# controller, DMA and memory wrapper can be counted independently.
yosys rename -hide {w:*$func$*}
write_verilog -noattr -noexpr -nohex -simple-lhs hierarchical.v
design -reset
read_liberty -lib $lib
read_verilog -sv -lib -nooverwrite $base/models.sv
read_verilog -sv hierarchical.v
hierarchy -check -top $top
yosys rename -hide w:*
flatten
opt_clean -purge
check -assert
select -assert-count 135 t:fakeram45_1024x32
select -assert-count 24 t:fakeram45_128x32
select -assert-count 7 c:engine.* t:fakeram45_1024x32 %i
select -assert-count 24 c:engine.* t:fakeram45_128x32 %i
select -assert-count 128 c:shared.* t:fakeram45_1024x32 %i
tee -o mapped.json stat -json -liberty $lib
foreach section {engine csr shared} {
  select -assert-any c:$section.*
  tee -o $section.json stat -json -liberty $lib c:$section.*
}
hilomap -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
write_verilog -noattr -noexpr -nohex -simple-lhs mapped.v
