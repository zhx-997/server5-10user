// The synthesized nets already carry each gate's input and output activity.
// Exclude duplicate internals of the imported cell definitions from tracing.
/* verilator tracing_off */
`include "cells.v"
`include "models.sv"
/* verilator tracing_on */
