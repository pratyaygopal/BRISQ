# BRISQ Testbench

This directory contains the cocotb tests for the `tt_um_brisq` Tiny Tapeout
design.

## Files

```text
tb.sv              SystemVerilog wrapper that instantiates tt_um_brisq
test.py            Self-checking vector test
sweep.py           Positive-normal accuracy sweep and plot generator
float_vectors.txt  Hex FP32 vectors used by test.py
Makefile           cocotb/Icarus simulation flow
```

The RTL vector test drives the byte-serial interface, checks the output status
bits, and compares each result with a Python model of the same approximate
datapath. The Python model reads the RTL `WTF` seed localparam through the
testbench, so changing the seed constant in `src/top.sv` updates the expected
values automatically.

## Setup

Install the Python dependencies once:

```sh
python3 -m pip install -r requirements.txt
```

The default simulator is Icarus Verilog:

```sh
SIM=icarus
```

## Run the RTL Vector Test

```sh
make -B
```

The test reads `float_vectors.txt`, sends each operand most-significant byte
first, and expects four output bytes most-significant byte first. It also checks
that:

- `uio_out[7]` is high while output bytes are valid
- `uio_out[6]` is high on the final output byte
- `uio_oe[7:6]` marks both status pins as outputs

## Run the Sweep

```sh
make sweep
```

The sweep generates positive normal FP32 inputs across a broad logarithmic range
and writes:

```text
sweep_results/isqrt_sweep.csv
sweep_results/isqrt_sweep.png
```

Increase the number of sweep points with:

```sh
make sweep SWEEP_POINTS=4096
```

Write sweep artifacts somewhere else with:

```sh
make sweep SWEEP_DIR=/tmp/brisq_sweep
```

## Gate-Level Simulation

After hardening, copy the generated gate-level netlist to:

```text
test/gate_level_netlist.v
```

Then run:

```sh
make -B GATES=yes
```

The Makefile also auto-selects gate-level mode when `gate_level_netlist.v` is
present, matching the Tiny Tapeout GitHub Action flow.

## Waveforms

By default the testbench writes:

```text
tb.fst
```

Open it with GTKWave:

```sh
gtkwave tb.fst tb.gtkw
```

or with Surfer:

```sh
surfer tb.fst
```

To write a VCD instead, change the `$dumpfile` name in `tb.sv` to `tb.vcd` and
disable FST output in the simulator flow:

```sh
make -B FST=
```
