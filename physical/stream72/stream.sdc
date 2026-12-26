create_clock -name core -period 6.666666667 [get_ports clk]
set_clock_uncertainty -setup 0.300 [get_clocks core]
set_clock_uncertainty -hold 0.100 [get_clocks core]
set_clock_transition 0.100 [get_clocks core]
set data [all_inputs -no_clock]
set_input_transition 0.100 $data
set_input_delay -clock core -max 1.000 $data
set_input_delay -clock core -min 0.100 $data
set_output_delay -clock core -max 1.000 [all_outputs]
set_output_delay -clock core -min -0.100 [all_outputs]
set_load 3.898 [all_outputs]
set_max_fanout 32 [current_design]
