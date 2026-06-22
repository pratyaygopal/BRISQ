/*
 * Copyright (c) 2026 Pratyay Gopal
 * SPDX-License-Identifier: Apache-2.0
 * Note that PRECISION_BITS ranges from 8 to 23
 */

module tt_um_brisq #(
    parameter PRECISION_BITS = 11
) (
    input  logic [7:0] ui_in,
    output logic [7:0] uo_out,
    input  logic [7:0] uio_in,
    output logic [7:0] uio_out,
    output logic [7:0] uio_oe,
    input  logic       ena,
    input  logic       clk,
    input  logic       rst_n
);
    localparam logic [30:0] WTF = 31'h5F3759DF;

    localparam logic [3:0] ST_RX0   = 4'd0;
    localparam logic [3:0] ST_RX3   = 4'd3;
    localparam logic [3:0] ST_SUB   = 4'd6;
    localparam logic [3:0] ST_TX3   = 4'd11;
    
    localparam logic [1:0] SP_NONE = 2'd0;
    localparam logic [1:0] SP_INF  = 2'd1;
    localparam logic [1:0] SP_NAN  = 2'd2;
    localparam logic [1:0] SP_ZERO = 2'd3;

    logic [3:0]  state;
    logic [31:0] shift_in_reg;
    logic [30:0] reg_work;
    logic [30:0] seed_y0;
    logic [30:0] x_half;
    logic [30:0] fmul_in_a;
    logic [30:0] fmul_in_b;
    logic [30:0] fmul_out;
    logic [30:0] fsub_out;
    logic        exp_zero;
    logic        exp_ff;
    logic        mant_nonzero;
    logic [1:0]  special_class;
    logic [7:0]  normal_byte;
    logic [7:0]  special_byte;
    logic        output_active;
    logic        output_done;
    logic        unused;

    assign output_active = state[3];
    assign output_done = state == ST_TX3;

    assign uio_oe  = 8'hc0;
    assign uio_out = {output_active, output_done, 6'h00};

    assign exp_zero = ~|shift_in_reg[30:23];
    assign exp_ff = &shift_in_reg[30:23];
    assign mant_nonzero = |shift_in_reg[22:0];
    assign special_class = exp_zero ? SP_INF :
                           shift_in_reg[31] ? SP_NAN :
                           exp_ff ? (mant_nonzero ? SP_NAN : SP_ZERO) :
                           SP_NONE;

    assign normal_byte = (state[1:0] == 2'd0) ? {1'b0, reg_work[30:24]} :
                         (state[1:0] == 2'd1) ? reg_work[23:16] :
                         (state[1:0] == 2'd2) ? reg_work[15:8]  :
                                                reg_work[7:0];
    assign special_byte = (special_class == SP_ZERO) ? 8'h00 :
                          (state[1:0] == 2'd0) ? 8'h7f :
                          (state[1:0] == 2'd1) ?
                          {1'b1, special_class[1], 6'd0} :
                          8'h00;
    assign uo_out = !state[3] ? 8'h00 :
                    (special_class == SP_NONE) ? normal_byte :
                                                 special_byte;

    assign seed_y0 = WTF - {1'b0, shift_in_reg[30:1]};
    assign x_half = {shift_in_reg[30:23] - 8'd1, shift_in_reg[22:0]};

    assign fmul_in_a = (state[0] && !state[1]) ? reg_work : seed_y0;
    assign fmul_in_b = !state[0] ? seed_y0 :
                       !state[1] ? x_half :
                       reg_work;

    fp32_mul #(
        .PRECISION_BITS(PRECISION_BITS)
    ) fmul_inst (
        .a(fmul_in_a),
        .b(fmul_in_b),
        .result(fmul_out)
    );

    fp32_sub #(
        .PRECISION_BITS(PRECISION_BITS)
    ) fsub_inst (
        .b(reg_work),
        .result(fsub_out)
    );

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= ST_RX0;
        end else begin
            state <= (state <= ST_RX3) ? 
                    (uio_in[0] ? state + 4'd1 : state) :
                    (state == ST_TX3) ? ST_RX0 : state + 4'd1;
        end
    end

    always_ff @(posedge clk) begin
        if ((state <= ST_RX3) && uio_in[0]) begin
            shift_in_reg <= {shift_in_reg[23:0], ui_in};
        end
    end


    always_ff @(posedge clk) begin
        if (state[3:2] == 2'b01) begin
            reg_work <= (state == ST_SUB) ? fsub_out : fmul_out;
        end
    end

    assign unused = ena ^ (^uio_in[5:1]);

endmodule
