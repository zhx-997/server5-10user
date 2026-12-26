# Use the same netlist, time window, load and activity source as report_power.
# Keep the instance-level detail in the build directory.
source [file join [file dirname [info script]] power.tcl]
report_activity_annotation -report_unannotated -report_annotated > $out/pins.rpt
set f [open $out/types.tsv w]
foreach inst [get_cells -hierarchical *] {
  puts $f "[get_full_name $inst]\t[get_property $inst ref_name]"
}
close $f
set f [open $out/inputs.txt w]
foreach pin [all_inputs] {
  puts $f [get_full_name $pin]
}
close $f
