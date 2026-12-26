# Size and distribute reset, address and byte-enable loads before searching
# for setup improvements. Cell locations are not available at this stage.
repair_design -pre_placement -slew_margin 10 -cap_margin 10
repair_timing -setup -setup_margin 0.05 -repair_tns 100 -max_iterations 200
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
