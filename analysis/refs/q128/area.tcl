# Reopen the gate simulation netlist. The writer gives private ABC cells
# stable instance names, so every cell retains its original hierarchy.
set base [file normalize [file join [file dirname [info script]] ../../../physical/stream72]]
set lib $::env(PDK)/lib/NangateOpenCellLibrary_typical.lib
set out $::env(RUN)/area
file mkdir $out
yosys read_liberty -lib $lib
yosys read_verilog -sv -lib -nooverwrite $base/models.sv
yosys read_verilog -sv $::env(RUN)/hierarchical.v
yosys hierarchy -check -top kwt_ffn1_soc
yosys rename -hide w:*
yosys flatten
yosys opt_clean -purge
yosys check -assert
yosys select -assert-count 36 t:fakeram45_128x32
yosys select -assert-count 176 t:fakeram45_1024x32
yosys select -set cpu c:cpu.*
yosys select -set shared c:bus.shared.*
yosys select -set engine c:bus.accelerator.*
yosys select -set control c:* @cpu %d @shared %d @engine %d
yosys tee -o $out/full.json stat -json -liberty $lib
foreach group {cpu shared engine control} {
    yosys select -assert-any @$group
    yosys tee -o $out/$group.json stat -json -liberty $lib @$group
}
