module fp32_mul #(
    parameter PRECISION_BITS = 8
) (
    input  logic [30:0] a,
    input  logic [30:0] b,
    output logic [30:0] result
);
    localparam PRODUCT_MSB = ((PRECISION_BITS + 1) * 2) - 1;
    localparam HI_FRAC_WIDTH = (PRECISION_BITS * 2) + 1;
    localparam LO_FRAC_WIDTH = PRECISION_BITS * 2;

    logic [7:0]  exp_a;
    logic [7:0]  exp_b;
    logic [PRECISION_BITS-1:0] frac_a_hi;
    logic [PRECISION_BITS-1:0] frac_b_hi;
    logic [PRECISION_BITS:0] sig_a;
    logic [PRECISION_BITS:0] sig_b;
    logic [PRODUCT_MSB:0] product_full;
    logic [8:0]  exp_sum;
    logic [8:0]  exp_norm;
    logic [22:0] frac_norm_hi;
    logic [22:0] frac_norm_lo;
    logic [22:0] frac_norm;

    assign exp_a  = a[30:23];
    assign exp_b  = b[30:23];
    assign frac_a_hi = a[22 -: PRECISION_BITS];
    assign frac_b_hi = b[22 -: PRECISION_BITS];

    assign sig_a = {1'b1, frac_a_hi};
    assign sig_b = {1'b1, frac_b_hi};
    assign product_full = sig_a * sig_b;

    assign exp_sum = {1'b0, exp_a} + {1'b0, exp_b} +
                     {8'd0, product_full[PRODUCT_MSB]};
    assign exp_norm = exp_sum - 9'd127;

    generate
        if (HI_FRAC_WIDTH >= 23) begin : gen_hi_truncate
            assign frac_norm_hi = product_full[PRODUCT_MSB-1 -: 23];
        end else begin : gen_hi_pad
            assign frac_norm_hi = {product_full[PRODUCT_MSB-1:0],
                                   {(23-HI_FRAC_WIDTH){1'b0}}};
        end

        if (LO_FRAC_WIDTH >= 23) begin : gen_lo_truncate
            assign frac_norm_lo = product_full[PRODUCT_MSB-2 -: 23];
        end else begin : gen_lo_pad
            assign frac_norm_lo = {product_full[PRODUCT_MSB-2:0],
                                   {(23-LO_FRAC_WIDTH){1'b0}}};
        end
    endgenerate

    assign frac_norm = product_full[PRODUCT_MSB] ? frac_norm_hi :
                                                   frac_norm_lo;

    assign result = {exp_norm[7:0], frac_norm};
endmodule
