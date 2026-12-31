# Use the same mapped SoC as the activity runs. Place the already routed
# bridge as one macro and retain the full platform, including its clocks.
yosys -import
set base [file normalize [file join [file dirname [info script]] ../stream72]]
set lib $::env(PDK)/lib/NangateOpenCellLibrary_typical.lib
read_liberty -lib $lib
read_verilog -sv -lib -nooverwrite $base/models.sv
read_verilog -sv $::env(SOC_SOURCE)/hierarchical.v
set ref {\$paramod\fc1_bridge\ROWS=s32'00000000000000000000000000000101}
yosys rename $ref fc1_bridge
select -assert-count 1 e203_subsys_main/c:u_stream
chtype -set fc1_bridge e203_subsys_main/c:u_stream
blackbox fc1_bridge
hierarchy -check -top kwt_e203_soc_top
flatten
opt_clean -purge
check -assert
select -assert-count 1 t:fc1_bridge
select -assert-count 256 t:fakeram45_1024x32
select -assert-none t:fakeram45_128x32
tee -o platform.json stat -json -liberty $lib
hilomap -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
write_verilog -noattr -noexpr -nohex -simple-lhs chip.v
