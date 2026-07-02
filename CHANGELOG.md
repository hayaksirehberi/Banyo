# Changelog

All notable changes to Banyo are documented here.

## [1.2.0] — Unreleased

### Added
- **Golden test grid** (`tools/compare.py`): 50×17×7×2 reference evaluations on
  Rec.709 input; cell-based `golden.json` and `diff-report.md`.
- **Stock parameter tables** in `Banyo.dctl` — `__CONSTANT__` arrays indexed by
  film-stock combo (replaces 17-branch `if/else`).
- **PowerGrade manifests** in `presets/` — starter look parameter sets.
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
