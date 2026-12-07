# Tasks

## 1. Fix
- [x] 1.1 Measure each written audio stream by decoding it (`decoded_length`) and compare its end in `verify_sync`
- [x] 1.2 Take the stream's start offset out of the decoder's reported end time
- [x] 1.3 Verify on the two failing real files (`10 minute AB Chisel.mkv`, `10_CG_WEIGHTED ABS.mkv`) and the full test run (the late-start e2e test caught the offset mistake)
