# Tie off constants using the Nangate45 library before handing the netlist
# to the physical tool. Keep hierarchical names for activity annotation.
yosys -import
set kit $::env(PDK)
read_liberty -lib $kit/lib/NangateOpenCellLibrary_typical.lib
set top kwt_e203_soc_top
if {[info exists ::env(TOP)] && $::env(TOP) eq "kwt_ffn1_soc"} {
    set top kwt_ffn1_soc
    read_verilog -sv -lib -nooverwrite [file join [file dirname [info script]] models.sv]
} else {
    read_verilog -sv -lib [file join [file dirname [info script]] memory.sv]
}
read_verilog -sv hierarchical.v
hierarchy -check -top $top
hilomap -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
check -assert
write_verilog -norename -noattr -noexpr -nohex -simple-lhs tied.v
