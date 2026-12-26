// Trace the connected gate nets once. Keep explicit SRAM and clock-gate
// terminals visible even when a buffer splits the net during timing repair.
/* verilator tracing_off */
`include "cells.v"
/* verilator tracing_on */
`include "models.sv"
