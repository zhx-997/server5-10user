# Preserve the exact mapped logic used in the SoC gate simulation.
yosys -import
set base [file normalize [file join [file dirname [info script]] ../stream72]]
set lib $::env(PDK)/lib/NangateOpenCellLibrary_typical.lib
read_liberty -lib $lib
read_verilog -sv -lib -nooverwrite $base/models.sv
read_verilog -sv $::env(SOC_SOURCE)/hierarchical.v
set ref {\$paramod\fc1_bridge\ROWS=s32'00000000000000000000000000000101}
yosys rename $ref fc1_bridge
hierarchy -check -top fc1_bridge
yosys rename -hide w:*
flatten
opt_clean -purge
check -assert
select -assert-count 8 t:fakeram45_1024x32
select -assert-count 16 t:fakeram45_128x32
tee -o block.json stat -json -liberty $lib
hilomap -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
write_verilog -noattr -noexpr -nohex -simple-lhs bridge.v
# This audit uses a separate in-memory view after writing the complete
# module. The platform APB slaves do not consume the peripheral byte mask.
select -assert-count 1 fc1_bridge/w:p_mask
delete -output fc1_bridge/w:p_mask
opt_clean -purge
select -set used c:* t:LOGIC0_X1 %d t:LOGIC1_X1 %d
tee -o connected.json stat -json -liberty $lib @used
