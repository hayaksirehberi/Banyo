# Changelog

All notable changes to Banyo are documented here.

## [2.0.0] — 2026-08-09

The engine no longer approximates film with a tone curve: it runs the measured
characteristic curves and the measured spectral response of each stock. Every
number in the shader's table block is a fit to a manufacturer datasheet, emitted
by the fitting pipeline — the tables are not hand-editable any more. Every
number quoted below is a measurement, not an estimate.

### Added
- **Measured H&D core.** Per-stock characteristic curves fitted from the
  datasheets, replacing the Naka–Rushton
  approximation. Worst per-channel fit RMSE across all 17 stocks: **0.0145 D**
  (limit 0.02 D).
- **Measured colour reproduction.** `[S]` (scene → layer exposure) and `[T]`
  (layer density → printing/viewing density) derived from each sheet's own
  spectral-sensitivity and spectral-dye-density charts through ISO 5-3 Status
  A/M tables taken from the standard itself (`iso53.py`). **[S] measured for
  all 14 colour stocks; [T] for 12.**
- **Measured print paper.** Kodak Endura's published characteristic curve
  (E-4021) replaces the last invented constants: paper Dmax 2.20 → **2.583**,
  steepest slope 1.27 → **3.084**, `PRINT_GAMMA_BASE` 1.90 → **1.00**.
  Fit RMSE 0.0042 D.
- **Printer channel-gamma balance.** An ECN-2 negative is not gamma-matched on
  its own; printing it on single-gamma paper turned skin tone with exposure
  (Vision3 500T: 55° of hue over ±3 stops). Balanced from the stock's own
  measured channel gammas → **28°**, neutral ramp drift 8.0 → **0.5**/255.
- **DIR coupling** placed on the patent literature (US 8,654,192): fixed
  mid-grey anchor, row-sum-zero diffusion matrix. The previous matrix had no
  traceable source.
- **Golden grid**: **816 cells**, DCTL compiled from its
  real source through a C shim and compared against the NumPy reference at
  **3.0e-6**.
- **Behaviour harness**: a second, separate test that asks
  whether each control does what its **name** says, over 17 stocks and the full
  slider range — 1955 measured claims covering monotonicity, effect zone, neutral
  preservation, hue preservation, no-op at the identity value, direction,
  authority (does the whole travel do anything visible), operator fidelity and
  combo-box distinctness. Golden protects *parity*; this protects *meaning*.
  Three shipped control bugs had already walked past a perfect golden, because
  the shader and the reference engine were making the **same** mistake. Run
  against the code as it stood before this entry, the harness fails **70** of its
  1573 scored claims in the shipped Rec.709 setting and **81** on the
  colour-managed path; after the fixes below, **3** and **9** — and every one of
  those nine already failed beforehand, on transparency stocks and mostly only
  above +2 stops, which a display-referred signal cannot reach. The panel it
  tests is parsed out of `DEFINE_UI_PARAMS`, not copied, so the harness cannot
  drift away from the shipped defaults.

### Changed
- **Print Strength now defaults to 1.0** (was 0.8), so a fresh node renders the
  full paper print and the full Print Look rather than 80% of each. On a real
  frame that is **9.1/255 mean** across the 17 stocks, about 5.7/255 brighter.
  Everything downstream of the look picks up more of its per-channel character:
  the behaviour harness records the highlight controls' hue moving 5.1° → 5.9°
  (Velvia) and Neutral Balance at its **0.0** extreme — the deliberately
  unbalanced "raw stock cast" — folding the neutral ramp back by 0.65–1.23/255
  on eight negative stocks, where the look's additive luma-masked tint outruns a
  suppressed blue channel. Nothing else changed direction or zone; in the
  shipped Rec.709 setting the harness reports **fewer** failures than at 0.8
  (14 against 20), because the two fixes below outweigh it.
- **Print Shadow Falloff** default and lower bound are now both **0.25** (were
  0.15 and 0.01) — see the tone-order fix below for why the bottom of the old
  range had to go. Preserve is off by default, so this does not touch the
  shipped rendering.

### Fixed
- **Print Shadow Preserve jumped at its identity value.** Its mask ran from
  `preserve` **upwards**, so nudging the slider off 0 instantly bypassed the
  print for everything below `falloff` — 79% bypass at luma 0.05, a 1.19/255
  jump on all 17 stocks. The transition now ends **at** the preserve point, so 0
  is an exact no-op and the slider's value means what the manual already said it
  did: the luma below which the print stage is bypassed.
- **Contrast Pivot was not a pivot.** It was a printer-exposure offset: at the
  *default* contrast, moving it from 0.25 to 0.75 changed the picture by
  **167.7/255** on every stock — and in opposite directions depending on the
  stock, darkening negatives while brightening transparencies (±164/255 on the
  same slider). It is a true pivot now, on both branches: at the default
  contrast its entire travel is worth **0.0001/255**, and what it does move is
  which tone stays fixed while Contrast fans the rest out (0.3 → about −2.3
  stops, 0.5 → mid grey, 0.7 → the highlights).
- **Highlight Bleach ran backwards on transparencies.** Raising it lightened a
  print (+13.9/255) but *darkened* a slide (−5.4/255), and its whole travel was
  worth 1.3/255 on Ektachrome, because the slide branch pulled a ceiling knee
  instead of removing dye. All 17 stocks now use the same operator and move
  together: −24/255 at 0.0, +14/255 at 2.0, peaking 1.2–2.0 stops above mid grey
  with mid grey inside 0.25/255. The fixed slide ceiling that remains is exactly
  what the old default produced, so the shipped rendering is unchanged.
- **Highlight Bleach rotated hue** by up to **8.6°** (p99, 11 stocks) because it
  gated each dye layer separately. It reads the pixel's luma now and gives the
  same density change to all three layers — the rule Highlight Recovery was
  already fixed to follow. A uniform gain cannot move hue.
- **Print Shadow Preserve changed the picture with Print Look = None**, i.e.
  while the thing it preserves against was switched off. A hidden line raised
  Chroma Rolloff globally in proportion to it, desaturating the whole frame by
  **4.9–9.8/255** on 14 of 17 stocks. Removed; the control is now exactly
  0.0000/255 when there is no print look, and the transition band shows no
  colour break without it.
- **Print Shadow Falloff inverted the tone order** at the narrow end of its
  range: a mask edge that steep dropped the neutral ramp back by **21.7/255** at
  0.01 and was still folding 0.8/255 at 0.20. Scanned over 408 ramps (17 stocks
  × 6 looks × 4 preserve settings) at the shipped print strength; the first
  width with zero violations is **0.25**, and that is where the range and the
  default now start.
- **Shadow Detail was inert.** Its entire travel was worth **0.87–1.38/255** —
  below one code value on every stock — because `FLARE_SCALE` was an unsourced
  0.0025. It is now the measured median exposure at which the stocks' own H&D
  curves clear their toe (0.0216, 3.0% of diffuse white), followed by a
  re-metering so the flare cannot lift mid grey: authority **6.8–14.1/255**,
  mid grey **exactly 0.00/255** on all 17 stocks, effect centred −1.5 to −1.9
  stops. Default 0.4 → 0.0, since the old default was indistinguishable from
  off; the shipped rendering moves by 0.25/255 on average (worst 0.95).
- Dead code, none of it reachable: `shadow_lift_v`, `STOCK_N`, `lin_to_cineon`
  (there is no Cineon *output* option), `rec709_g24_to_lin` (inlined by
  `encode_output`), and `contrast_pivot_p` — a pivot-capable contrast helper
  that sat unused the whole time Contrast Pivot was a printer-exposure offset.
  Same class as `inW` and `BURN_LO`. The shader is 890 lines.
- Documentation that described code which no longer exists: the manual explained
  Highlight Recovery as gated printer exposure opening on the paper shoulder at
  0.421 → 0.650 linear, but neither number appears anywhere in the shader — that
  gate was replaced by the density bump. The shader itself referred to a constant
  called `REC_GAIN` that does not exist, and the reference engine's slider map
  still called Contrast Pivot a printer-exposure offset.
- **Highlight Recovery and Chroma Rolloff had no visible effect.** Two separate
  causes, both measured. Their gates sat outside the range real pictures
  occupy — Highlight Recovery reached full strength only at paper white, which
  the measured paper never reaches — so the ranges were re-derived from the
  paper's own shoulder and from the chroma distribution of real frames. And in
  a colour-managed project the shader was being fed log data while set to
  Rec.709, which collapses the entire highlight range below the gate: measured
  effect exactly **0.00**/255, restored to 13.4/255 by setting the input
  transform correctly. See "If your project is DaVinci YRGB Color Managed" in
  the README.
- **Degenerate H&D fits.** Both curve models end in a softplus limiter, which
  never fully switches off: left unbounded it trades against Dmin/Dmax and the
  fit lands in a valley where the curve is right and the parameters are not.
  Ektar 100's green Dmin read 1.095 against a measured 0.638 base, breaking the
  C-41 mask ordering. The limiter is now bounded by what it does to the far
  asymptote (0.005 D). Ektar's D-min cross-check **0.478 → 0.0385 D**, worst
  RMSE across all stocks 0.0178 → 0.0145 D, Provia's neutral ramp 3.0 → 1.0/255.
- Reversal fits always try the two-bend form now (it contains the one-bend form
  exactly), instead of only when the simpler fit missed the limit: Ektachrome
  0.0081 → **0.0031** D, Provia 0.0156 → **0.0071** D.
- Where a sheet stops before its curve flattens, Dmin is not measured but
  extrapolated, and the optimiser picked a different corner of the flat valley
  for each layer — Kodachrome 64 spread 0.193 D across one coating. Such layers
  are now tied to one Dmin, a regularity taken from the stocks whose floors the
  sheets do print (Velvia spreads 0.000 D, Provia 0.003 D), and flagged in
  `fits.json`.
- Velvia 50's green layer trace was cut before its falloff, and tail
  extrapolation had stretched the layer to 750 nm (centre 582 nm / width 51 nm →
  549/25). Skin hue 70.4° → 53.6°. `fill_tails` now guards against this class.
- **Highlight Recovery tinted coloured highlights.** The burn was gated on each
  dye layer's own value, so whichever layer sat nearest paper white got burned
  hardest and the hue went with it — measured worst-case hue shift 47.5°. A burn
  card adds light to the whole area, not to one layer: the gate now reads the
  pixel's luma and all three layers get the same extra exposure. Worst-case shift
  22.3°, and what remains is the clipped colour coming back, which is the point
  of the control. Neutral highlights stay neutral within 1.8/255; 18% grey is
  untouched. Same fix on the transparency path.
- **Highlight Recovery folded the tone order.** Beyond the hue problem, gating a
  0.6 dex exposure offset on the resulting print value is a feedback loop, and a
  gated offset cannot ramp in over a window narrower than itself and keep the
  ordering. Measured on Portra 400 at full strength, +1.75 stops printed *darker*
  than +1.00 — 90 against 172 / 255 — which reads as the highlights being cut off
  and dragged toward black. The amount is now a bump in print density: zero at
  paper white, peaking at 0.18 dex just above it, back to nothing before mid
  grey. Its steepest negative slope is bounded analytically, so the tone order
  cannot invert. Verified over 510 ramps (17 stocks × 5 recovery × 6 bleach
  settings): **zero monotonicity violations**, mid grey moves 0.21/255, peak
  effect lands at +1.95 stops. On a real frame the control is worth 23–25/255
  and the 99th-percentile hue shift on saturated pixels is 2.7–3.4°.
- **Highlight Bleach behaved like a gain.** It scaled the paper's Dmax, and with
  this paper's soft limiter that leaked across the whole curve: measured on a
  neutral ramp it moved mid grey by 36/255 and the deep shadow by 15/255, its
  weakest point being the highlights it is named after. It now removes dye from
  the print — a bounded multiplier on the density above the paper base, driven by
  the same bump the burn uses, so it too cannot fold. 1.0 remains exactly
  neutral, so no existing look moves.
- Removed a dead `inW` variable from `transform()`, left over from the
  Highlight Recovery rework.

### Removed
- **Filmic Log Mapping (checkbox).** It put the signal into a Cineon-distributed
  working space ahead of a Naka–Rushton response curve. That curve is gone, and a
  measured characteristic curve is defined against log exposure by construction,
  so there is no working space left to choose and no meaningful "off". If you
  used OFF as a harder-contrast look, **Contrast** above its 0.80 default is the
  control that stage was standing in for.

### Changed
- **Fuji PRO 400H now has a measured `[S]`.** Its sheet prints every axis label
  as vector outline (nothing reaches the text layer), so both charts are
  calibrated from their own gridlines, and it plots a fourth, dashed
  cyan-sensitive interlayer alongside the three records. The dash pattern is the
  sheet's own distinction, so the extractor follows it. The interlayer is
  excluded from `[S]`: its coupling into the green record is not published.
- `[T]` stays identity for **Superia 400** and **PRO 400H**. Neither sheet
  publishes isolated dye curves, and no borrowed dye basis reaches their
  midscale neutral (best residual 0.033 D and 0.056 D against a 0.02 D limit,
  where the Kodak stills reach 0.012 D). Not fabricated.
- Kodachrome 64's colour shift with exposure is **not** a defect: its printed
  curves diverge by 25% in slope (R −2.744 / G −2.508 / B −2.197 D/logE) with no
  offset note on the sheet. The engine reproduces the sheet to within 0.0226 D.

### Known limitations
- Grain is not modelled — a DCTL has no frame clock and cannot convolve
  neighbouring pixels. It is the main remaining separator between the three B&W
  stocks, which are mathematically identical on neutral content.
- Portra 400 and Ektar 100 stay close (1.9/255 on a saturated frame) because the
  published data does not separate them: sensitivities agree within 0.03, dye
  sets are the same family, H&D gammas within 0.04.
- The print-look stage is the one path the golden grid does not cover; the NumPy
  reference has no equivalent to compare against.

## [1.5.2] — 2026-07-12

Print Shadow Preserve refinements, from Koray Civan's feedback.

### Fixed
- **Print Shadow Preserve no longer shows a hard transition edge.** The preserve
  mask now uses a quintic **smootherstep** (C2-continuous — first and second
  derivative vanish at the edges) instead of the cubic smoothstep, removing the
  visible boundary "line" where the split-tone print faded in. Applied on both
  the color and B&W paths.
- **Colors breaking in the preserve transition band are eased.** When Print
  Shadow Preserve is active, the chroma roll-off is automatically strengthened
  (`chroma + preserve × 0.6`), pulling back the over-saturated split-tone pixels
  that were clipping at the fade edge.
- Default **Print Shadow Falloff** raised 0.10 → 0.15 for a smoother edge out of
  the box.

These changes only engage when Print Shadow Preserve > 0, so the default look and
the golden grid are unchanged.

## [1.5.1] — 2026-07-11

### Fixed
- **v1.4.0 contrast regression: display-referred inputs are now scene-referred
  via the BT.2087 inverse OOTF.** The film model expects scene-linear light and
  applies the scene→display contrast (OOTF) itself; v1.4.0's pure 2.4 decode
  fed it *display-linear*, applying the OOTF twice — shadows landed ~2× darker
  and everything looked drastically over-contrasty. Display inputs now decode
  EOTF → inverse OOTF → a fixed ×0.7213 anchor that maps 18% display luminance
  onto the model's 0.18 scene gray. For Rec.709 the chain algebraically reduces
  to the OETF inverse × 0.7213, restoring the proven v1.3 tonality (within
  ~0.008 across the range) while keeping v1.4's honest EOTF naming, correct
  sRGB ordering, sRGB output, and Exposure 0.0 default. Highlight Recovery's
  white reference follows the same anchor.
- "Rec.709 Scene (OETF)" is now documented as the camera-native scene-encoded
  option (gray at code ≈ 0.41), ≈ 0.47 stop brighter than the default on graded
  footage.

## [1.5.0] — 2026-07-11

### Added
- **Neutral Balance (printer lights), default 1.0.** In a real film chain the
  negative's overall cast is normalized by printer lights / scanner balance;
  only the crossover, fog and highlight character survive. Banyo previously
  baked the raw per-channel balance, so warm stocks (Portra especially) washed
  the whole frame yellow — neutral mid-gray came out with R−B ≈ +0.14. Since
  `naka(E, k, n)` depends only on `E/k`, per-channel `k` is exactly a
  per-channel exposure gain: Neutral Balance lerps `kR`/`kB` toward `kG`,
  which is mathematically identical to printer lights. At the default, neutral
  mid-gray stays neutral (R−B ≈ +0.03, from print/bleach), shadows show the
  print's teal, highlights stay warm — a true crossover instead of a uniform
  cast. Set to 0.0 for the old raw stock balance (e.g. CineStill's tungsten
  blue as a creative look). B&W stocks are unaffected.
- Golden grid re-recorded for the new default (meta 1.3.0).

## [1.4.0] — 2026-07-11

Color-management pass, driven by colorist feedback from Koray Civan.

### Fixed
- **Default Rec.709 decode is now display-referred (BT.1886 / pure 2.4 gamma).**
  The old default decoded with the Rec.709 *scene OETF inverse* (effective
  gamma ≈ 2.0), which put display mid-gray at ≈ 0.25 linear instead of 0.18 and
  inverted the real-world effective-gamma ordering against sRGB. The correct
  ordering now holds: Scene OETF (~2.0) < sRGB (2.2) < Display 2.4. The OETF
  decode remains available as **Rec.709 Scene (OETF)** for genuinely
  scene-encoded sources.
- **Default Exposure moved from −0.5 to 0.0.** The −0.5 EV default was silently
  compensating the OETF mid-gray shift; with the display 2.4 decode, mid-gray
  lands on the film curve's tuned point at 0.0 EV. Net result: mid-gray and
  midtones match the old default within ~1%; shadows sit where a 2.4 display
  actually shows them.

### Added
- **sRGB (Display 2.2) output gamma** — enables proper sRGB and Display P3
  (P3-D65 gamut + sRGB curve) deliverables.

### Changed
- **UI naming now follows the Resolve CST convention:** "Color Space" selects
  gamut, "Gamma" selects the transfer curve, on both input and output. The old
  input dropdown (a transfer picker labeled "Input Color Space") is renamed
  **Input Gamma**; the gamut picker is now **Input Color Space**, listed first.
- Transfer options are self-describing: "Rec.709 (Display 2.4)",
  "Rec.709 Scene (OETF)", "sRGB (Display 2.2)".
- Golden grid re-recorded for the new defaults (meta 1.2.0).

## [1.3.0] — 2026-07-03

Driven by working-colorist feedback (thanks Koray Civan).

### Added
- **Neutral bypass default:** Film Stock now includes **None — Bypass** and it is
  the default. Adding the DCTL no longer changes the image; the look starts when
  a stock is picked. Saved grades are unaffected (existing combo indices kept).
- **Output Color Space + Output Gamma** — gamut (Rec.709 / DaVinci Wide Gamut /
  P3-D65) and transfer (G2.4 / G2.6 / Linear / DaVinci Intermediate Log) are
  selected independently, Film Look Creator style. Lets Banyo live in a
  wide-gamut pipeline **before** the output transform instead of after it.
  Default Rec.709 + G2.4 is bit-exact passthrough.
- **Output White Point** — D65 (default), D60 (ACES) or DCI white, Bradford
  chromatic adaptation.
- **Input Gamut** — Rec.709, DaVinci Wide Gamut or P3-D65 primaries conversion
  (transfer decode was already there; primaries now convert too).
- **Density slider** — film dye density: saturated regions lose luminance as
  saturation rises, like dye layers thickening. Neutral at 0 (default).
- **Print Shadow Preserve / Falloff** — a luma zone (position + falloff, HDR
  palette style) that the print stage leaves untouched, so blacks set in
  correction stay black after the look. Neutral at 0 (default).

- **Highlight Recovery slider** — the stacked shoulder (Cineon log + naka +
  print contrast + bleach + soft-clip) compressed input 0.8–1.0 into ~0.06 of
  output. Recovery renormalizes the naka top end against the display-white
  reference, raises the soft-clip knee (0.82→0.97) and scales back bleach
  flattening: top-end separation doubles at 1.0. Neutral at 0 (default).
- **sRGB input** — piecewise sRGB EOTF decode for JPEG / stills / web sources
  (sRGB ≠ Rec.709 in the shadows; picking the right one matters).
- README: CST recipe for the wide-gamut output workflow (Tone Mapping None,
  OOTF off, Gamma 2.4 vs “Rec.709” pitfall).

### Notes
- All new controls default to a **bit-exact passthrough** of v1.2.0 behavior —
  the golden grid passes unchanged with defaults.
- Python reference (`tools/compare.py`) mirrors every new stage.

## [1.2.0] — 2026-07-02

### Added
- **Golden test grid** (`tools/compare.py`): 50×17×7×2 reference evaluations on
  Rec.709 input; cell-based `golden.json` and `diff-report.md`.
- **Stock parameter tables** in `Banyo.dctl` — `__CONSTANT__` arrays indexed by
  film-stock combo (replaces 17-branch `if/else`).
- `tools/dctl_array_test.dctl` — minimal compile check for constant float arrays.

### Changed
- **B&W print path** now uses the full `apply_print()` pipeline (split-tone,
  midtone saturation, highlight desat). Only **B&W × print** combinations are
  affected; color path unchanged. See `tools/golden/diff-report.md` from the
  v1.1.0 → v1.2.0 transition record.
- README: input + Filmic Log Mapping workflow table.

### Fixed
- `install-macos.command` now also finds the system-level LUT folder
  (`/Library/Application Support/...`) and falls back to `sudo` when the
  user-level folder does not exist.

## [1.1.0] — 2026-07-02

### Added
- **Log input color spaces:** DaVinci Intermediate (BMD whitepaper constants),
  ARRI LogC3 (EI 800), Sony S-Log3, ACEScct — log camera footage can now feed
  Banyo directly. Transfer-curve decode only; primaries are not converted.
- **One-click installers:** `install-windows.bat` and `install-macos.command`.
- `.gitattributes` enforcing LF for `.dctl` — line-ending safety across
  Metal (macOS), CUDA and OpenCL (Windows/Linux) backends.
- This changelog.

### Changed
- **UI parameter order reorganized** into the grading workflow: exposure/WB →
  tone → color → print → output trim → toggle → selectors. Parameter *names*
  are unchanged, so saved grades and PowerGrades are unaffected.
- **Filmic Log Mapping now defaults to ON.** The per-stock parameters are tuned
  in the log-distributed working space; with the mapping off the response curve
  reads raw linear light and renders far more contrasty. OFF is now documented
  as an advanced / creative mode.
- **Temperature / Tint gains are now luma-normalized** (Rec.709 weights):
  shifting temperature changes color balance without shifting exposure.
- README: documented output semantics (tone-mapped, display-referred) and
  Look Amount bypass-blend behaviour; clarified DWG/ACES workflow.

### Fixed
- **Deep-shadow compression** (dense "high but crushed" band on parade scopes):
  the Shadow Detail toe expansion ran *after* base fog, so it lifted the fog
  pedestal instead of widening real image differences. It now runs on the
  response output **before** fog, and the pre-curve optical flare was
  strengthened (`0.004` → `0.010` at full slider) to lift deep shadows out of
  the Naka–Rushton dead zone. Result: ~3× more separation below 10% input,
  lower black floor. Applies to both the color and B&W paths.
- README pointed to the wrong Windows LUT directory (`%APPDATA%` →
  `%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT\`).

## [1.0.0] — 2026-06-24

Initial release.

- 17 film stocks (negative characteristic via per-channel Naka–Rushton response)
- Embedded parametric print emulation: Kodak 2383 / 2393, Fuji 3513,
  Bleach Bypass, Vintage Fade, Teal & Orange
- Highlight bleach, chroma roll-off, pivoted contrast, shadow detail,
  temp/tint, lift/gamma/gain, look amount
- Inputs: Rec.709 (true EOTF), Rec.709 Gamma 2.4, Linear, Cineon Log
