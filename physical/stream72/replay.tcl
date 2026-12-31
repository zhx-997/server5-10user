# Open the final database in a new process. Use the original SDC to keep
# the 150 MHz clock period at full precision when re-reading the SPEF.
set base [file dirname [info script]]
set kit $::env(PDK)
set results $::env(FINAL_DIR)
set out $::env(REVIEW_DIR)
set design $::env(TOP)
set sdc stream.sdc
file mkdir $out
read_liberty $kit/lib/NangateOpenCellLibrary_typical.lib
switch -- $design {
  fc1_column {}
  fc1_bridge {
    read_liberty $kit/lib/fakeram45_128x32.lib
    read_liberty $kit/lib/fakeram45_1024x32.lib
    if {![info exists ::env(STREAM24_PNR)]} {read_liberty $::env(COLUMN_DIR)/fc1_column_typ.lib}
  }
  kwt_e203_soc_top {
    read_liberty $kit/lib/fakeram45_1024x32.lib
    read_liberty $::env(BRIDGE_DIR)/fc1_bridge_typ.lib
    set sdc soc.sdc
  }
  default {error "Unknown timing target: $design"}
}
read_db $results/6_final.odb
if {[[ord::get_db_block] getName] ne $design} {error "Wrong design database"}
read_sdc $base/$sdc
set_propagated_clock [all_clocks]
read_spef $results/6_final.spef
report_parasitic_annotation -report_unannotated > $out/annotation.rpt
check_setup -verbose > $out/coverage.rpt
report_check_types -max_slew -max_capacitance -max_fanout -violators -max_count 500000 \
  -digits 6 -no_line_splits > $out/limits.rpt
report_check_types -max_capacitance -max_count 500000 -no_line_splits -digits 6 > $out/capacitance.rpt
foreach {mode kind} {max setup min hold} {
  report_checks -path_delay $mode -group_path_count 5 -format full_clock_expanded \
    -fields {capacitance fanout input_pins net slew} -digits 6 > $out/$kind.rpt
  set ws [sta::worst_slack -$mode]
  set tns [sta::total_negative_slack -$mode]
  puts [format "REPLAY %s %s ws=%.8f tns=%.8f" $design $kind $ws $tns]
  if {$ws < 0 || $tns != 0 || [file size $out/$kind.rpt] == 0} {error "Check $kind"}
}

# OpenSTA also lists drivers without sinks. Check their connectivity in
# the final database, including unused outputs of multi-output cells.
set block [ord::get_db_block]
set log [open $out/annotation.rpt r]
if {![regexp {^Found ([0-9]+) unannotated drivers\.$} [gets $log] _ count]} {
  error "Unexpected OpenSTA annotation report"
}
set unloaded 0
set connected 0
for {set n 0} {$n < $count} {incr n} {
  set name [string trim [gets $log]]
  set index [string last / $name]
  if {$index == -1} {
    set term [$block findBTerm $name]
    if {$term eq "NULL" || [$term getIoType] ne "INPUT"} {error "Unknown input $name"}
  } else {
    set instance [$block findInst [string range $name 0 $index-1]]
    if {$instance eq "NULL"} {error "Unknown instance $name"}
    set term [$instance findITerm [string range $name $index+1 end]]
    if {$term eq "NULL" || [[$term getMTerm] getIoType] ne "OUTPUT"} {error "Unknown output $name"}
  }
  set net [$term getNet]
  if {$net eq "NULL" || [llength [$net getITerms]] + [llength [$net getBTerms]] == 1} {
    incr unloaded
  } else {
    incr connected
    puts "UNANNOTATED $name [$net getName]"
  }
}
if {[gets $log] ne "Found 0 partially unannotated drivers."} {error "Check SPEF coverage"}
close $log
puts "SPEF_CHECK $design unloaded=$unloaded connected=$connected"
if {$connected != 0} {error "Missing parasitics on connected nets"}
set cap_file [open $out/capacitance.rpt r]
set checked 0
set violations 0
set worst 0
while {[gets $cap_file line] >= 0} {
  if {![regexp {\((?:VIOLATED|MET)\)$} $line]} {continue}
  set fields [regexp -all -inline {\S+} $line]
  if {[llength $fields] != 5} {error "Unexpected capacitance entry: $line"}
  lassign $fields pin limit actual slack status
  incr checked
  if {$status eq "(VIOLATED)"} {
    puts "OVER_LIMIT $line"
    incr violations
  }
  set worst [expr {max($worst, $actual/$limit)}]
}
close $cap_file
puts "CAP_CHECK $design outputs=$checked violations=$violations max_ratio=$worst"
if {!$checked || $checked >= 500000 || $violations || $worst > 1} {error "Check driver loading"}
foreach file {coverage limits} {
  if {[file size $out/$file.rpt] != 0} {error "Check $out/$file.rpt"}
}
