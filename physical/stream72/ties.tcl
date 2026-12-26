# Tie off constants using the Nangate45 library before handing the netlist
# to the physical tool. Keep hierarchical names for activity annotation.
yosys -import
set kit $::env(PDK)
read_liberty -lib $kit/lib/NangateOpenCellLibrary_typical.lib
read_verilog -sv -lib [file join [file dirname [info script]] ../../analysis/ppa/memory.sv]
read_verilog -sv hierarchical.v
hierarchy -check -top kwt_e203_soc_top
hilomap -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
check -assert
write_verilog -norename -noattr -noexpr -nohex -simple-lhs tied.v
