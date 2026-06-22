<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

PISA computes an approximate IEEE-754 single-precision inverse square root using one Newton-Raphson iteration:

`y1 = y0 * (1.5 - 0.5 * x * y0 * y0)`

The initial seed is generated with the Quake-style integer aliasing constant `0x5f3759df`. The datapath is folded across one FP32 multiplier and one FP32 subtractor, with intermediate results registered between FSM states. Subnormal inputs and intermediate subnormal results are flushed to zero.

## How to test

Drive four input bytes on `ui_in[7:0]`, most-significant byte first. Assert `uio_in[0]` for each valid input byte. After the fourth byte, the design computes and shifts four output bytes on `uo_out[7:0]`, also most-significant byte first.

Run the cocotb RTL test from the `test` directory:

```sh
make -B
```

## External hardware

None.
