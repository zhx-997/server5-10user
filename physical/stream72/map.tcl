yosys -import
set lib $::env(PDK)/lib/NangateOpenCellLibrary_typical.lib
set top $::env(TOP)
set args [list -sv -DSYNTHESIS -DDISABLE_SV_ASSERTION -DFC1_ROWS=$::env(ROWS)]
set small 64
if {$::env(STREAM24) != 0} {
    set small 16
    lappend args -DFC1_STREAM24 -DFC1_BITS=$::env(STREAM24) -DFC1_WEIGHT_BITS=$::env(WEIGHT_BITS)
}
if {$top eq "kwt_e203_soc_top"} { lappend args -defer }
if {$::env(TARGET) eq "chip"} {
    read_verilog -sv -lib $::env(BRIDGE_PORTS)
    lappend args -DFC1_HARD_BRIDGE
}
foreach dir [split $::env(INC) :] {lappend args -I$dir}
if {$::env(TARGET) in {macros contest}} {
    lappend args -DKWT_USE_FOUNDRY_SRAM
}
if {$::env(TARGET) ni {macros contest}} {read_liberty -lib $lib}
read_verilog {*}$args {*}[split $::env(SRC) :]
if {$top eq "fc1_bridge"} {
    chparam -set ROWS $::env(ROWS) $top
}
hierarchy -check -top $top
if {$::env(TARGET) in {macros contest}} {
    synth -top $top -noabc
    check -assert
    flatten
    opt_clean
    scc -expect 0
    select -assert-count 8 t:RAMSP1024X16
    select -assert-count $small t:RAMSP128X16
    if {$::env(TARGET) eq "contest"} {
        select -assert-count 24 t:RAMSP8KX32
        select -assert-count 8 t:RAMSP4KX64
    }
    tee -o macros.json stat -json
    check -assert
    exit
}
synth -top $top -noabc
check -assert
techmap -map $::env(PDK)/cells_latch.v
dfflibmap -liberty $lib
abc -D 6000 -constr [file join [file dirname [info script]] load.constr] -liberty $lib
# Function-local aliases can include source paths and line numbers. Let
# the Verilog writer number them like other internal wires so that SAIF
# readers do not mistake part of a net name for a hierarchy separator.
if {$::env(TARGET) eq "soc"} {
    yosys rename -hide {w:*$func$*}
    select -assert-none {w:*$func$*}
}
write_verilog -noattr -noexpr -nohex -simple-lhs hierarchical.v
flatten
opt_clean -purge
check -assert
if {$::env(TARGET) eq "chip"} {
    select -assert-count 1 t:fc1_bridge
    select -assert-count 256 t:fakeram45_1024x32
    hilomap -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
} elseif {$::env(TARGET) eq "shared"} {
    select -assert-count 128 t:fakeram45_1024x32
} else {
    select -assert-count $small t:fakeram45_128x32
    if {$top eq "fc1_bridge"} {
        select -assert-count 8 t:fakeram45_1024x32
    } else {
        select -assert-count 264 t:fakeram45_1024x32
    }
}
stat -liberty $lib
tee -o mapped.json stat -json -liberty $lib
write_verilog -noattr -noexpr -nohex -simple-lhs mapped.v
