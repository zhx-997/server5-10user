set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name chip -voltage_domains CORE -pins metal9
add_pdn_stripe -grid chip -layer metal1 -width 0.17 -pitch 2.4 -offset 0 -followpins
add_pdn_stripe -grid chip -layer metal4 -width 0.48 -pitch 40 -offset 4
add_pdn_stripe -grid chip -layer metal7 -width 1.40 -pitch 30 -offset 2
add_pdn_stripe -grid chip -layer metal8 -width 1.40 -pitch 48 -offset 4
add_pdn_stripe -grid chip -layer metal9 -width 2.40 -pitch 60 -offset 4
add_pdn_connect -grid chip -layers {metal1 metal4}
add_pdn_connect -grid chip -layers {metal4 metal7}
add_pdn_connect -grid chip -layers {metal7 metal8}
add_pdn_connect -grid chip -layers {metal8 metal9}
define_pdn_grid -name accelerator -voltage_domains CORE -macro -cells {fc1_bridge} -halo {2 2 2 2}
add_pdn_connect -grid accelerator -layers {metal8 metal9}
define_pdn_grid -name sram -voltage_domains CORE -macro -cells {fakeram45_1024x32} -halo {2 2 2 2}
add_pdn_stripe -grid sram -layer metal5 -width 0.93 -pitch 10 -offset 2
add_pdn_stripe -grid sram -layer metal6 -width 0.93 -pitch 10 -offset 2
add_pdn_connect -grid sram -layers {metal4 metal5}
add_pdn_connect -grid sram -layers {metal5 metal6}
add_pdn_connect -grid sram -layers {metal6 metal7}
