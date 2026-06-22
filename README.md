![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# BRISQ: Binary Reduced Inverse SQrt

BRISQ is a Tiny Tapeout SystemVerilog project that computes an approximate
single-precision inverse square root, `1 / sqrt(x)`, using a compact folded
datapath. The top-level module is `tt_um_brisq`.

The design accepts one IEEE-754 binary32 value over an 8-bit byte-serial input
bus and returns one binary32 result over an 8-bit byte-serial output bus.

## How It Works

The accelerator implements one Newton-Raphson refinement:

```text
y1 = y0 * (1.5 - 0.5 * x * y0 * y0)
```

The initial estimate `y0` is generated with a Quake-style integer seed:

```systemverilog
seed_y0 = WTF - {1'b0, shift_in_reg[30:1]}
```

`WTF` is a localparam in `src/top.sv` and is currently `31'h5F3759DF`.
The testbench reads that constant from the RTL so expected values stay aligned
if the seed is changed.

To fit in a small Tiny Tapeout tile, the datapath reuses:

- one truncated FP32-style multiplier in `src/fp32_mul.sv`
- one fixed-point subtractor for the `1.5 - b` Newton term in `src/fp32_sub.sv`
- one FSM in `src/top.sv` for receive, compute, and transmit states

This is an area-oriented approximation. The arithmetic keeps the high
`PRECISION_BITS` fraction bits, defaults to 11 precision bits, and does not
implement a full IEEE-754 rounding-mode FPU.

## I/O Protocol

All input and output values are transferred most-significant byte first.

| Signal | Direction | Description |
| --- | --- | --- |
| `ui_in[7:0]` | input | Input byte for the 32-bit FP32 operand |
| `uio_in[0]` | input | Assert for one clock when `ui_in[7:0]` contains a valid byte |
| `uo_out[7:0]` | output | Output byte for the 32-bit FP32 result |
| `uio_out[7]` | output | Output byte valid |
| `uio_out[6]` | output | Final output byte of the transaction |
| `uio[5:1]` | input/unused | Unused |

Input transaction:

1. After reset, drive byte 3 of the operand, bits `[31:24]`, on `ui_in[7:0]`
   and assert `uio_in[0]`.
2. Repeat for bytes `[23:16]`, `[15:8]`, and `[7:0]`.
3. `uio_in[0]` may be deasserted to pause between input bytes.
4. After the fourth byte is accepted, the design computes for four clocks.

Output transaction:

1. When `uio_out[7]` is high, sample `uo_out[7:0]`.
2. Four output bytes are produced most-significant byte first.
3. `uio_out[6]` is high with the fourth output byte.

## Special Cases

The top-level handles common FP32 special cases before selecting the datapath
result:

| Input class | Output |
| --- | --- |
| zero or subnormal | `+inf` |
| negative value | quiet NaN |
| `+inf` | `+0.0` |
| NaN | quiet NaN |

## Repository Layout

```text
src/top.sv       Tiny Tapeout wrapper, SerDes, FSM, seed, special cases
src/fp32_mul.sv  Truncated positive-magnitude FP32-style multiplier
src/fp32_sub.sv  Parametric subtractor for the 1.5 Newton correction term
test/tb.sv       SystemVerilog cocotb wrapper
test/test.py     Self-checking vector test
test/sweep.py    Accuracy sweep that writes CSV and plot artifacts
```

## Testing

Install the Python test dependencies once:

```sh
cd test
python3 -m pip install -r requirements.txt
```

Run the RTL vector test:

```sh
cd test
make -B
```

Run the positive-normal sweep and generate `sweep_results/isqrt_sweep.csv` plus
`sweep_results/isqrt_sweep.png`:

```sh
cd test
make sweep
```

Increase the sweep size with:

```sh
cd test
make sweep SWEEP_POINTS=4096
```

Run a gate-level simulation after hardening by copying the generated gate-level
netlist to `test/gate_level_netlist.v`:

```sh
cd test
make -B GATES=yes
```

The testbench writes `test/tb.fst`. Open it with GTKWave or Surfer:

```sh
gtkwave test/tb.fst test/tb.gtkw
surfer test/tb.fst
```

## References

- I was inspired by this video that I saw on youtube: https://www.youtube.com/watch?v=p8u_k2LIZyo
- More info on the algorithm: https://en.wikipedia.org/wiki/Fast_inverse_square_root

## Tiny Tapeout

Project metadata and pin names are in `info.yaml`. The generated datasheet text
is in `docs/info.md`.
