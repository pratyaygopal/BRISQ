module fp32_sub #(
    parameter PRECISION_BITS = 8
) (
    input  logic [30:0] b,
    output logic [30:0] result
);
    localparam SUB_MSB = PRECISION_BITS + 3;
    localparam FRAC_PAD_BITS = 23 - PRECISION_BITS;
    localparam logic [SUB_MSB:0] THREEHALFS =
        {2'b11, {(PRECISION_BITS+2){1'b0}}};

    logic [7:0]  exp_b;
    logic [PRECISION_BITS-1:0] frac_b_hi;
    logic [SUB_MSB:0] sig_b;
    logic [SUB_MSB:0] sig_b_shifted;
    logic [SUB_MSB:0] sub_diff;
    logic [PRECISION_BITS-1:0] frac_hi;

    assign exp_b = b[30:23];
    assign frac_b_hi = b[22 -: PRECISION_BITS];

    assign sig_b = {1'b1, frac_b_hi, 3'b000};
    assign sig_b_shifted = (exp_b >= 8'd127) ? sig_b :
                           (exp_b == 8'd126) ?
                           {1'b0, sig_b[SUB_MSB:1]} :
                           (exp_b == 8'd125) ?
                           {2'b00, sig_b[SUB_MSB:2]} :
                           {(SUB_MSB+1){1'b0}};

    assign sub_diff = THREEHALFS - sig_b_shifted;
    assign frac_hi = sub_diff[SUB_MSB] ?
                     sub_diff[SUB_MSB-1 -: PRECISION_BITS] :
                     sub_diff[SUB_MSB-2 -: PRECISION_BITS];

    assign result = {sub_diff[SUB_MSB] ? 8'd127 : 8'd126,
                     frac_hi, {FRAC_PAD_BITS{1'b0}}};
endmodule
