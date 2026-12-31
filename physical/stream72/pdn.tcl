set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name fabric -voltage_domains CORE -pins metal8
add_pdn_stripe -grid fabric -layer metal1 -width 0.17 -pitch 2.4 -offset 0 -followpins
add_pdn_stripe -grid fabric -layer metal4 -width 0.48 -pitch 40 -offset 4
add_pdn_stripe -grid fabric -layer metal7 -width 1.40 -pitch 30 -offset 2
add_pdn_stripe -grid fabric -layer metal8 -width 1.40 -pitch 36 -offset 4
add_pdn_connect -grid fabric -layers {metal1 metal4}
add_pdn_connect -grid fabric -layers {metal4 metal7}
add_pdn_connect -grid fabric -layers {metal7 metal8}
if {![info exists ::env(STREAM24_PNR)]} {
  define_pdn_grid -name columns -voltage_domains CORE -macro -cells {fc1_column} -halo {2 2 2 2}
  add_pdn_connect -grid columns -layers {metal7 metal8}
}
define_pdn_grid -name banks -voltage_domains CORE -macro -cells {fakeram45_128x32 fakeram45_1024x32} -halo {2 2 2 2}
add_pdn_stripe -grid banks -layer metal5 -width 0.93 -pitch 10 -offset 2
add_pdn_stripe -grid banks -layer metal6 -width 0.93 -pitch 10 -offset 2
add_pdn_connect -grid banks -layers {metal4 metal5}
add_pdn_connect -grid banks -layers {metal5 metal6}
add_pdn_connect -grid banks -layers {metal6 metal7}
