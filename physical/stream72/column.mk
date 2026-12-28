export DESIGN_NAME = fc1_column
export PLATFORM = nangate45
override MAX_ROUTING_LAYER = metal6
export MAX_ROUTING_LAYER
export VERILOG_FILES = $(FC1_ROOT)/soc/stream72/rtl/kwt_quantize.sv \
                       $(FC1_ROOT)/soc/stream72/rtl/kwt_mul16_pipe.sv \
                       $(FC1_ROOT)/soc/stream72/rtl/kwt43_dot.sv \
                       $(FC1_ROOT)/soc/stream72/rtl/fc1_array.sv
export SDC_FILE = $(FC1_ROOT)/physical/stream72/stream.sdc
export CORE_UTILIZATION = 45
export PLACE_DENSITY_LB_ADDON = 0.18
export TNS_END_PERCENT = 100
export SYNTH_REPEATABLE_BUILD = 1
export GPL_PLACE_IOS = 1
export HOLD_SLACK_MARGIN = 0.030
export SETUP_SLACK_MARGIN = 0.050
export SKIP_CTS_REPAIR_TIMING = 1
export POST_CTS_TCL = $(FC1_ROOT)/physical/stream72/cts_repair.tcl
