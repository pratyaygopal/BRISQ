# Makefile
# See https://docs.cocotb.org/en/stable/quickstart.html for more info

# defaults
SIM ?= icarus
FST ?= -fst # Use more efficient FST format
TOPLEVEL_LANG ?= verilog
SRC_DIR = $(PWD)/../src
GATE_NETLIST = $(PWD)/gate_level_netlist.v
GATES ?= $(if $(wildcard $(GATE_NETLIST)),yes,no)
PROJECT_SOURCES = top.sv fp32_mul.sv fp32_sub.sv

ifneq ($(GATES),yes)

# RTL simulation:
SIM_BUILD				= sim_build/rtl
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))

else

# Gate level simulation:
SIM_BUILD				= sim_build/gl
COMPILE_ARGS    += -DGL_TEST
COMPILE_ARGS    += -DFUNCTIONAL
COMPILE_ARGS    += -DUSE_POWER_PINS
COMPILE_ARGS    += -DSIM
COMPILE_ARGS    += -DUNIT_DELAY=\#1
VERILOG_SOURCES += $(PDK_ROOT)/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/verilog/primitives.v
VERILOG_SOURCES += $(PDK_ROOT)/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/verilog/gf180mcu_fd_sc_mcu7t5v0.v

# this gets copied in by the GDS action workflow
VERILOG_SOURCES += $(GATE_NETLIST)

endif

# Allow sharing configuration between design and testbench via `include`:
COMPILE_ARGS 		+= -I$(SRC_DIR)
COMPILE_ARGS 		+= -g2012

# Include the testbench sources:
VERILOG_SOURCES += $(PWD)/tb.sv
TOPLEVEL = tb

# List test modules to run, separated by commas and without the .py suffix:
COCOTB_TEST_MODULES = test

.DEFAULT_GOAL := sim

SWEEP_POINTS ?= 2048
SWEEP_DIR ?= $(PWD)/sweep_results

.PHONY: sweep
sweep:
	rm -f results.xml
	$(MAKE) COCOTB_TEST_MODULES=sweep SWEEP_POINTS=$(SWEEP_POINTS) SWEEP_DIR=$(SWEEP_DIR) results.xml

# include cocotb's make rules to take care of the simulator setup
include $(shell python3 -m cocotb_tools.config --makefiles)/Makefile.sim
