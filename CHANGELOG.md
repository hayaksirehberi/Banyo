# Changelog

All notable changes to Banyo are documented here.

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
