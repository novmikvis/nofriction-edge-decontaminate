# PyTorch port of estimate_foreground_ml from PyMatting
# (https://github.com/pymatting/pymatting, pymatting/foreground/estimate_foreground_ml.py).
# Method: T. Germer, T. Uelwer, S. Conrad, S. Harmeling, "Fast Multi-Level Foreground
# Estimation", ICPR 2020, https://arxiv.org/abs/2006.14970
#
# Changes from the original: torch instead of numba, batched, runs on any torch device.
# The per-pixel Gauss-Seidel sweep in raster order is replaced by a red-black
# (checkerboard) sweep, so results are close to PyMatting but not bit-identical.
#
# The original code is licensed as follows:
#
# MIT License
#
# Copyright (c) 2020 PyMatting
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

import math

import torch
import torch.nn.functional as F


def _resize_nearest(x, h, w):
    """Nearest-neighbour resize with PyMatting's index rule: src = dst * size_src // size_dst."""
    hs, ws = x.shape[-2:]
    iy = torch.arange(h, device=x.device) * hs // h
    ix = torch.arange(w, device=x.device) * ws // w
    return x[..., iy.clamp(max=hs - 1), :][..., ix.clamp(max=ws - 1)]


def _neighbours(x):
    """Left, right, up and down neighbours with edge clamping."""
    p = F.pad(x, (1, 1, 1, 1), mode="replicate")
    return p[..., 1:-1, :-2], p[..., 1:-1, 2:], p[..., :-2, 1:-1], p[..., 2:, 1:-1]


def estimate_foreground_ml(image, alpha, regularization=1e-5, n_small_iterations=10,
                           n_big_iterations=2, small_size=32, gradient_weight=1.0):
    """image: (N, C, H, W) in [0, 1], alpha: (N, 1, H, W) in [0, 1]. Returns the foreground (N, C, H, W)."""
    image = image.float()
    alpha = alpha.float()
    n, c, h0, w0 = image.shape

    fg_w = (alpha > 0.9).float()
    bg_w = (alpha < 0.1).float()
    fg_mean = (image * fg_w).sum((2, 3), keepdim=True) / (fg_w.sum((2, 3), keepdim=True) + 1e-5)
    bg_mean = (image * bg_w).sum((2, 3), keepdim=True) / (bg_w.sum((2, 3), keepdim=True) + 1e-5)
    fg = fg_mean.expand(n, c, 1, 1).contiguous()
    bg = bg_mean.expand(n, c, 1, 1).contiguous()

    n_levels = max(1, math.ceil(math.log2(max(w0, h0))))
    for level in range(n_levels + 1):
        w = round(w0 ** (level / n_levels))
        h = round(h0 ** (level / n_levels))
        img = _resize_nearest(image, h, w)
        a0 = _resize_nearest(alpha, h, w)
        fg = _resize_nearest(fg, h, w)
        bg = _resize_nearest(bg, h, w)
        a1 = 1.0 - a0

        da = [regularization + gradient_weight * (a0 - nb).abs() for nb in _neighbours(a0)]
        da_sum = sum(da)
        a00 = a0 * a0 + da_sum
        a11 = a1 * a1 + da_sum
        a01 = a0 * a1
        inv_det = 1.0 / (a00 * a11 - a01 * a01)
        b0_img = a0 * img
        b1_img = a1 * img

        yy = torch.arange(h, device=image.device).view(h, 1)
        xx = torch.arange(w, device=image.device).view(1, w)
        red = ((yy + xx) % 2 == 0).view(1, 1, h, w)

        n_iter = n_small_iterations if (w <= small_size and h <= small_size) else n_big_iterations
        for _ in range(n_iter):
            for mask in (red, ~red):
                b0 = b0_img + sum(d * nb for d, nb in zip(da, _neighbours(fg)))
                b1 = b1_img + sum(d * nb for d, nb in zip(da, _neighbours(bg)))
                fg_new = (inv_det * (a11 * b0 - a01 * b1)).clamp(0, 1)
                bg_new = (inv_det * (a00 * b1 - a01 * b0)).clamp(0, 1)
                fg = torch.where(mask, fg_new, fg)
                bg = torch.where(mask, bg_new, bg)

    return fg
