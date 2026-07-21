"""mosaic_harness: Playwright render → layout extraction → assertions + SSIM.

Verification machinery for SDUI-gym tasks (rl-environments docs/08, Phase 2).
Drives any renderer that implements the mosaic instrumentation contract
(data-m-path / data-m-type / data-m-ready attributes).
"""
