"""Cut a product out of its white studio photo."""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage


def cut(image, size=240):
    """Returns the product with a see-through background, trimmed, and whether it was a studio photo at all."""
    image = image.convert('RGB'); a = np.asarray(image, np.float32); h, w, _ = a.shape
    dark = 255 - a.min(2)                                               # 0 is pure white
    edge = np.concatenate([dark[0], dark[-1], dark[:, 0], dark[:, -1]])
    if np.mean(edge < 12) < .55: return image, False                    # a room or a model: keep it whole, like a print
    paper = ndimage.binary_opening(dark < 9, iterations=1) | (dark < 4)
    spots, _ = ndimage.label(paper)
    outside = np.unique(np.concatenate([spots[0], spots[-1], spots[:, 0], spots[:, -1]])); outside = outside[outside > 0]
    big = np.flatnonzero(np.bincount(spots.ravel()) > .0012 * h * w); big = big[big > 0]
    holes = [s for s in big if s not in outside and dark[spots == s].mean() < 2.6]       # through a chair's arms
    away = np.isin(spots, np.concatenate([outside, holes]).astype(int))
    solid = ~away; solid = ndimage.binary_opening(solid, iterations=1) | (solid & (dark > 40))
    parts, n = ndimage.label(solid)
    if n > 1:                                                           # crumbs left by the JPEG
        area = np.bincount(parts.ravel()); area[0] = 0; solid = np.isin(parts, np.flatnonzero(area > .004 * area.max()))
    if solid.mean() < .01: return image, False
    soft = np.asarray(Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8)), np.float32) / 255
    alpha = np.clip((soft - .35) / .5, 0, 1)
    rim = np.clip(dark / 26, 0, 1); near = ndimage.binary_dilation(away, iterations=2) & solid
    alpha = np.where(near, np.minimum(alpha, np.maximum(rim, .25)), alpha)      # let the white fringe fade out
    clean = np.where(near[..., None], np.clip((a - 255 * (1 - alpha[..., None])) / np.maximum(alpha[..., None], .2), 0, 255), a)
    out = Image.fromarray(np.dstack([clean, alpha * 255]).astype(np.uint8), 'RGBA')
    ys, xs = np.nonzero(alpha > .1); out = out.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    out.thumbnail((size, size), Image.LANCZOS); return out, True
