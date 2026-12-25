set pdk orfs/flow/platforms/nangate45
read_lef $pdk/lef/NangateOpenCellLibrary.tech.lef
read_lef $pdk/lef/NangateOpenCellLibrary.macro.mod.lef
read_liberty $::env(LIB)
read_verilog build/lane/mapped.v
link_design aligned
create_clock -period 6.666666667 -name core [get_ports clk]
set_input_transition 0.100 [all_inputs -no_clock]
set_clock_transition 0.100 [get_clocks core]
set_load 3.898 [all_outputs]
read_vcd -scope tb/dut build/lane/gate.vcd
report_activity_annotation
report_power -digits 6
