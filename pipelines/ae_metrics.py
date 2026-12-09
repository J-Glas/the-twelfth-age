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
    return hist_overlap(a, mask_of(a), b, mask_of(b), bins=bins)


def hist_overlap(a, mask_a, b, mask_b, bins=8):
    """Bhattacharyya overlap of two colour histograms, each restricted to its own mask.

    hist_similarity() compares two whole frames; the anatomy check needs to compare
    two *regions* of the same frame, so the masks are passed in explicitly.
    """
    def hist(x, m):
        px = x[..., :3][m]
        if px.size == 0:
            return np.zeros(bins ** 3)
        idx = (px // (256 // bins)).astype(np.int32)
        flat = idx[:, 0] * bins * bins + idx[:, 1] * bins + idx[:, 2]
        h = np.bincount(flat, minlength=bins ** 3).astype(np.float64)
        return h / h.sum()
    ha, hb = hist(a, mask_a), hist(b, mask_b)
    return float(np.sqrt(ha * hb).sum())


def anatomy(a, head_share=0.26, foot_share=0.10, jaw=(0.14, 0.26)):
    """Head band, jaw band and foot band of one standing frame.

    Records what a reviewer needs in order to see a silhouette the way the game
    will: how wide the head band is against the foot band, how similar their paint
    is, how much skin the head carries and how much warm dark hair sits in the jaw
    band (the beard cue). These are recorded as evidence, never as a gate: two
    accepted units score higher on the head/foot overlap than the two units the
    owner flagged (heavy grey armour is grey at both ends), so a threshold on it
    would measure the palette, not the anatomy. See tests/phase03_anatomy.py.
    """
    m = mask_of(a)
    if not m.any():
        return None
    ys = np.nonzero(m)[0]
    y0, y1 = int(ys.min()), int(ys.max())
    h = y1 - y0 + 1
    def band(lo, hi):
        out = np.zeros_like(m)
        out[y0 + int(lo * h): y0 + int(hi * h) + 1] = True
        return out & m

    head, foot, jawb = band(0.0, head_share), band(1.0 - foot_share, 1.0), band(jaw[0], jaw[1])

    def width(b):
        cols = np.nonzero(b.any(axis=0))[0]
        return int(cols.max() - cols.min() + 1) if len(cols) else 0

    def skin(b):
        px = a[..., :3].astype(np.int16)[b]
        if px.size == 0:
            return 0.0
        r, g, bl = px[:, 0], px[:, 1], px[:, 2]
        hit = (r > 140) & (r > g + 12) & (g > bl) & (r - bl > 30) & (r < 250)
        return float(hit.sum() / len(px))

    def hair(b):
        """Warm dark brown: beard or hair, as opposed to skin or steel."""
        px = a[..., :3].astype(np.int16)[b]
        if px.size == 0:
            return 0.0
        r, g, bl = px[:, 0], px[:, 1], px[:, 2]
        hit = (45 <= r) & (r <= 175) & (20 <= g) & (g <= 120) & (bl <= 90) \
            & (r > g + 8) & (g > bl) & (r - bl > 30)
        return float(hit.sum() / len(px))

    hw, fw = width(head), width(foot)
    return {"head_width": hw, "foot_width": fw,
            "head_over_foot": round(hw / float(max(1, fw)), 3),
            "head_foot_colour_overlap": round(hist_overlap(a, head, a, foot), 4),
            "head_skin_frac": round(skin(head), 4),
            "jaw_hair_frac": round(hair(jawb), 4)}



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

def eye_blobs(a, head_share=0.36, min_area=18):
    """Bright low-saturation blobs in the head band - the eye whites of a profile face.

    The art direction asks for a true side elevation with exactly one visible eye
    (docs/ART_BIBLE.md). That is a countable property, so the reference selector can
    prefer a drawing that shows one eye over a drawing that shows two: two eyes mean
    the head has turned towards the camera, whatever the prompt said.
    """
    m = mask_of(a)
    if not m.any():
        return []
    ys = np.nonzero(m)[0]
    y0, y1 = int(ys.min()), int(ys.max())
    band = np.zeros_like(m)
    band[y0: y0 + int(head_share * (y1 - y0 + 1)) + 1] = True
    mx = a[..., :3].max(axis=2).astype(np.int16)
    mn = a[..., :3].min(axis=2).astype(np.int16)
    sat = np.where(mx > 0, (mx - mn) * 255 // np.maximum(mx, 1), 0)
    bright = (mx > 195) & (sat < 70) & band & m
    lab, n = ndimage.label(bright)
    out = []
    for i in range(1, n + 1):
        blob = lab == i
        area = int(blob.sum())
        if area < min_area:
            continue
        bx = float(np.nonzero(blob)[1].mean())
        by = float(np.nonzero(blob)[0].mean())
        out.append({"area": area, "x": round(bx, 1), "y": round(by, 1)})
    out.sort(key=lambda b: -b["area"])
    return out
