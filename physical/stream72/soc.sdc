create_clock -name core -period 6.666666667 [get_ports hfextclk]
create_clock -name aon -period 30517.578125 [get_ports lfextclk]
create_clock -name jtag -period 100.000 [get_ports io_pads_jtag_TCK_i_ival]
create_generated_clock -name system_out -source [get_ports hfextclk] -divide_by 1 [get_ports sys_clk]
set_clock_groups -asynchronous -group {core system_out} -group aon -group jtag
set_clock_uncertainty -setup 0.300 [all_clocks]
set_clock_uncertainty -hold 0.100 [all_clocks]
set_clock_transition 0.100 [all_clocks]
# Functional straps match stream_tb. All three low would put forwarded
# diagnostic clocks on GPIOA[30:31] instead of the GPIO data outputs.
set_case_analysis 1 [get_ports {io_pads_dbgmode0_n_i_ival io_pads_dbgmode1_n_i_ival io_pads_dbgmode2_n_i_ival}]
set_input_transition 0.100 [all_inputs -no_clock]
foreach pin [all_inputs -no_clock] {
  set clk core
  set name [get_full_name $pin]
  if {[string match io_pads_aon* $name] || [string match io_pads_dbgmode* $name] || [string match io_pads_bootrom* $name]} {set clk aon}
  if {[string match io_pads_jtag* $name]} {set clk jtag}
  set_input_delay -clock $clk -max 1.000 $pin
  set_input_delay -clock $clk -min 0.100 $pin
}
foreach pin [all_outputs] {
  set name [get_full_name $pin]
  set clk core
  if {[string match io_pads_jtag* $name]} {set clk jtag}
  if {[string match io_pads_aon* $name] || [string match lfxoscen $name]} {set clk aon}
  set_output_delay -clock $clk -max 1.000 $pin
  set_output_delay -clock $clk -min -0.100 $pin
}
set_load 3.898 [all_outputs]
set_max_fanout 32 [current_design]
