# Attribute the cells of the mapped SoC before placement and timing repair.
yosys -import
set lib $::env(PDK)/lib/NangateOpenCellLibrary_typical.lib
set out $::env(AREA_DIR)
file mkdir $out
read_liberty -lib $lib
read_verilog -sv -lib -nooverwrite [file join [file dirname [info script]] models.sv]
read_verilog -sv $::env(RUN)/hierarchical.v
hierarchy -check -top kwt_e203_soc_top
# Only the instance paths are needed for grouping. Shorten internal net names
# before expanding the repeated multiplier columns.
yosys rename -hide w:*
flatten
opt_clean -purge
check -assert
select -assert-count 264 t:fakeram45_1024x32
set small 64
if {[info exists ::env(STREAM24)] && $::env(STREAM24) != 0} {set small 16}
select -assert-count $small t:fakeram45_128x32
tee -o $out/full.json stat -json -liberty $lib
select -set bridge c:u_e203_subsys_top.u_e203_subsys_main.u_stream.*
select -set shared c:u_shared_sram.*
select -set cpu c:u_e203_subsys_top.u_e203_subsys_main.u_e203_cpu_top.*
select -set other c:* @bridge %d @shared %d @cpu %d
foreach section {bridge shared cpu other} {
    select -assert-any @$section
    tee -o $out/$section.json stat -json -liberty $lib @$section
}
