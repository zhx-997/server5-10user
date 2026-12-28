export DESIGN_NAME = fc1_bridge
export PLATFORM = nangate45
export VERILOG_FILES = $(sort $(wildcard $(FC1_ROOT)/soc/stream72/rtl/fc1_*.sv)) \
                       $(FC1_ROOT)/soc/stream72/rtl/kwt43_unpack.sv \
                       $(FC1_ROOT)/soc/stream72/rtl/kwt_sp_ram.sv \
                       $(FC1_ROOT)/physical/stream72/memory.sv
export VERILOG_DEFINES = -DFC1_HARD_COLUMN
export SDC_FILE = $(FC1_ROOT)/physical/stream72/stream.sdc
export ADDITIONAL_LEFS = $(COLUMN_DIR)/fc1_column.lef \
  $(PLATFORM_DIR)/lef/fakeram45_128x32.lef $(PLATFORM_DIR)/lef/fakeram45_1024x32.lef
export ADDITIONAL_LIBS = $(COLUMN_DIR)/fc1_column_typ.lib \
  $(PLATFORM_DIR)/lib/fakeram45_128x32.lib $(PLATFORM_DIR)/lib/fakeram45_1024x32.lib
export ADDITIONAL_GDS = $(COLUMN_DIR)/6_final.gds
export MACRO_PLACEMENT_TCL = $(FC1_ROOT)/physical/stream72/place.tcl
export IO_CONSTRAINTS = $(FC1_ROOT)/physical/stream72/pins.tcl
export PLACE_PINS_ARGS = -min_distance 5
export CELL_PAD_IN_SITES_GLOBAL_PLACEMENT = 3
export CELL_PAD_IN_SITES_DETAIL_PLACEMENT = 2
export CAP_MARGIN = 20
export SLEW_MARGIN = 20
export PDN_TCL = $(FC1_ROOT)/physical/stream72/pdn.tcl
export DIE_AREA = 0 0 1480 1480
export CORE_AREA = 12 12 1468 1468
export PLACE_DENSITY = 0.32
export GPL_PLACE_IOS = 1
export TNS_END_PERCENT = 100
export SYNTH_REPEATABLE_BUILD = 1
export HOLD_SLACK_MARGIN = 0.030
export SETUP_SLACK_MARGIN = 0.050
export SKIP_CTS_REPAIR_TIMING = 1
export PRE_CTS_TCL = $(FC1_ROOT)/physical/stream72/antennas.tcl
export POST_CTS_TCL = $(FC1_ROOT)/physical/stream72/cts_repair.tcl
export POST_GLOBAL_ROUTE_TCL = $(FC1_ROOT)/physical/stream72/interconnect.tcl
