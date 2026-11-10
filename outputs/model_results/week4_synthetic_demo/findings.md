# Synthetic demonstration only

These invented rates test software behavior. They are not Statistics Canada data, capstone findings or evidence of real predictive value.

All four candidates use matched region-held-out samples. Ridge selection uses inner region-held-out training folds. The candidate encoding is reference coding with training-only scaling and unknown categories represented by the reference code. The current adopted configuration is documented separately; exact reproduction of the unrecovered proposal implementation is not claimed.

Range flags use a numerical boundary band of 1e-10 percentage points; near-boundary predictions are identified separately and all raw predictions and errors are preserved without clipping.

These synthetic files remain distinct from the accepted-development analysis. The separate accepted-input validator never fits a model; the development runner requires the explicit adopted configuration and all seven checked inputs. No 2026 files were read.
