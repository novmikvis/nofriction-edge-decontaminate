# Decontaminate Edge Colors for ComfyUI

This ComfyUI node removes background colour from partly transparent edges after background removal. It keeps the cutout's transparency. Other tools call this despill, defringe or colour decontamination: it removes the light or dark halo that stays around hair and fur.

> **Provided as is.** I made this node [for my own work](https://i.ibb.co/PsdzRWNm/ihavenoideawhatimdoing.webp). Tested it on only a few cases (hair, fur-like edges, garment edges). I do not promise support, fixes or maintenance. Pull requests are welcome, but I may not review them. See LICENSE for the formal "AS IS" terms.

![Edge cleanup with Decontaminate Edge Colors after extracting the subject with RMBG-3.0](media/despill-rmbg3-demo.webp)

Edge cleanup with Decontaminate Edge Colors after extracting the subject with RMBG-3.0:
← Left (A): RMBG-3.0 output, visible halos around objects. → Right (B): edges cleaned with Decontaminate Edge Colors.

## Install

```
cd ComfyUI/custom_nodes
git clone https://github.com/novmikvis/nofriction-edge-decontaminate
```

Or, in ComfyUI Manager, use **Install via Git URL** with the same URL.

Restart ComfyUI. The node is in **nofriction → Decontaminate Edge Colors**.

## Example workflow

![Example workflow: Load Image → Remove Background (RMBG, BEN3) → Decontaminate Edge Colors → Save Image](example_workflows/rmbg-ben3-despill.png)

Drag [example_workflows/rmbg-ben3-despill.png](example_workflows/rmbg-ben3-despill.png) into ComfyUI to load the workflow, then choose your own image in Load Image. The Remove Background node comes from [ComfyUI-RMBG](https://github.com/1038lab/ComfyUI-RMBG). Install it separately if you do not have it.

## How to use

| Input | What to connect or select |
|---|---|
| `image` | Connect an RGBA image from a background-removal node such as RMBG to use its alpha channel. For an RGB image, also connect a mask. |
| `mask` | A connected mask overrides the image's alpha channel. Use 1 for the subject, 0 for the background and values in between for partly transparent edges. |
| `invert_mask` | The default is `false`. When set to `true`, the node reverses the values of a connected mask. This setting has no effect on the image's alpha channel. |

Use `rgba` (IMAGE) for the cutout. For separate outputs, use `rgb` (IMAGE) for the corrected colours and `alpha` (MASK) for transparency.

### When to adjust the settings

Start with the defaults. Adjust only if you see problems.

| Problem | What to try |
|---|---|
| A mask from LoadImage or SplitImageWithAlpha shows the background instead of the subject | Set `invert_mask` to `true`. These nodes use 1 for the background. |
| A green tint appears in the strands | Set `transparent_rgb` to `auto`. |
| Hair highlights, rim light or glints look dull at `max_brighten = 1.0` | Raise `max_brighten` to 1.2–1.5. This can also preserve light from the old background. |
| Colour from a nearby object appears in the strands | Lower `spill_tolerance` to 0.04–0.06. Some halo may remain. |
| Part of the halo remains after correction | Raise `spill_tolerance` a little. Above 0.12, watch for colour from nearby objects. In my test, colour from a nearby red shirt started to appear in blond strands at about 0.12. |
| A thin subject has very few core pixels | Lower `core_threshold` to 0.9 to include more pixels. Some may still contain background colour. |
| The core still contains background colour | Raise `core_threshold` to 0.99 to use only pixels that are at least 99% opaque. This can leave a thin subject with very few core pixels. |
| A halo remains along the edge of the core | Increase `core_erode` to 8–16 px to sample farther inside the subject. Colours there may differ from those of nearby strands. |

## Compared with Refine Foreground in ComfyUI-RMBG

![The same RMBG cutout of hair against a blue sky: plain output, with Refine Foreground, and with this node, on teal and on white](media/refine-foreground-comparison.jpg)

The Remove Background (RMBG) node has its own **Refine Foreground** option. In ComfyUI-RMBG 3.5.1, it multiplies the colour of each edge pixel by the mask. Thin strands get darker, but the blue of the sky stays in them, so on white they look grey. This node estimates the colour of the hair instead. The picture uses the same RMBG cutout for all three columns. The Refine Foreground column was made with the function from ComfyUI-RMBG 3.5.1 (`refine_foreground` in `py/AILab_RMBG.py`).

## How it works

After background removal, fine hair or fur can still carry some of the old background colour. Decontaminate Edge Colors corrects the colour without changing the opacity of the strands.

### 1. Clean the transparent pixels

![Hidden RGB in a Qwen-Image RGBA cutout. Grey replaces the purple fill around the hair.](media/how-it-works-step1.jpg)

The node replaces the flat fill in transparent pixels with a background colour estimated from nearby, barely visible pixels.

Even fully transparent pixels store RGB colours. Step 2 uses these colours to estimate the background. If it mistakes a magenta fill for the original background, it can give the hair a green tint.

With `transparent_rgb` set to `auto`, the node replaces the fill only if it's nearly uniform and differs from the colours along the faintest edges. Use `replace` to force replacement or `keep` to preserve the original colours.

### 2. Estimate the foreground colour

![Against teal, the fine strands look less pale after step 2.](media/how-it-works-step2.jpg)

The node recolours semi-transparent pixels with its best estimate of the hair colour.

These pixels can contain a mix of hair and background colours. The node uses opacity and neighbouring colours to separate the two.

With `method` set to `ml` (the default), the node starts with a tiny image and refines both estimates at progressively higher resolutions. `blur_fusion` averages colours over a wide area, then a smaller one. It's faster but less precise.

### 3. Extend the core colour

![The pale fringe along the outer strands turns a darker brown after step 3.](media/how-it-works-step3.jpg)

The node blends colours from the opaque part of the subject (the core) into the edges.

Some strands can still carry the old background colour after step 2. The node checks how closely each edge colour matches a mix of the core colour and the local background. A closer match gives the core colour more weight.

`core_threshold` sets the minimum opacity for pixels in the core. The node shrinks the core by `core_erode` pixels to exclude the rim from its colour samples.

Raising `spill_tolerance` allows a wider range of colours. If you raise it well above the default, a nearby shirt's colour can bleed into the hair.

`max_brighten` limits how bright the replacement can be relative to the core. Raise it to preserve highlights. `strength` controls the overall blend. At 0, the node stops after step 2.

## Parameters

### Colour estimation

| Setting | Default | Options |
|---|---|---|
| `transparent_rgb` | `auto` | In step 1, `auto` replaces the colours in transparent pixels only if they are nearly uniform and differ clearly from barely visible edge pixels. `replace` always replaces those colours with background colours estimated from the edges. `keep` preserves the original colours. Use `keep` for an original photo with a separate mask. |
| `method` | `ml` | In step 2, `ml` estimates the foreground and background colours from neighbouring pixels at several resolutions. `blur_fusion` uses local colour averages for a faster, rougher estimate. |

### Edge correction

In step 3, the node takes colour from the solid part of the subject (the core). It blends this colour with the foreground colour it estimated in step 2.

| Setting | Range | Default | What it controls |
|---|---|---|---|
| `strength` | 0.0–1.0 | 1.0 | At 0.0, the node skips step 3 and keeps the estimate from step 2. At 0.5, it applies half the correction. At 1.0, it applies the full correction. |
| `core_threshold` | 0.5–0.999 | 0.97 | The minimum opacity for a pixel to count as part of the core. At 0.97, pixels must be at least 97% opaque. |
| `core_erode` | 0–32 px | 3 | How many pixels the node removes from the outer edge of the core before it takes colour samples. At 0, it samples right up to the edge. |
| `max_brighten` | 0.5–2.0 | 1.0 | Limits how much the node brightens the core colour before blending. At 1.0, it can use up to the original core brightness. At 0.8, the limit is 80% of that brightness. |
| `spill_tolerance` | 0.01–0.5 | 0.08 | How closely the estimated edge colour must match a mix of the nearby core and background colours. The closer the match, the stronger the correction. Higher values allow a stronger correction even for less exact matches. |

The node measures colour differences for `spill_tolerance` as a distance in RGB. Each channel ranges from 0 to 1, so a distance of 0.08 corresponds to about 20 on a 0–255 scale.

## License

Apache Version 2.0 (see [LICENSE](LICENSE)).
<https://www.apache.org/licenses/LICENSE-2.0>

Reference:

- T. Germer, T. Uelwer, S. Conrad, S. Harmeling. "[Fast Multi-Level Foreground Estimation](https://arxiv.org/abs/2006.14970)". ICPR 2020. Ported to PyTorch from the [PyMatting](https://github.com/pymatting/pymatting) library (MIT License). The original copyright notice is kept in [foreground_ml.py](foreground_ml.py).
- M. Forte. "[Approximate Fast Foreground Colour Estimation](https://doi.org/10.1109/ICIP42928.2021.9506164)". ICIP 2021 ([reference code](https://github.com/Photoroom/fast-foreground-estimation)). Reimplemented from the paper.

## Photo credits

- Steps in "How it works": [street photo of a red-haired woman](https://www.shutterstock.com/image-photo/street-photo-young-girl-against-city-1952820865) by Look Studio, Shutterstock. Cutout made with Qwen-Image.
- Demo video and example workflow: [woman in a field](https://www.pexels.com/photo/a-woman-in-black-tank-top-in-the-field-11721681), Pexels, cropped.
- Refine Foreground comparison: [woman under a blue sky](https://www.pexels.com/photo/woman-standing-under-blue-sky-1256888), Pexels, cropped.
