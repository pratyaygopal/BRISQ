# Sample testbench for a Tiny Tapeout project

This is a sample testbench for a Tiny Tapeout project. It uses [cocotb](https://docs.cocotb.org/en/stable/) to drive the DUT and check the outputs.
See below to get started or for more information, check the [website](https://tinytapeout.com/hdl/testing/).

## Setting up

1. Edit [Makefile](Makefile) and modify `VERILOG_SOURCES` to point to your SystemVerilog files.
2. Edit [tb.sv](tb.sv) and instantiate your module name.

## How to run

To run the RTL simulation:

```sh
make -B
```

To sweep the accelerator over a broad positive FP32 range and generate a CSV
plus plot:

```sh
make sweep
```

The sweep writes `sweep_results/isqrt_sweep.csv` and
`sweep_results/isqrt_sweep.png`. You can increase the number of samples with:

```sh
make sweep SWEEP_POINTS=4096
```

To run gatelevel simulation, first harden your project and copy `../runs/wokwi/results/final/verilog/gl/{your_module_name}.v` to `gate_level_netlist.v`.

Then run:

```sh
make -B GATES=yes
```

The Tiny Tapeout GL action copies the generated netlist to
`gate_level_netlist.v`, runs `make clean GATES=yes`, and then runs plain
`make`. The Makefile auto-selects gate-level mode when that netlist file is
present, so this local command is equivalent after the netlist has been copied:

```sh
make -B
```

If you wish to save the waveform in VCD format instead of FST format, edit tb.sv to use `$dumpfile("tb.vcd");` and then run:

```sh
make -B FST=
```

This will generate `tb.vcd` instead of `tb.fst`.

## How to view the waveform file

Using GTKWave

```sh
gtkwave tb.fst tb.gtkw
```

Using Surfer

```sh
surfer tb.fst
```
