<p align="center">
  <img src="assets/banner.svg" alt="Banyo — Film Emulation for DaVinci Resolve" width="100%">
</p>

# 🛁 Banyo — Film Emulation for DaVinci Resolve

**Develop your footage.** A single-node, fully procedural analog **film emulation
DCTL** for DaVinci Resolve. No baked LUTs — every stage is computed in real time
from scene-linear light, so the look stays grade-able, controllable, and resolution
independent.

> *Banyo* is Turkish for the chemical **bath** in which film is developed — the place
> where a latent image becomes a picture. That's exactly what this DCTL does to your
> digital footage.

---

## Table of Contents
- [What it is](#what-it-is)
- [Design philosophy](#design-philosophy)
- [Pipeline architecture](#pipeline-architecture)
- [Color science, stage by stage](#color-science-stage-by-stage)
- [The per-stock model](#the-per-stock-model)
- [Embedded print emulation](#embedded-print-emulation)
- [Parameter reference](#parameter-reference)
- [Installation](#installation)
- [Recommended workflow](#recommended-workflow)
- [Color management notes](#color-management-notes)
- [Limitations & honesty](#limitations--honesty)
- [License](#license)

---

## What it is

Banyo is one `.dctl` file. Drop it in Resolve's LUT folder, apply it as a DCTL effect
on a node, and pick a film stock. Internally it implements a two-stage analog chain —
**negative emulation** (per-stock characteristic response) followed by an optional
**print emulation** (Kodak 2383, Fuji 3513, and creative variants) — plus a small set
of grading trims (exposure, white balance, contrast with movable pivot, shadow detail,
saturation, highlight bleach, gamut roll-off, and a final lift/gamma/gain).

It is **procedural**: there are no 3D LUTs, no lookup textures, no external
dependencies. Everything is closed-form math evaluated per pixel, which means:

- The look reacts correctly to exposure and white balance instead of breaking.
- Highlights roll off smoothly rather than hard-clipping.
- It is resolution- and bit-depth-independent.
- It is fully inspectable and hackable (it's ~270 lines of readable DCTL).

## Design philosophy

Real film does not apply a uniform "warm/cool" tint. Its defining behaviours are:

1. **Per-channel characteristic curves.** Each emulsion layer (R/G/B) has its own
   density-vs-log-exposure curve. Because the slopes differ, the color balance
   **changes across the tonal range** — shadows lean one way, highlights another.
   This *exposure-dependent crossover* is the single biggest "tell" of film and is
   impossible to reproduce with a flat tint.
2. **Soft shoulders.** Highlights compress gently and **desaturate toward paper
   white** instead of clipping to neon.
3. **A gentle toe with base fog.** Blacks are dense but not zero, and the toe holds
   shadow separation rather than crushing it.
4. **A print stage.** The cinematic "film print" character (contrast, teal shadows,
   warm highlights, controlled saturation) is a *second* photochemical process layered
   on top of the negative — not part of the negative itself.

Banyo models each of these explicitly rather than approximating them with a curve plus
a color wheel.

## Pipeline architecture

<p align="center">
  <img src="assets/pipeline.svg" alt="Banyo processing pipeline" width="620">
</p>

Pixels flow top-to-bottom. Stages in *italics* are user-defaulted to neutral/off.

```
 input pixel (display-encoded)
        │
   1.  Input transform        → scene-linear   (Rec.709 Display 2.4 / Scene OETF / sRGB / Linear / Cineon / DaVinci Int. / LogC3 / S-Log3 / ACEScct)
   2.  Exposure               → ×2^EV          (linear)
   3.  Temperature / Tint     → RGB gains      (linear, camera-WB style)
   4.  Filmic Log Mapping     → Cineon-distributed working space (default ON)
   5.  Shadow-detail flare    → small toe lift before the response curve
        │
   6.  Negative response      → per-channel Naka–Rushton  (the characteristic curve)
   7.  Shadow detail (expand) → luma-masked toe expansion, pre-fog
   8.  Base fog               → per-channel black lift / tint
   9.  Contrast (pivoted)     → S-curve about a movable pivot
  10.  Saturation             → luma-preserving, per-stock base × user
  11.  Highlight bleach       → desaturate + lift highlights toward warm white
        │
  12.  Print emulation        → contrast / midtone sat / split-tone / highlight desat (default: Kodak 2383)
  13.  Chroma roll-off*       → gamut-safe compression of the most saturated pixels
  14.  Lift / Gamma / Gain    → final master trim
  15.  Soft-clip shoulder     → per-channel highlight knee → clamp [0,1]
  16.  Look Amount            → blend with the original pixel
        │
   output pixel (display-encoded, Rec.709)
```

Black-and-white stocks follow the same chain, but the response curve is fed a single
channel-mixed luminance, and the color-only stages (tint, chroma roll-off) collapse to
their luminance equivalents.

## Color science, stage by stage

### 1. Input transform → scene-linear
The film math expects **scene-linear** light where mid-gray ≈ 0.18. The selected input
gamma is linearized accordingly:

The film model is **scene-referred**: the response curve itself performs the
scene→display mapping (the OOTF). Display-referred inputs must therefore be
converted *back* to scene light first — feeding the model display-linear would
apply the OOTF twice and crush the image into excessive contrast.

- **Rec.709 (Display 2.4)** — the default — treats the input as a graded,
  display-referred Rec.709 image: BT.1886 EOTF (2.4) to display-linear, then
  the **BT.2087 inverse OOTF** to scene-linear (the two steps algebraically
  reduce to the Rec.709 OETF inverse), plus a fixed anchor (×0.721) that maps
  18% display luminance onto the model's 0.18 scene mid-gray.
- **Rec.709 Scene (OETF)** — the raw OETF inverse with no OOTF or anchor: for
  camera-native scene-encoded video (gray card at code ≈ 0.41). On graded
  display-referred footage it simply renders ≈ 0.47 stop brighter than the
  default.
- **sRGB (Display 2.2)** — sRGB piecewise EOTF to display-linear, then the same
  inverse OOTF + anchor. At the EOTF stage the real-world ordering holds:
  sRGB (2.2) < Rec.709 (2.4).
- **Cineon Log** uses the standard Kodak transfer (gamma 0.6, ref-black 95,
  ref-white 685).
- **DaVinci Intermediate** uses the official BMD whitepaper constants — the natural
  choice inside a DaVinci Wide Gamut pipeline.
- **ARRI LogC3 (EI 800)**, **Sony S-Log3** and **ACEScct** use each vendor's published
  transfer function, so log camera footage can feed Banyo directly.

> **Note on gamut:** the log options decode the *transfer curve* only — primaries are
> not converted. Since the per-stock model is a creative per-channel response (not a
> colorimetric transform), this works well in practice, but footage in very wide gamuts
> (e.g. S-Gamut3) will land slightly more saturated than a Rec.709 source would.

### 2–3. Exposure, Temperature, Tint
Exposure is a power-of-two multiply in linear (`×2^EV`). Temperature and Tint are
applied as **RGB channel gains in linear**, i.e. like a camera white-balance / on-lens
filter, so they interact naturally with the downstream film curves instead of being a
cosmetic post-tint. The gains are **luma-normalized** (Rec.709 weights), so shifting
temperature changes color balance without shifting exposure.

### 4. Filmic Log Mapping (default ON)
The working signal is remapped into a Cineon-log-distributed space
(`(Cineon(linear))^2.4`) before the response curve. Film density responds to *log*
exposure, and the per-stock parameters are tuned in this working space — so this is
the intended default. Turning it **off** feeds the response curve raw linear light:
a much more contrasty, harder rendering with stronger per-stock separation. Treat
OFF as an advanced / creative mode, not the neutral one.

### 6. Negative response — Naka–Rushton
Each channel passes through the **Naka–Rushton / Michaelis–Menten** function:

```
response(E) = E^n / (E^n + k^n)
```

This is the same saturating response used to model photoreceptors and film density. It
maps `[0, ∞)` into `[0, 1)` with a natural toe and a highlight shoulder, **for free**.

- `k` is the half-saturation point — effectively where that channel hits mid-gray, so
  per-channel `k` sets the **color balance**.
- `n` is the slope/contrast. Per-channel `n` differences produce the
  **exposure-dependent crossover** that reads as "film."

### 7. Shadow detail
Two complementary toe controls keep shadow separation that the steep response curve
(slope → 0 near black for `n ≈ 2`) would otherwise compress:

- a **pre-curve optical flare** (up to `+0.010` linear) that lifts deep shadows out
  of the response curve's dead zone *before* it is applied — negligible at mid-gray;
- a **luma-masked toe expansion** applied to the response output **before base fog**.

The ordering is the point: expansion before fog widens *real image differences*,
whereas expansion after fog would merely raise the fog pedestal — producing the
classic "high but crushed" shadow band on a parade scope. On a parade you can watch
the crushed band spread back out *without* the black floor rising.

### 8–9. Base fog & pivoted contrast
A small per-channel **black lift** (`c = fog + (1−fog)·c`) sets the film-base density
and its subtle color. Contrast is then an S-curve anchored at a **movable pivot**:

```
contrast(x) = P·(x/P)^c                  for x < P
            = 1 − (1−P)·((1−x)/(1−P))^c  for x ≥ P
```

so you can decide whether contrast hinges around the shadows, mids, or highlights.

### 10–11. Saturation & highlight bleach
Saturation is luminance-preserving (`luma + (c−luma)·s`) using a per-stock base scaled
by the user value. The **highlight bleach** desaturates and lifts bright pixels toward
a warm paper white via a smooth luminance mask — the photochemical "blow toward white"
that digital sensors lack.

### 12. Print emulation
See [below](#embedded-print-emulation).

### 13. Chroma roll-off (gamut safety)
Inspired by the ACES Reference Gamut Compression idea: the per-channel distance from
the achromatic axis is measured, and only the **most saturated** pixels are smoothly
pulled back, so extreme primaries (e.g. Velvia reds) stop blooming without desaturating
the whole image.

### 15. Soft-clip shoulder
A per-channel asymptotic shoulder (`knee → 1.0`) replaces hard clipping, so any channel
driven over 1.0 rolls off to white smoothly — the gamut-safe, film-like highlight
behaviour ACES 2.0 calls "filmic highlight desaturation."

## The per-stock model

A film stock in Banyo is a compact parameter set, not a LUT:

| Field          | Meaning                                                        |
|----------------|---------------------------------------------------------------|
| `kR, kG, kB`   | Per-channel half-saturation → color balance                   |
| `nR, nG, nB`   | Per-channel slope → contrast & exposure-dependent crossover    |
| `blackTint`    | Base-fog density and its color (RGB)                           |
| `sat_base`     | Stock's intrinsic saturation                                  |
| `bleach`       | How readily highlights desaturate toward white                |
| `bwW`          | (B&W stocks) channel-mixer weights into luminance             |

**Included stocks (17):** Kodak Portra 160 / 400 / 800, Gold 200, Ektar 100,
Vision3 250D / 500T; Fuji Superia 400, Pro 400H, Velvia 50, Provia 100F; Kodak
Ektachrome E100, Kodachrome 64; Cinestill 800T; and B&W: Tri-X 400, Ilford HP5,
T-Max 400.

### Neutral Balance — printer lights

In a real photochemical chain the negative's overall color balance never reaches
the screen raw: printer lights (or the scanner's balance pass) normalize it, and
what survives is the *crossover* — how the balance shifts across the tonal range —
plus the fog and highlight character. Banyo models this with **Neutral Balance**.

Because `naka(E, k, n)` depends only on `E/k`, the per-channel `k` is exactly a
per-channel exposure gain. Neutral Balance pulls `kR`/`kB` toward the green
channel's `k` — mathematically identical to printer lights. At **1.0** (default)
a neutral mid-gray stays essentially neutral and the stock speaks through its
slope crossover, base fog, saturation, and bleach. At **0.0** you get the raw
per-channel balance — e.g. Portra's strong warm wash or CineStill's tungsten
blue — as a deliberate creative choice.

## Embedded print emulation

The print stage is a parametric model of a **print-film transfer**, not a copy of any
LUT. Each look drives five controls — print contrast, midtone saturation, a
shadow split-tone, a highlight split-tone, and highlight desaturation (plus an optional
black lift) — blended in by **Print Strength**:

| Print Look      | Character                                                      |
|-----------------|---------------------------------------------------------------|
| **None**        | Negative only                                                 |
| **Kodak 2383**  | Classic cinema print: gentle teal shadows, warm highlights    |
| **Kodak 2393**  | Punchier, higher contrast, richer saturation                  |
| **Fuji 3513**   | Cleaner, cooler, slightly green-biased                         |
| **Bleach Bypass** | Silver-retention: very high contrast, heavily desaturated   |
| **Vintage Fade** | Lifted blacks, low contrast, warm faded look                 |
| **Teal & Orange** | Modern blockbuster split-tone                                |

Because the negative stage runs **first** and stays distinct per stock, the print stage
adds a coherent cinematic character without homogenizing the stocks — the failure mode
of simply piping everything through one external print LUT.

## Parameter reference

Parameters are listed in UI order — sliders follow the grading workflow
(exposure/WB → tone → color → print → output trim), then the toggle, then the
selectors (Resolve always renders combo boxes last).

| Parameter | Default | Range | Notes |
|-----------|--------:|-------|-------|
| Exposure Stops | 0.0 | −4…+4 | Linear, ×2^EV |
| Temperature | 0 | −1…+1 | Luma-normalized linear RGB gain (WB) |
| Tint | 0 | −1…+1 | Luma-normalized linear RGB gain (WB) |
| Contrast | 0.8 | 0.3…2 | Pivoted S-curve |
| Contrast Pivot | 0.5 | 0.2…0.8 | Hinge point of contrast |
| Shadow Detail | 0.4 | 0–1 | Pre-curve flare + pre-fog toe expansion |
| Saturation | 1.0 | 0–2 | Stock base × user |
| Density | 0.0 | 0–1 | Film dye density: darkens saturated regions (luma drop with chroma) |
| Neutral Balance | 1.0 | 0–1 | Printer-lights mid-gray normalization: neutralizes the stock's uniform color cast, keeps the crossover / fog / bleach character. 0 = raw stock balance |
| Highlight Bleach | 1.0 | 0–2 | Desaturate + lift highlights |
| Highlight Recovery | 0.0 | 0–1 | Re-opens the shoulder: renormalizes the naka top end, raises the soft-clip knee and eases bleach flattening — restores highlight separation |
| Chroma Rolloff | 0.0 | 0–1 | Gamut compression of saturated pixels |
| Print Strength | 0.8 | 0–1 | Blend of the print stage |
| Print Shadow Preserve | 0.0 | 0–0.35 | Luma position below which the print stage is bypassed — keeps graded blacks black |
| Print Shadow Falloff | 0.15 | 0.01–0.5 | Softness of the preserve mask edge (quintic smootherstep) |
| Lift | 0 | −0.5…0.5 | Master shadows (final trim) |
| Gamma | 1.0 | 0.2…3 | Master mids (final trim) |
| Gain | 1.0 | 0–2 | Master highlights / second exposure |
| Look Amount | 1.0 | 0–1 | Blend with the original |
| Filmic Log Mapping | On | toggle | Log working space (tuned default); off = raw linear, much harder contrast |
| Film Stock | **None — Bypass** | 17 stocks + bypass | Fresh nodes pass the image through untouched; pick a stock to start the look |
| Print Look | Kodak 2383 | 7 looks | Print-film character |
| Input Color Space | Rec.709 - sRGB | Rec.709 / DaVinci Wide Gamut / P3-D65 | Primaries conversion into the Rec.709 working space |
| Input Gamma | Rec.709 (Display 2.4) | Display 2.4 / Scene OETF / sRGB 2.2 / Linear / Cineon / DaVinci Intermediate / ARRI LogC3 / Sony S-Log3 / ACEScct | Transfer-curve decode |
| Output Color Space | Rec.709 | Rec.709 / DaVinci Wide Gamut / P3-D65 | Output primaries — lets Banyo sit **before** the ODT |
| Output Gamma | Gamma 2.4 | G2.4 / sRGB 2.2 / G2.6 / Linear / DaVinci Intermediate Log | Output transfer, independent of gamut |
| Output White Point | D65 | D65 / D60 (ACES) / DCI | Bradford-adapted creative/delivery white |

## Installation

### One-click install

- **Windows:** double-click `install-windows.bat`
- **macOS:** double-click `install-macos.command`
  (first run may require: right-click → Open, or `chmod +x install-macos.command`)

### Manual install

1. Copy `Banyo.dctl` into Resolve's LUT directory:
   - **macOS:** `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/`
   - **Windows:** `%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT\`
     (typically `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\LUT\`)
   - **Linux:** `~/.local/share/DaVinciResolve/LUT/` (or `/opt/resolve/LUT/`)
2. In the Color page, right-click a node → **LUTs > Refresh**.
3. Add a node → **Effects → ResolveFX Color → DCTL** → select **Banyo** from the list.

### Cross-platform compatibility

`Banyo.dctl` is pure ASCII, LF line endings, no BOM, and uses only functions from
the official DCTL spec — it compiles identically on **Metal (macOS)**,
**CUDA (NVIDIA)** and **OpenCL (AMD/Intel)** backends. No platform-specific code paths.

## Recommended workflow

1. Put Banyo on its own node, early in the chain.
2. Set **Input Color Space** (gamut) and **Input Gamma** (transfer) to match your
   timeline (see table below).
3. Choose a **Film Stock**, then a **Print Look**.
4. Balance with **Exposure / Temperature / Tint**, shape tone with **Contrast +
   Pivot** and **Shadow Detail**, then fine-tune **Saturation / Highlight Bleach**.
5. Use **Lift / Gamma / Gain** as the final output trim.
6. Add grain, halation, and gate-weave with dedicated tools (Resolve's built-in
   Film Grain and Halation OFX pair well) — Banyo is the color/tonal engine,
   intentionally not a texture plugin. A DCTL cannot animate grain (the API exposes
   no frame clock), so this separation is honest engineering, not laziness.

### Input + Filmic Log Mapping

All inputs are decoded to scene-linear first, then remapped into the same
`lin_to_cineon^2.4` working space when **Filmic Log Mapping** is ON (default).
There is no “double log” — log and Rec.709 sources converge before the response
curve. Log footage often carries a wider dynamic range, so you may need slightly
more exposure or contrast trimming than a Rec.709 source.

| Timeline / footage | Input Gamma | Filmic Log Mapping | Notes |
|---|---|---|---|
| Standard Rec.709 (graded on a 2.4 display) | Rec.709 (Display 2.4) | ON (default) | Intended tuning path |
| Scene-encoded Rec.709 (camera OETF) | Rec.709 Scene (OETF) | ON | Camera-native video, gray at code ≈ 0.41; ≈ 0.47 stop brighter on graded footage |
| DaVinci Wide Gamut | DaVinci Intermediate | ON | DWG pipeline |
| ACES | ACEScct | ON | Wider DR — trim exposure/contrast as needed |
| ARRI / Sony log | LogC3 / S-Log3 | ON | Same working space; trim as needed |
| JPEG / stills / web | sRGB (Display 2.2) | ON | sRGB effective ≈ 2.2 ≠ Rec.709 display 2.4 — picking the wrong one shifts contrast |
| Display P3 source | sRGB (Display 2.2) + Input Color Space P3-D65 | ON | Display P3 = P3 primaries + sRGB curve |
| Hard / creative | Display 2.4 or Linear | OFF | Raw linear → naka; much more contrast |

### Wide-gamut output: the CST that follows Banyo

When **Output Color Space = DaVinci Wide Gamut** (+ **Output Gamma = DaVinci
Intermediate Log**), Banyo emits log-encoded intermediate data, not a viewable
image — it will look dark and flat until something downstream interprets it.
That “something” is either your color-managed timeline/ODT, or a manual CST
node set up **exactly** like this:

| CST setting | Value |
|---|---|
| Input Color Space | DaVinci Wide Gamut |
| Input Gamma | DaVinci Intermediate |
| Output Color Space | Rec.709 |
| Output Gamma | **Gamma 2.4** (not “Rec.709” — that is the scene OETF and adds ~γ1.2 contrast on a 2.4 display) |
| Tone Mapping Method | **None** — Banyo’s output is already display-referred; DaVinci tone mapping would add a second S-curve |
| Apply Forward / Inverse OOTF | **Off** |

With those settings the round trip is mathematically exact: the image matches
Banyo’s default Rec.709 + Gamma 2.4 output pixel for pixel.

## Color management notes

- Banyo expects **scene-linear internally** and linearizes from the selected input
  space. For a Rec.709 timeline, leave **Input Gamma = Rec.709 (Display 2.4)**.
- In a **DaVinci Wide Gamut** timeline, set **Input Gamma = DaVinci Intermediate**.
  In an **ACES** timeline, set **Input Gamma = ACEScct**. Log camera footage (LogC3 /
  S-Log3) can also feed Banyo directly before any input transform.
- The output is **tone-mapped, display-referred** (Rec.709-like): the film response
  curve itself performs the linear→display mapping, so no separate output encode is
  applied. Place Banyo where a film print would sit — at the *end* of the creative
  chain, before (or instead of) your output transform. Feeding Banyo's output into
  nodes that expect log or linear is not meaningful.
- **Look Amount** cross-fades toward the *bypassed input pixel* — i.e. exactly what
  you see when you disable the node. With a log input, values below 1.0 therefore
  blend toward the flat log image, which is the intended bypass-blend behaviour.

## Developer tools

Regression grid for the transform math (no Resolve required):

```bash
python3 -m pip install -r tools/requirements.txt
python3 tools/compare.py --check    # compare against tools/golden/golden.json
```

Golden scope: Rec.709 (Display 2.4) input, 50 vectors × 17 stocks × 7 prints × Filmic ON/OFF.

## Limitations & honesty

Banyo is a **look engine**, not a spectral simulation. Stock parameters are
hand-tuned to *evoke* each emulsion's character; they are **not** derived from measured
datasheet densities or spectral dye models. If you need archival, measurement-accurate
emulation, this is a starting point, not a reference.

## License

[MIT](LICENSE) — free for any use, including commercial work. Attribution isn't
required, but a credit or a tag is always appreciated. 🙏

## Credits

Created and designed by **Mustafa Ekinci** ([@hayaksirehberi](https://github.com/hayaksirehberi)).

Colorist consultation and look development feedback by **Koray Civan**.

---

*Banyo — develop your footage.* 🛁 · `#banyofilm`
