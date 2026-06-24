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
- It is fully inspectable and hackable (it's ~300 lines of readable DCTL).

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
   1.  Input transform        → scene-linear   (Rec.709 EOTF / Gamma 2.4 / Linear / Cineon)
   2.  Exposure               → ×2^EV          (linear)
   3.  Temperature / Tint     → RGB gains      (linear, camera-WB style)
   4.  Filmic Log Mapping*    → optional Cineon-distributed working space
   5.  Shadow-detail flare    → small toe lift before the response curve
        │
   6.  Negative response      → per-channel Naka–Rushton  (the characteristic curve)
   7.  Base fog               → per-channel black lift / tint
   8.  Contrast (pivoted)     → S-curve about a movable pivot
   9.  Shadow detail (lift)   → luma-masked shadow expansion
  10.  Saturation             → luma-preserving, per-stock base × user
  11.  Highlight bleach       → desaturate + lift highlights toward warm white
        │
  12.  Print emulation*       → contrast / midtone sat / split-tone / highlight desat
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
color space is linearized accordingly:

- **Rec.709** uses the true Rec.709 **OETF inverse** (piecewise, with the linear toe
  segment below `V = 0.081`). This preserves near-black detail. A naïve pure-2.4 gamma
  crushes deep shadows ~15× harder, which is why a dedicated "Rec.709 Gamma 2.4" option
  is kept separately for legacy matching.
- **Cineon Log** uses the standard Kodak transfer (gamma 0.6, ref-black 95,
  ref-white 685).

### 2–3. Exposure, Temperature, Tint
Exposure is a power-of-two multiply in linear (`×2^EV`). Temperature and Tint are
applied as **RGB channel gains in linear**, i.e. like a camera white-balance / on-lens
filter, so they interact naturally with the downstream film curves instead of being a
cosmetic post-tint.

### 4. Filmic Log Mapping (optional, default OFF)
When enabled, the working signal is remapped into a Cineon-log-distributed space
(`(Cineon(linear))^2.4`) before the response curve. This mimics feeding the DCTL a
log-graded scan and yields softer highlights, **at the cost of flattening per-stock
separation** — hence it ships off.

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

### 7–8. Base fog & pivoted contrast
A small per-channel **black lift** (`c = fog + (1−fog)·c`) sets the film-base density
and its subtle color. Contrast is then an S-curve anchored at a **movable pivot**:

```
contrast(x) = P·(x/P)^c                  for x < P
            = 1 − (1−P)·((1−x)/(1−P))^c  for x ≥ P
```

so you can decide whether contrast hinges around the shadows, mids, or highlights.

### 9. Shadow detail
Two complementary toe controls keep shadow separation that the steep response curve
would otherwise compress: a tiny **pre-curve flare** and a **luma-masked gamma lift**
applied only below mid-luma. On a parade scope you can watch the crushed shadow band
spread back out.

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

| Parameter | Default | Range | Notes |
|-----------|--------:|-------|-------|
| Film Stock | Portra 400 | 17 stocks | Negative characteristic |
| Input Color Space | Rec.709 | Rec.709 / Rec.709 Gamma 2.4 / Linear / Cineon | Rec.709 = true EOTF (shadow-safe) |
| Filmic Log Mapping | Off | toggle | Log working space; softer but flatter |
| Print Look | Kodak 2383 | 7 looks | Print-film character |
| Print Strength | 0.8 | 0–1 | Blend of the print stage |
| Exposure Stops | −0.5 | −4…+4 | Linear, ×2^EV |
| Temperature | 0 | −1…+1 | Linear RGB gain (WB) |
| Tint | 0 | −1…+1 | Linear RGB gain (WB) |
| Contrast | 0.8 | 0.3…2 | Pivoted S-curve |
| Contrast Pivot | 0.5 | 0.2…0.8 | Hinge point of contrast |
| Shadow Detail | 0.4 | 0–1 | Toe lift / shadow expansion |
| Saturation | 1.0 | 0–2 | Stock base × user |
| Highlight Bleach | 1.0 | 0–2 | Desaturate + lift highlights |
| Chroma Rolloff | 0.0 | 0–1 | Gamut compression of saturated pixels |
| Lift | 0 | −0.5…0.5 | Master shadows (final trim) |
| Gamma | 1.0 | 0.2…3 | Master mids (final trim) |
| Gain | 1.0 | 0–2 | Master highlights / second exposure |
| Look Amount | 1.0 | 0–1 | Blend with the original |

## Installation

1. Copy `Banyo.dctl` into Resolve's LUT directory:
   - **macOS:** `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/`
   - **Windows:** `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT\`
   - **Linux:** `~/.local/share/DaVinciResolve/LUT/`
2. In the Color page, right-click a node → **LUTs > Refresh**.
3. Add a node → **Effects → ResolveFX Color → DCTL** → select **Banyo** from the list.

## Recommended workflow

1. Put Banyo on its own node, early in the chain.
2. Set **Input Color Space** to match your timeline (Rec.709 for a standard project).
3. Choose a **Film Stock**, then a **Print Look**.
4. Balance with **Exposure / Temperature / Tint**, shape tone with **Contrast +
   Pivot** and **Shadow Detail**, then fine-tune **Saturation / Highlight Bleach**.
5. Use **Lift / Gamma / Gain** as the final output trim.
6. Add grain, halation, and gate-weave with your preferred dedicated tools — Banyo is
   the color/tonal engine, intentionally not a texture plugin.

## Color management notes

- Banyo expects **scene-linear internally** and linearizes from the selected input
  space. For a Rec.709 timeline, leave **Input Color Space = Rec.709**.
- In a color-managed (DWG/ACES) timeline, convert to your working space and set
  **Input Color Space = Linear**, or place Banyo before your output transform.
- Output is display-encoded Rec.709 (Gamma 2.4).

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

---

*Banyo — develop your footage.* 🛁 · `#banyofilm`
