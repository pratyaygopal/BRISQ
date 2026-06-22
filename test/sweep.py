import csv
import logging
import math
import os
import struct
import warnings

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge, Timer

SAMPLE_DELAY_NS = 2


def bits_to_float(value):
    return struct.unpack(">f", struct.pack(">I", value & 0xFFFFFFFF))[0]


def make_normal_input(index, count):
    if count <= 1:
        return 0x3F800000

    exponent = 1 + min(253, (index * 254) // count)
    mantissa = ((index * 1103515245 + 12345) >> 8) & 0x7FFFFF
    return (exponent << 23) | (mantissa & 0x7FFFFF)


def generate_inputs(count):
    values = [make_normal_input(index, count) for index in range(count)]
    if count >= 2:
        values[0] = 0x00800000
        values[-1] = 0x7F7FFFFF
    return sorted(values)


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
        result = (result << 8) | int(dut.uo_out.value)

    await RisingEdge(dut.clk)
    return result


def write_csv(rows, path):
    with open(path, "w", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=(
                "input_hex",
                "output_hex",
                "input_float",
                "accelerated_float",
                "true_float",
                "abs_error",
                "percent_error",
            ),
        )
        writer.writeheader()
        writer.writerows(rows)


def plot_rows(rows, path):
    plot_dir = os.path.dirname(path)
    mpl_config_dir = os.path.join(plot_dir, "mplconfig")
    os.makedirs(mpl_config_dir, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", mpl_config_dir)
    warnings.filterwarnings("ignore", message=".*deprecated.*")

    import matplotlib

    matplotlib.use("Agg")
    logging.getLogger("matplotlib").setLevel(logging.ERROR)
    import matplotlib.pyplot as plt

    xs = [row["input_float"] for row in rows]
    accelerated = [row["accelerated_float"] for row in rows]
    true_values = [row["true_float"] for row in rows]
    percent_error = [row["percent_error"] for row in rows]
    positive_error = [error for error in percent_error if error > 0.0]
    error_floor = (min(positive_error) * 0.1) if positive_error else 1e-12
    plotted_error = [max(error, error_floor) for error in percent_error]

    figure, axes = plt.subplots(2, 1, figsize=(11, 8), sharex=True)

    axes[0].plot(xs, true_values, label="true 1/sqrt(x)", linewidth=1.4)
    axes[0].plot(xs, accelerated, label="accelerated", linewidth=1.0, alpha=0.8)
    axes[0].set_xscale("log")
    axes[0].set_yscale("log")
    axes[0].set_ylabel("output")
    axes[0].grid(True, which="both", alpha=0.25)
    axes[0].legend()

    axes[1].plot(xs, plotted_error, color="#b3261e", linewidth=1.0)
    axes[1].set_xscale("log")
    axes[1].set_yscale("log")
    axes[1].set_xlabel("input x")
    axes[1].set_ylabel("percent error")
    axes[1].grid(True, which="both", alpha=0.25)

    figure.suptitle("BRISQ Fast Inverse Square Root Sweep")
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)


@cocotb.test()
async def test_sweep_plot(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())

    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0

    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)

    sweep_points = int(os.getenv("SWEEP_POINTS", "1024"))
    output_dir = os.getenv(
        "SWEEP_DIR", os.path.join(os.path.dirname(__file__), "sweep_results")
    )
    os.makedirs(output_dir, exist_ok=True)

    rows = []
    max_error = 0.0
    max_error_input = 0
    total_abs_error = 0.0
    total_percent_error = 0.0

    for value in generate_inputs(sweep_points):
        result = await transact(dut, value)
        input_float = bits_to_float(value)
        accelerated_float = bits_to_float(result)
        true_float = 1.0 / math.sqrt(input_float)
        abs_error = abs(accelerated_float - true_float)
        percent_error = abs_error / true_float * 100.0
        total_abs_error += abs_error
        total_percent_error += percent_error

        if percent_error > max_error:
            max_error = percent_error
            max_error_input = value

        rows.append(
            {
                "input_hex": f"0x{value:08x}",
                "output_hex": f"0x{result:08x}",
                "input_float": input_float,
                "accelerated_float": accelerated_float,
                "true_float": true_float,
                "abs_error": abs_error,
                "percent_error": percent_error,
            }
        )

    csv_path = os.path.join(output_dir, "isqrt_sweep.csv")
    plot_path = os.path.join(output_dir, "isqrt_sweep.png")
    write_csv(rows, csv_path)
    plot_rows(rows, plot_path)

    average_abs_error = total_abs_error / len(rows)
    average_percent_error = total_percent_error / len(rows)

    dut._log.info(f"Wrote sweep CSV: {csv_path}")
    dut._log.info(f"Wrote sweep plot: {plot_path}")
    dut._log.info(
        f"Average absolute error {average_abs_error:.8e}, "
        f"average percent error {average_percent_error:.6f}%"
    )
    dut._log.info(
        f"Max percent error {max_error:.6f}% at input 0x{max_error_input:08x}"
    )
