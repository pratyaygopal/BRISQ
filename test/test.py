import os
import math
import re
import struct
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, ClockCycles, Timer

SAMPLE_DELAY_NS = 2
UIO_OUTPUT_ACTIVE = 0x80
UIO_OUTPUT_DONE = 0x40
UIO_STATUS_MASK = UIO_OUTPUT_ACTIVE | UIO_OUTPUT_DONE

def configured_precision_bits():
    precision_override = os.getenv("BRISQ_PRECISION_BITS")
    if precision_override is not None:
        return int(precision_override)

    top_path = os.path.join(os.path.dirname(__file__), "..", "src", "top.sv")
    with open(top_path, "r") as top_file:
        match = re.search(r"parameter\s+PRECISION_BITS\s*=\s*(\d+)",
                          top_file.read())
    return int(match.group(1)) if match else 8

MUL_FRAC_BITS = configured_precision_bits()

def parse_sv_int_literal(literal):
    literal = literal.strip().replace("_", "")
    match = re.fullmatch(r"(?:(?:\d+)?'[sS]?([bBoOdDhH]))?([0-9a-fA-F]+)", literal)
    if not match:
        raise ValueError(f"Unsupported SystemVerilog literal: {literal}")

    base_specifier, digits = match.groups()
    base = {"b": 2, "o": 8, "d": 10, "h": 16}.get(
        base_specifier.lower() if base_specifier else None,
        10,
    )
    return int(digits, base)

def hdl_int(dut, path):
    handle = dut
    for name in path.split("."):
        handle = getattr(handle, name)
    return int(handle.value)

def wtf_constant(dut):
    for path in ("user_project.WTF", "wtf_constant"):
        try:
            return hdl_int(dut, path) & 0x7FFFFFFF
        except (AttributeError, TypeError, ValueError):
            pass

    top_path = os.path.join(os.path.dirname(__file__), "..", "src", "top.sv")
    with open(top_path, "r") as top_file:
        match = re.search(
            r"localparam\s+(?:logic\s+)?(?:\[[^\]]+\]\s+)?WTF\s*=\s*([^;]+);",
            top_file.read(),
        )
    if not match:
        raise RuntimeError("Could not find tt_um_brisq.WTF localparam")
    return parse_sv_int_literal(match.group(1)) & 0x7FFFFFFF

def bits_to_float(value):
    """Convert a 32-bit IEEE-754 value to a Python float."""
    return struct.unpack(">f", struct.pack(">I", value & 0xFFFFFFFF))[0]

def float_to_bits(value):
    """Round a Python float to binary32 and return its bits."""
    return struct.unpack(">I", struct.pack(">f", value))[0]

def flush_subnormal_bits(value):
    exponent = (value >> 23) & 0xFF
    mantissa = value & 0x7FFFFF
    if exponent == 0 and mantissa != 0:
        return value & 0x80000000
    return value

def f32(value):
    return bits_to_float(flush_subnormal_bits(float_to_bits(value)))

def is_nan_bits(value):
    return ((value >> 23) & 0xFF) == 0xFF and (value & 0x7FFFFF) != 0

def format_float(value):
    if math.isnan(value):
        return "nan"
    if math.isinf(value):
        return "+inf" if value > 0.0 else "-inf"
    return f"{value:.8e}"

def result_detail(value, result, expected):
    sign = (value >> 31) & 0x1
    exponent = (value >> 23) & 0xFF
    input_float = bits_to_float(value)
    result_float = bits_to_float(result)
    expected_float = bits_to_float(expected)

    if sign == 0 and 0 < exponent < 0xFF:
        true_float = 1.0 / math.sqrt(input_float)
        percent_error = abs(result_float - true_float) / true_float * 100.0
        return (
            f"IN_FLOAT {format_float(input_float)}, "
            f"OUT_FLOAT {format_float(result_float)}, "
            f"REF_FLOAT {format_float(expected_float)}, "
            f"TRUE_FLOAT {format_float(true_float)}, "
            f"ERR {percent_error:.6f}%"
        )

    return (
        f"IN_FLOAT {format_float(input_float)}, "
        f"OUT_FLOAT {format_float(result_float)}, "
        f"REF_FLOAT {format_float(expected_float)}, "
        "TRUE_FLOAT n/a, ERR n/a"
    )

def half_by_exponent(value):
    magnitude = value & 0x7FFFFFFF
    exponent = (magnitude >> 23) & 0xFF
    return (((exponent - 1) & 0xFF) << 23) | (magnitude & 0x7FFFFF)

def approx_mul_bits(a, b):
    exp_a = (a >> 23) & 0xFF
    exp_b = (b >> 23) & 0xFF
    frac_a = (a >> (23 - MUL_FRAC_BITS)) & ((1 << MUL_FRAC_BITS) - 1)
    frac_b = (b >> (23 - MUL_FRAC_BITS)) & ((1 << MUL_FRAC_BITS) - 1)

    sig_a = (1 << MUL_FRAC_BITS) | frac_a
    sig_b = (1 << MUL_FRAC_BITS) | frac_b
    product = sig_a * sig_b
    product_msb = (product >> ((2 * MUL_FRAC_BITS) + 1)) & 0x1
    exp_norm = (exp_a + exp_b + product_msb - 127) & 0xFF

    frac_width = (2 * MUL_FRAC_BITS) + 1 if product_msb else (2 * MUL_FRAC_BITS)
    frac_bits = product & ((1 << frac_width) - 1)
    if frac_width >= 23:
        frac_norm = (frac_bits >> (frac_width - 23)) & 0x7FFFFF
    else:
        frac_norm = (frac_bits << (23 - frac_width)) & 0x7FFFFF

    return (exp_norm << 23) | frac_norm

def approx_sub_bits(b):
    sub_width = MUL_FRAC_BITS + 4
    exp_b = (b >> 23) & 0xFF
    frac_b_hi = (b >> (23 - MUL_FRAC_BITS)) & ((1 << MUL_FRAC_BITS) - 1)
    sig_1p5 = 0b11 << (sub_width - 2)
    sig_b = (1 << (sub_width - 1)) | (frac_b_hi << 3)

    if exp_b >= 127:
        shifted = sig_b
    elif exp_b == 126:
        shifted = sig_b >> 1
    elif exp_b == 125:
        shifted = sig_b >> 2
    else:
        shifted = 0

    diff = (sig_1p5 - shifted) & ((1 << sub_width) - 1)
    diff_msb = (diff >> (sub_width - 1)) & 0x1
    frac_mask = (1 << MUL_FRAC_BITS) - 1
    frac_hi = ((diff >> 3) & frac_mask) if diff_msb else ((diff >> 2) & frac_mask)
    exp_out = 127 if diff_msb else 126
    return (exp_out << 23) | (frac_hi << (23 - MUL_FRAC_BITS))

def fast_isqrt_reference(value, seed_magic):
    """Reference for the area-minimized one-iteration datapath."""
    sign = (value >> 31) & 0x1
    exponent = (value >> 23) & 0xFF
    mantissa = value & 0x7FFFFF

    if exponent == 0:
        return 0x7F800000
    if sign:
        return 0x7FC00000
    if exponent == 0xFF:
        return 0x7FC00000 if mantissa else 0x00000000

    magnitude = value & 0x7FFFFFFF
    seed_bits = (seed_magic - (magnitude >> 1)) & 0x7FFFFFFF
    x_half = half_by_exponent(value)

    sqr = approx_mul_bits(seed_bits, seed_bits)
    mul = approx_mul_bits(sqr, x_half)
    sub = approx_sub_bits(mul)
    return approx_mul_bits(seed_bits, sub)

def parse_vectors(filepath):
    """Read one input hex value per line from float_vectors.txt."""
    vectors = []
    with open(filepath, 'r') as f:
        for line in f:
            line = line.split('#')[0].strip()
            if not line:
                continue
            parts = line.split()
            if parts:
                vectors.append(int(parts[0], 16))
    return vectors

async def transact(dut, value):
    dut.uio_in.value = 1
    for shift in (24, 16, 8, 0):
        dut.ui_in.value = (value >> shift) & 0xFF
        await RisingEdge(dut.clk)

    dut.ui_in.value = 0
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 4)

    result = 0
    for index in range(4):
        if index != 0:
            await RisingEdge(dut.clk)
        await Timer(SAMPLE_DELAY_NS, unit="ns")
        status = int(dut.uio_out.value) & UIO_STATUS_MASK
        assert (int(dut.uio_oe.value) & UIO_STATUS_MASK) == UIO_STATUS_MASK
        assert status & UIO_OUTPUT_ACTIVE
        if index == 3:
            assert status & UIO_OUTPUT_DONE
        else:
            assert not (status & UIO_OUTPUT_DONE)
        result = (result << 8) | int(dut.uo_out.value)

    await RisingEdge(dut.clk)
    await Timer(SAMPLE_DELAY_NS, unit="ns")
    assert (int(dut.uio_out.value) & UIO_STATUS_MASK) == 0
    return result

@cocotb.test()
async def test_fast_isqrt(dut):
    """Test the IEEE-754 Fast Inverse Square Root Accelerator via SerDes"""
    
    # 1. Start a 100MHz clock
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    
    # 2. Initialize inputs & Reset
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)
    
    # 3. Load vectors
    vector_file = os.path.join(os.path.dirname(__file__), "float_vectors.txt")
    vectors = parse_vectors(vector_file)
    seed_magic = wtf_constant(dut)
    dut._log.info(f"Loaded {len(vectors)} test vectors.")
    dut._log.info(f"Using WTF seed constant 0x{seed_magic:08x}.")

    for value in vectors:
        expected = fast_isqrt_reference(value, seed_magic)
        result = await transact(dut, value)

        dut._log.info(
            f"IN 0x{value:08x} -> OUT 0x{result:08x}, "
            f"REF 0x{expected:08x}, {result_detail(value, result, expected)}"
        )
        if is_nan_bits(expected):
            assert is_nan_bits(result), f"Expected NaN, got 0x{result:08x}"
        elif expected in (0x00000000, 0x7F800000):
            assert result == expected, f"Got 0x{result:08x}, expected 0x{expected:08x}"
        else:
            mask = 0xFFFFF000
            assert (result & mask) == (expected & mask), (
                f"Datapath mismatch: got 0x{result:08x}, expected near 0x{expected:08x}"
            )

            sign = (value >> 31) & 0x1
            exponent = (value >> 23) & 0xFF
            if sign == 0 and 1 < exponent < 254:
                x = bits_to_float(value)
                got = bits_to_float(result)
                target = 1.0 / math.sqrt(x)
                rel_err = abs(got - target) / target
                assert rel_err < 0.005, f"Relative error {rel_err:.6f} is too large"

    dut._log.info("All vectors passed Fast ISQRT processing!")
