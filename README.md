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
- It is fully inspectable (~890 lines of DCTL, half of them generated tables).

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
   4.  Shadow-detail flare    → optical flare in linear, before the film, then re-metered
        │
   5.  [S] spectral matrix    → scene light → per-layer exposure (measured)
   6.  DIR coupling           → inter-layer inhibition, in log exposure
   7.  Characteristic curve   → the stock's own measured H&D curve, per layer
   8.  [T] density matrix     → layer density → printing / viewing density (measured)
        │
   9.  Print stage            → Endura paper curve + printer lights + channel-gamma balance
  10.  Highlight recovery*    → burn: added print density just above paper white
  11.  Highlight bleach       → removes dye from the print, highlights only
  12.  Print Look             → print-film character (default: Kodak 2383)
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

### 4. Filmic Log Mapping — removed in 2.0.0

There used to be a **Filmic Log Mapping** checkbox here. It is gone, and nothing
replaced it, because the stage it switched no longer exists.

It existed to put the signal into a Cineon-distributed working space before a
Naka–Rushton response curve, because that curve is not a film curve and needed
the right distribution to behave like one. 2.0.0 does not approximate the
response: it evaluates each stock's measured characteristic curve, which is
defined against **log exposure by construction**. There is no working space left
to choose, and no "off" position that would mean anything.

If you used OFF as a creative, harder-contrast look, the equivalent now is
**Contrast** above its 0.80 default — that is the development-gamma multiplier
and it is the control that stage was really standing in for.

### 4. Shadow Detail — flare, then re-metering

Stray light lands on the film, not on a curve afterwards, so this is added in
linear before the emulsion. Its full-travel amount is measured rather than
chosen: the median scene-linear exposure at which the seventeen stocks' own H&D
curves leave their toe and reach the straight line — 0.0216, i.e. 3.0% of
diffuse white. That is exactly what pre-flashing is for, giving the deepest
shadow enough exposure to sit on the straight part of the stock's own curve.

Flare on its own also lifts mid grey, by 9–10/255 across the slider, which is
not what a control called Shadow Detail promises. So the exposure is re-metered
afterwards — what anyone who pre-flashes does to the printer, and the same
normalisation the engine already applies for printer lights, channel-gamma
balance and white balance. Mid grey then holds at exactly 0.00/255 on all
seventeen stocks and the effect stays in the shadows (centre of mass −1.5 to
−1.9 stops); the cost is a slight 3.5–6.7/255 drop 1.5 stops up.

Before 2.0.0 this scale was 0.0025, which had no source and no effect: the
slider's **entire** travel was worth 0.87–1.38/255, below one code value on
every stock. It is 6.8–14.1/255 now. The default moved from 0.4 to 0.0 for the
same reason — the old default was indistinguishable from off, so starting at off
is what keeps the shipped rendering where it was.

### 5–8. The film itself — measured, not approximated

This is what changed in 2.0.0. Up to 1.5.2 the negative was a Naka–Rushton
saturating function with hand-tuned per-channel constants. It is now the stock's
own published behaviour, in four steps:

1. **[S] — spectral sensitivity.** A 3×3 matrix taking scene Rec.709 light to the
   exposure each emulsion layer actually receives, computed from the sheet's
   spectral-sensitivity curves through ISO 5-3 Status A/M weightings. Rows sum to
   1, so a neutral lands on the same point of every layer's curve.
2. **DIR coupling.** Development-inhibitor release between layers, applied in log
   exposure with a fixed mid-grey anchor and a zero-row-sum diffusion matrix —
   the placement US 8,654,192 specifies. A layer that develops harder inhibits
   its neighbours, which is what purifies colour. The **magnitude** is the one
   thing here that is not measured: neutral-exposure H&D curves cannot separate
   interimage from ordinary gamma, so it is a slider, defaulting to 0.20.
3. **The characteristic curve.** Each layer's own H&D curve, fitted from the
   datasheet. Worst per-channel RMSE across all 17 stocks: 0.0145 D.
4. **[T] — dye density.** A 3×3 matrix taking layer density to printing or
   viewing density, computed from the sheet's spectral-dye-density curves through
   the same ISO 5-3 weightings.

Because the layer curves have genuinely different slopes and cross at genuinely
different exposures, the exposure-dependent colour crossover is no longer
something the model imitates — it falls out of the measurement.

### 9. The print stage

Negatives are printed, not scanned-and-curved. The paper is Kodak Endura's
published characteristic curve (E-4021), fitted to the same six-parameter model
as the films (RMSE 0.0042 D, Dmax 2.583, steepest slope 3.084). **Contrast** is
the development-gamma multiplier and **Contrast Pivot** is the tone it turns
about — the two things a lab actually has.

The pivot is a real pivot: on its own it does nothing at all (measured:
0.0001/255 across its whole travel at the default contrast), and it only shows
once Contrast moves, by choosing which tone stays put while the rest fans out.
It used to be a plain printer-exposure offset instead, which moved the picture
by 167.7/255 at the default contrast — and darkened negatives while brightening
transparencies. Both are fixed, and the behaviour harness holds it to that.

Two corrections ride along:

- **Printer lights** (Neutral Balance) — the per-channel printer exposure that
  makes a neutral print neutral, computed from each stock's own mid-grey
  densities. At 0 you get the raw stock cast, orange mask and all.
- **Channel-gamma balance** — an ECN-2 negative is not gamma-matched on its own;
  it expects a print film whose channel gammas undo the mismatch. Printed on
  single-gamma paper, Vision3 500T's skin tone rotated 55° across ±3 stops.
  Balanced from the stock's own measured channel gammas, that drops to 28°.
  Negatives only; a transparency has no print stage.

**Print Strength** blends between this print and a straight scan of the negative,
referenced to the same printer lights.

### 10. Highlight Recovery — burning

What the paper does to a highlight is squeeze it against paper white: three
stops of scene light land in about 22 code values. Recovery gives that gradient
back by **adding printed density** just above the paper base — the pixels nearest
white stay where they are, the ones below them get their separation back.

It is not extra printer exposure gated on the resulting print value, which is
what it used to be. That is a feedback loop: the gate watches the output and the
output depends on the gate, and past a certain strength the tone order folds —
measured on Portra 400 at full strength, +1.75 stops printed *darker* than +1.00
(90 against 172 / 255). The amount is a bump in print density instead,

    d(u) = REC_MAX · ((u/REC_S) · e^(1−u/REC_S))^REC_A,   u = D − D_paper-white

which is zero at paper white, peaks REC_S above it and dies away before mid
grey, so it has no loop to close. The four constants were picked by scanning 510
ramps rather than by eye: they are the strongest combination with zero
monotonicity violations and mid grey inside 0.21/255. A metered mid-grey prints
far below the onset, so the neutral calibration cannot be touched — measured
effect at 18% grey is 0.10/255.

Burning is a light card held over the whole area, not over one dye layer, so the
gate reads the pixel's luma and all three layers get the **same** extra density.
On a transparency there is no print, so the same bump is applied to the slide's
own density.

Recovering a clipped highlight brings back the colour that was clipped. A warm
highlight that read as dead white will come back warm — that is the control
working, not a tint being added.

### 11. Highlight Bleach

Bleaching takes dye **out** of the print. So it acts on density, on the dye above
the paper base, and only where there is a highlight to bleach — gated on the same
measured shoulder the burn uses, so the two controls hold the same part of the
picture. 1.0 is exactly neutral; above it removes dye, below it adds. It cannot
take a print past its paper base, because bleach cannot remove what is not there.

On a transparency the same operator applies to the slide's own dye. It used to
pull the slide's ceiling knee instead, which pointed the control the *other way*
on transparencies — raising it lightened a print but darkened a slide, and its
whole travel was worth 1.3/255 on Ektachrome. All seventeen stocks now move
together: at 0.0 the highlights go about 24/255 darker, at 2.0 about 14/255
lighter, peaking 1.2–2.0 stops above mid grey, with mid grey inside 0.25/255.

The gate reads the pixel's luma and the resulting density change goes to all
three layers alike — the same rule Highlight Recovery follows. Doing it per
layer, as it used to, rotated hue by up to 8.6°.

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

A film stock in Banyo is a measured parameter set, not a LUT and not a taste
judgement. Everything below is emitted by the fitting pipeline from a
datasheet fit — the table block in `Banyo.dctl` is generated, never hand-edited.

| Field | Meaning | Source |
|---|---|---|
| H&D curve, per layer | density vs log exposure: Dmin, gamma, toe position/width, Dmax, shoulder | fitted to the sheet's characteristic curves |
| `[S]` | scene Rec.709 → per-layer exposure | spectral-sensitivity chart × ISO 5-3 Status A/M |
| `[T]` | layer density → printing / viewing density | spectral-dye-density chart × ISO 5-3 |
| printer lights | per-channel printer exposure for a neutral print | the stock's own mid-grey densities |
| channel-gamma balance | slope match a print film would have provided | the stock's own measured channel gammas |
| `logh_gray` | where a metered mid-grey lands on the curve | the sheet's printed "Log H Ref", or K/ISO with K = 14.45 measured from five sheets that print one |
| `bwW` | (B&W) channel-mixer weights into luminance | the sheet's spectral-sensitivity curve |

**Included stocks (17):** Kodak Portra 160 / 400 / 800, Gold 200, Ektar 100,
Vision3 250D / 500T; Fuji Superia 400, Pro 400H, Velvia 50, Provia 100F; Kodak
Ektachrome E100, Kodachrome 64; Cinestill 800T; and B&W: Tri-X 400, Ilford HP5,
T-Max 400.

`[S]` is measured for all 14 colour stocks and `[T]` for 12. Superia 400 and
PRO 400H ship with `[T]` as identity — see
[Limitations & honesty](#limitations--honesty). Cinestill 800T is Vision3 500T
with the remjet stripped, so it uses the same emulsion data plus a halation term
that is explicitly *not* measured.

### Neutral Balance — printer lights

In a real photochemical chain the negative's overall colour balance never reaches
the screen raw: printer lights normalize it, and what survives is the *crossover*
— how the balance shifts across the tonal range — plus the fog and highlight
character. Banyo models this with **Neutral Balance**.

The printer lights are the per-channel printer exposures that put the stock's own
measured mid-grey densities onto a neutral print. At **1.0** (default) a neutral
mid-grey prints neutral — measured worst-case deviation across all stocks is
0.0008 — and the stock speaks through its crossover, its dye set, and its
highlight behaviour. At **0.0** you get the raw stock balance, orange mask
included, as a deliberate creative choice.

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
| Contrast | 0.8 | 0.3…2 | Print/development gamma multiplier. Turns about Contrast Pivot |
| Contrast Pivot | 0.5 | 0.2…0.8 | The tone Contrast turns about. No effect on its own |
| Shadow Detail | 0.0 | 0–1 | Optical flare added in linear before the film, then re-metered |
| Saturation | 1.0 | 0–2 | Stock base × user |
| Density | 0.0 | 0–1 | Film dye density: darkens saturated regions (luma drop with chroma) |
| Neutral Balance | 1.0 | 0–1 | Printer-lights mid-gray normalization: neutralizes the stock's uniform color cast, keeps the crossover / fog / bleach character. 0 = raw stock balance |
| Highlight Bleach | 1.0 | 0–2 | Removes dye from the print, highlights only. 1.0 = exactly neutral |
| Highlight Recovery | 0.0 | 0–1 | Burning: added print density just above paper white, so highlight detail returns. The bump dies before mid-grey, which measures 0.10/255 |
| Chroma Rolloff | 0.0 | 0–1 | Gamut compression of saturated pixels |
| Print Strength | 1.0 | 0–1 | Blend between the paper print and a straight scan of the negative. Also the amount of the Print Look |
| Print Shadow Preserve | 0.0 | 0–0.35 | Luma position below which the print stage is bypassed — keeps graded blacks black. Exactly 0 = off |
| Print Shadow Falloff | 0.25 | 0.25–0.5 | Width of the preserve transition, ending **at** the preserve point (quintic smootherstep). A narrower edge inverts the tone order — 21.7/255 at 0.01, still 0.8/255 at 0.20 — so the range starts at the first width that is clean across 408 ramps |
| Lift | 0 | −0.5…0.5 | Master shadows (final trim) |
| Gamma | 1.0 | 0.2…3 | Master mids (final trim) |
| Gain | 1.0 | 0–2 | Master highlights / second exposure |
| Look Amount | 1.0 | 0–1 | Blend with the original |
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

### Input transforms

All inputs are decoded to scene-linear first, then evaluated against the stock's
measured characteristic curve, which is defined in log exposure. There is no
"double log" and nothing to switch: log and Rec.709 sources converge before the
curve. Log footage often carries a wider dynamic range, so you may need slightly
more exposure or contrast trimming than a Rec.709 source.

| Timeline / footage | Input Gamma | Notes |
|---|---|---|
| Standard Rec.709 (graded on a 2.4 display) | Rec.709 (Display 2.4) | Intended tuning path |
| Scene-encoded Rec.709 (camera OETF) | Rec.709 Scene (OETF) | Camera-native video, gray at code ≈ 0.41; ≈ 0.47 stop brighter on graded footage |
| DaVinci Wide Gamut | DaVinci Intermediate | DWG pipeline — set Input Color Space to DaVinci Wide Gamut too |
| ACES | ACEScct | Wider DR — trim exposure/contrast as needed |
| ARRI / Sony log | LogC3 / S-Log3 | Trim as needed |
| JPEG / stills / web | sRGB (Display 2.2) | sRGB effective ≈ 2.2 ≠ Rec.709 display 2.4 — picking the wrong one shifts contrast |
| Display P3 source | sRGB (Display 2.2) + Input Color Space P3-D65 | Display P3 = P3 primaries + sRGB curve |

Getting this wrong is not a subtle error. See
[If your project is DaVinci YRGB Color Managed](#if-your-project-is-davinci-yrgb-color-managed).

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

### If your project is DaVinci YRGB Color Managed

Read this before reporting a control as broken. In a color-managed project the
clip's own **Input Color Space / Input Gamma** (set per clip, or by the camera
IDT) is applied *before* the node tree, so Banyo does **not** receive Rec.709 —
it receives the **timeline** color space, DaVinci Wide Gamut / DaVinci
Intermediate by default. Leaving Banyo on its Rec.709 default then feeds log
data to a decoder expecting display gamma.

The failure is silent, and it does not look like a color-space error — it looks
like dead sliders. Measured on a real frame (Vision3 500T, Kodak 2383):

| Banyo input setting | Highlight Recovery = 1 | Chroma Rolloff = 1 | mean output |
|---|---|---|---|
| Rec.709 timeline, `Rec.709 (Display 2.4)` | 13.4 /255 | 3.8 /255 | 164.7 |
| CM timeline, left on `Rec.709 (Display 2.4)` | **0.00** | **0.00** | 93.4 |
| CM timeline, `DaVinci Wide Gamut` + `DaVinci Intermediate` | 13.4 /255 | 3.8 /255 | 164.7 |

Why exactly zero: that frame spans 0.047–0.980 in display Rec.709, but only
**0.077–0.473** once encoded as DaVinci Intermediate. Decoded as if it were
Rec.709, the brightest pixel in the picture lands *below* mid grey. Highlight
Recovery's bump lives just above paper white, so nothing in the frame ever
reaches it. Chroma Rolloff dies the same way — log
encoding shrinks `max|c − L|` below its 0.03 threshold.

Either fix works and both are exact:

- set the project to plain **DaVinci YRGB**, or
- keep color management and set Banyo's **Input Color Space = DaVinci Wide
  Gamut**, **Input Gamma = DaVinci Intermediate** (both — the gamut matters too).

One more silent bypass to rule out first: **Film Stock defaults to
`None - Bypass`**, and in that state [`transform`](Banyo.dctl) returns the input
pixel untouched, so *every* control — Saturation included — does nothing. A
freshly added Banyo effect is inert until you pick a stock.

## How it was verified

Two harnesses were built alongside the engine. Neither is distributed here — the
measurement pipeline reads manufacturer datasheets, which are theirs to
redistribute and not ours — but the numbers they produce are what the claims on
this page rest on, so here is what they check.

**Parity.** A golden grid compiles `Banyo.dctl` *itself* through a small C shim
and compares the shader against an independent NumPy implementation of the same
model, so it tests the shipped code rather than a transcription of it. Scope:
**816 cells** — 48 control settings × 17 stocks, including every input
transform. Worst disagreement: **3.0e-6**.

**Meaning.** Parity is a weaker question than it looks: the shader and the
reference can agree perfectly and both be wrong. A second harness therefore
asks, for every slider and combo box, whether the control does what its **name**
says — over all 17 stocks and the full range of each control. It scores **1573
claims** across nine families: a neutral ramp never falls back; a control called
"Highlight" acts on highlights and leaves mid grey alone; a neutral input stays
neutral; coloured content keeps its hue; the identity value is a true no-op with
no jump on either side; raising a slider moves the picture the way the name
says; the whole travel is worth more than a code value; a trim *is* the operator
it declares; and every combo entry gives a different picture.

That second harness is why several controls in the fixed list below were found
at all. They had walked past a perfect golden — the shader and the reference
were making the same mistake.

The film numbers are regenerated from the datasheets rather than typed: curve
fits → colour matrices → the constant block in the shader. **Never hand-edit
that block.**

## Limitations & honesty

The stock parameters **are** measured. Each characteristic curve is fitted from
the manufacturer's own datasheet (worst per-channel RMSE 0.0145 D), the colour
matrices come from each sheet's spectral-sensitivity and dye-density charts
through ISO 5-3 Status A/M tables, and the print stage uses Kodak Endura's
published curve; every source is a published datasheet or the ISO 5-3
standard itself.

What that does *not* mean:

- **It is not a spectral simulation.** The model is three layers, per pixel. It
  reproduces published densitometry, not the emulsion.
- **There is no grain, halation or gate weave.** A DCTL sees one pixel and has
  no frame clock, so it cannot produce any of them. Pair Banyo with dedicated
  tools for texture. This is also why the three B&W stocks land within
  2–3/255 of each other on neutral content — grain is their real separator.
- **Some stocks are close because the published data does not separate them.**
  Portra 400 and Ektar 100 differ by 1.9/255 on a saturated frame: their
  measured sensitivities agree within 0.03, their dye sets are the same family,
  their gammas within 0.04.
- **Two stocks ship with an identity colour matrix.** Superia 400 and PRO 400H
  publish no isolated dye curves, and no borrowed dye set reaches their printed
  midscale neutral, so nothing was invented for them.
- **Kodachrome 64 shifts colour with exposure**, by up to 47/255 around +2.5
  stops. That is in the datasheet's own curves, not a defect in the model.

## License

[MIT](LICENSE) — free for any use, including commercial work. Attribution isn't
required, but a credit or a tag is always appreciated. 🙏

## Credits

Created and designed by **Mustafa Ekinci** ([@hayaksirehberi](https://github.com/hayaksirehberi)).

Colorist consultation and look development feedback by **Koray Civan**.

---

*Banyo — develop your footage.* 🛁 · `#banyofilm`
