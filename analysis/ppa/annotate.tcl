# Pin counts are obtained from the measured RTL task windows, not from
# default port activities. Check the one-to-one mapping before reporting.
set trace analysis/ppa/activity/$top.csv
set fd [open $trace r]
if {[gets $fd] ne "port,cycles,high,edges"} {error "Invalid activity columns"}
set matched [dict create]
set inputs_by_name [dict create]
foreach pin $data { dict set inputs_by_name [get_full_name $pin] $pin }
while {[gets $fd row]>=0} {
    lassign [split $row ,] name cycles high edges
    if {![dict exists $inputs_by_name $name] || [dict exists $matched $name]} {
        error "Unexpected activity port $name"
    }
    set port [dict get $inputs_by_name $name]
    if {$cycles != 3181541 || $edges > $cycles || $edges < 0 || $high < 0 || $high > $cycles} {
        error "Invalid counters $name"
    }
    dict set matched $name 1
    set_power_activity -input_ports $port -activity [expr {double($edges)/$cycles}] -duty [expr {double($high)/$cycles}]
}
close $fd
if {[dict size $matched] != [llength $data]} {error "Activity does not cover every non-clock input"}
puts "ACTIVITY_PINS [dict size $matched] / [llength $data]"
report_activity_annotation
