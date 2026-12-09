#!/usr/bin/env python3
"""Shared measurements for the Phase 02.1 pipeline.

Kept in one place so the selector, the refiner and the gates all agree on what
"a character frame" means: the silhouette, the compact low-saturation stone mass
that is the club head, the lower-body pivot, and the weapon's cohesion.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

# outline colour of the chosen art direction (near-black brown)
OUTLINE_RGB = (42, 32, 24)

# stone club head: low saturation, mid value, compact blob
STONE = {"sat_max": 55, "val_min": 45, "val_max": 215, "area_min": 120, "compact_min": 0.30}


def load_rgba(path):
    return np.asarray(Image.open(path).convert("RGBA"), np.uint8)


def mask_of(a, thr=127):
    return a[..., 3] > thr


def iou(a, b):
    inter = np.logical_and(a, b).sum()
    union = np.logical_or(a, b).sum()
    return float(inter / union) if union else 0.0


def weapon_blob(a, m):
    """Largest compact low-saturation blob -> the stone club head, or None."""
    hsv = np.asarray(Image.fromarray(a[..., :3], "RGB").convert("HSV"), np.int16)
    cand = m & (hsv[..., 1] < STONE["sat_max"]) & (hsv[..., 2] > STONE["val_min"]) \
        & (hsv[..., 2] < STONE["val_max"])
    lab, n = ndimage.label(cand)
    best = None
    for i in range(1, n + 1):
        blob = lab == i
        area = int(blob.sum())
        if area < STONE["area_min"]:
            continue
        ys, xs = np.nonzero(blob)
        w, h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        compact = area / float(w * h)
        if compact < STONE["compact_min"]:
            continue
        if best is None or area > best["area"]:
            best = {"label": i, "area": area, "compact": round(compact, 3),
                    "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
                    "centroid": [float(xs.mean()), float(ys.mean())]}
    return best


def weapon_mask(a):
    """Boolean mask of the stone club head chosen by weapon_blob()."""
    m = mask_of(a)
    wb = weapon_blob(a, m)
    if wb is None:
        return None
    hsv = np.asarray(Image.fromarray(a[..., :3], "RGB").convert("HSV"), np.int16)
    cand = m & (hsv[..., 1] < STONE["sat_max"]) & (hsv[..., 2] > STONE["val_min"])         & (hsv[..., 2] < STONE["val_max"])
    lab, _ = ndimage.label(cand)
    return lab == wb["label"]


def disk(radius):
    y, x = np.ogrid[-radius:radius + 1, -radius:radius + 1]
    return x * x + y * y <= radius * radius


def body_core(mask, radius=4):
    """The bulk of the body, with thin structures (weapons, straps, poles) removed.

    A lying character is short and wide; a standing one is tall and narrow. That
    comparison only works on the body: a longbow or a spear keeps the *silhouette*
    tall even when the character is flat on the ground, which is exactly the case
    that broke the first death gate (medieval_archer). A morphological opening with
    a small disc removes everything thinner than the torso, so the measurement is
    weapon-agnostic without needing to recognise the weapon.
    """
    opened = ndimage.binary_opening(mask, disk(radius))
    lab, n = ndimage.label(opened)
    if n == 0:
        return None
    sizes = ndimage.sum(opened, lab, range(1, n + 1))
    core = lab == (1 + int(np.argmax(sizes)))
    ys, xs = np.nonzero(core)
    if len(ys) == 0:
        return None
    h = int(ys.max() - ys.min() + 1)
    w = int(xs.max() - xs.min() + 1)
    return {"height": h, "width": w, "aspect": round(w / float(h), 3),
            "share_of_silhouette": round(float(core.sum() / mask.sum()), 3),
            "ground": int(ys.max())}


def frame_metrics(a):
    m = mask_of(a)
    if not m.any():
        return None
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1)) if n else np.array([0.0])
    rows, cols = np.where(m.any(axis=1))[0], np.where(m.any(axis=0))[0]
    band_start = rows[0] + int(0.55 * (rows[-1] - rows[0]))
    band = m[band_start: rows[-1] + 1]
    pivot = float(np.nonzero(band)[1].mean()) if band.any() else float(cols.mean())
    wb = weapon_blob(a, m)
    if wb is not None:
        # is the stone mass part of the body component, or a floating island?
        main_label = 1 + int(np.argmax(sizes))
        wb["separate_component"] = int(lab[int(wb["centroid"][1]), int(wb["centroid"][0])]) != main_label
        wb["main_label"] = int(main_label)
    return {"mask": m, "labels": lab, "components": int(n),
            "largest_share": float(sizes.max() / m.sum()),
            "biggest": int(1 + int(np.argmax(sizes))),
            "height": int(rows[-1] - rows[0] + 1), "width": int(cols[-1] - cols[0] + 1),
            "top": int(rows[0]), "ground": int(rows[-1]), "pivot": pivot, "weapon": wb}


def hist_similarity(a, b, bins=8):
    """Bhattacharyya overlap of the two images' colour histograms (0..1)."""
    def hist(x):
        m = mask_of(x)
        px = x[..., :3][m]
        if px.size == 0:
            return np.zeros(bins ** 3)
        idx = (px // (256 // bins)).astype(np.int32)
        flat = idx[:, 0] * bins * bins + idx[:, 1] * bins + idx[:, 2]
        h = np.bincount(flat, minlength=bins ** 3).astype(np.float64)
        return h / h.sum()
    ha, hb = hist(a), hist(b)
    return float(np.sqrt(ha * hb).sum())


def normalise_for_compare(a, height=192, cell=256, ground_margin=6):
    """Same registration the refiner uses, so two images can be compared."""
    met = frame_metrics(a)
    if met is None:
        return np.zeros((cell, cell, 4), np.uint8)
    scale = height / float(met["height"])
    crop = a[met["top"]:met["ground"] + 1]
    nw, nh = max(1, round(crop.shape[1] * scale)), max(1, round(crop.shape[0] * scale))
    small = np.asarray(Image.fromarray(crop, "RGBA").resize((nw, nh), Image.LANCZOS), np.uint8)
    canvas = np.zeros((cell, cell, 4), np.uint8)
    x = int(round(cell / 2 - met["pivot"] * scale))
    y = cell - ground_margin - nh
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(cell, x + nw), min(cell, y + nh)
    if x1 > x0 and y1 > y0:
        canvas[y0:y1, x0:x1] = small[y0 - y:y1 - y, x0 - x:x1 - x]
    return canvas


def flatten(a, bg=(238, 234, 226)):
    base = np.full(a.shape[:2] + (3,), bg, np.uint8)
    m = mask_of(a)
    base[m] = a[..., :3][m]
    return base
