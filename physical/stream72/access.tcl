# Retain the actual upper-metal openings for chip-level power straps.
read_db $::env(BRIDGE_DIR)/6_final.odb
write_abstract_lef -bloat_factor 2 $::env(BRIDGE_DIR)/fc1_access.lef
