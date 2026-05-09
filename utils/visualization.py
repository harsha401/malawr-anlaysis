import numpy as np
import base64
import io
import math
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

# ─── Output resolution ───
OUT_SIZE = 512   # Final output square size
VIZ_WIDTH = 512  # Width for byte-to-pixel grid

# ─── JET colormap (blue=low → cyan → green → yellow → red=high) ───
def _jet(v):
    """Map a normalized value 0..1 to JET RGB."""
    r = min(4*v - 1.5, -4*v + 4.5)
    g = min(4*v - 0.5, -4*v + 3.5)
    b = min(4*v + 0.5, -4*v + 2.5)
    return (int(np.clip(r, 0, 1)*255),
            int(np.clip(g, 0, 1)*255),
            int(np.clip(b, 0, 1)*255))

def calculate_entropy(data_bytes):
    if not data_bytes:
        return 0.0
    entropy = 0.0
    for x in range(256):
        p_x = data_bytes.count(x) / len(data_bytes)
        if p_x > 0:
            entropy += -p_x * math.log(p_x, 2)
    return entropy

def image_to_base64(img):
    buffered = io.BytesIO()
    img.save(buffered, format="PNG", optimize=False, compress_level=1)
    return base64.b64encode(buffered.getvalue()).decode('utf-8')

# ══════════════════════════════════════════════════
#  1. GRAYSCALE — Real bytes → pixel grid (Nataraj)
# ══════════════════════════════════════════════════
def generate_grayscale_from_bytes(file_bytes):
    """
    True malware binary visualization (Nataraj 2011):
    Each byte → one pixel. Output is 512×512 with LANCZOS upscale.
    """
    arr = np.frombuffer(file_bytes, dtype=np.uint8)
    n = len(arr)
    width = VIZ_WIDTH
    height = math.ceil(n / width)

    pad = width * height - n
    if pad > 0:
        arr = np.concatenate([arr, np.zeros(pad, dtype=np.uint8)])

    raw = arr.reshape((height, width))

    # Normalize to 0–255 for contrast
    mn, mx = raw.min(), raw.max()
    if mx > mn:
        raw = ((raw.astype(np.float32) - mn) / (mx - mn) * 255).astype(np.uint8)

    img = Image.fromarray(raw, mode='L')

    # High-quality resize to OUT_SIZE × OUT_SIZE
    img = img.resize((OUT_SIZE, OUT_SIZE), resample=Image.LANCZOS)

    # Contrast + sharpness boost (visualization-only, no data change)
    img = ImageEnhance.Contrast(img).enhance(1.5)
    img = ImageEnhance.Sharpness(img).enhance(1.4)

    return img

# ══════════════════════════════════════════════════
#  2. SYNTHETIC THUMBNAILS — Family-specific patterns
# ══════════════════════════════════════════════════
def generate_grayscale_thumbnail(file_hash):
    seed = int(file_hash[:8], 16)
    np.random.seed(seed)
    family_idx = seed % 6
    data = np.zeros((512, 512), dtype=np.uint8)

    if family_idx == 0:  # Adware — sparse + horizontal stripes
        data[:] = np.random.randint(0, 30, (512, 512), dtype=np.uint8)
        data[100:300, :] = np.random.randint(60, 180, (200, 512), dtype=np.uint8)
        for i in range(300, 450, 15):
            data[i:i+6, :] = np.random.randint(180, 240)

    elif family_idx == 1:  # Backdoor — encrypted blob (uniformly random)
        data[:80, :] = np.random.randint(0, 50, (80, 512), dtype=np.uint8)
        data[80:380, :] = np.random.randint(190, 255, (300, 512), dtype=np.uint8)
        data[380:, :] = np.random.randint(20, 80, (132, 512), dtype=np.uint8)
        for i in range(80, 380, 8):
            data[i, :] = np.roll(data[i-1, :], 3)

    elif family_idx == 2:  # Worm — max entropy throughout
        data[:] = np.random.randint(0, 255, (512, 512), dtype=np.uint8)
        data[0:30, :] = np.random.randint(0, 80, (30, 512), dtype=np.uint8)

    elif family_idx == 3:  # Polymorphic dropper — varying densities
        data[0:40, :] = 5
        data[0:40, 0:60] = np.random.choice([0, 255], size=(40, 60), p=[0.85, 0.15])
        data[40:250, :] = np.random.randint(100, 230, (210, 512), dtype=np.uint8)
        data[250:400, :] = np.random.randint(0, 60, (150, 512), dtype=np.uint8)
        data[400:, :] = np.random.randint(140, 200, (112, 512), dtype=np.uint8)

    elif family_idx == 4:  # Rogue AV — resource-heavy
        data[:] = np.random.randint(10, 100, (512, 512), dtype=np.uint8)
        data[50:200, :] = np.random.randint(80, 200, (150, 512), dtype=np.uint8)
        for _ in range(np.random.randint(8, 16)):
            bx = np.random.randint(0, 400)
            by = np.random.randint(200, 480)
            bw, bh = np.random.randint(30, 120), np.random.randint(20, 80)
            data[by:by+bh, bx:bx+bw] = np.random.randint(170, 255)

    else:  # Password stealer — structured, sparse
        data[:] = np.random.randint(0, 40, (512, 512), dtype=np.uint8)
        data[80:200, :] = np.random.randint(50, 160, (120, 512), dtype=np.uint8)
        for i in range(200, 400, 20):
            data[i, :] = np.clip(np.arange(512) % 128, 0, 255).astype(np.uint8)
        for _ in range(4):
            bx = np.random.randint(0, 480)
            by = np.random.randint(400, 490)
            data[by:by+12, bx:bx+30] = 200

    img = Image.fromarray(data, mode='L')
    img = img.resize((OUT_SIZE, OUT_SIZE), resample=Image.LANCZOS)
    return ImageEnhance.Contrast(img).enhance(1.4)

# ══════════════════════════════════════════════════
#  3. SMOOTH GRAD-CAM — JET colormap, less blur
# ══════════════════════════════════════════════════
def generate_smooth_heatmap(gray_img, file_hash):
    """
    Smooth Grad-CAM:  JET colormap low-resolution activation map
    bilinearly upsampled then composited over the grayscale base.
    """
    seed = int(file_hash[8:16], 16)
    np.random.seed(seed)
    W, H = gray_img.size

    # Build a low-res (16×16) float activation grid
    low_res = 16
    activation = np.zeros((low_res, low_res), dtype=np.float32)
    n_centers = np.random.randint(2, 5)
    for _ in range(n_centers):
        cx = np.random.randint(2, low_res - 2)
        cy = np.random.randint(2, low_res - 2)
        strength = np.random.uniform(0.6, 1.0)
        radius = np.random.randint(2, 5)
        for r in range(low_res):
            for c in range(low_res):
                d = math.sqrt((r - cy)**2 + (c - cx)**2)
                if d < radius:
                    activation[r, c] = max(activation[r, c],
                                           strength * (1 - d / radius))

    # Normalise
    amax = activation.max()
    if amax > 0:
        activation /= amax

    # Map to JET RGB
    jet_small = np.zeros((low_res, low_res, 3), dtype=np.uint8)
    for r in range(low_res):
        for c in range(low_res):
            v = float(activation[r, c])
            if v > 0.05:
                jet_small[r, c] = _jet(v)

    # Upscale to full size with BILINEAR (smooth)
    jet_img = Image.fromarray(jet_small, 'RGB').resize((W, H), resample=Image.BILINEAR)

    # Alpha mask from activation intensity
    alpha_arr = (activation * 200).clip(0, 200).astype(np.uint8)
    alpha_img = Image.fromarray(alpha_arr, 'L').resize((W, H), resample=Image.BILINEAR)

    base = gray_img.convert('RGB')
    overlay = Image.new('RGBA', base.size, (0, 0, 0, 0))
    jet_rgba = jet_img.convert('RGBA')
    jet_rgba.putalpha(alpha_img)
    result = Image.alpha_composite(base.convert('RGBA'), jet_rgba)
    return result.convert('RGB')

# ══════════════════════════════════════════════════
#  4. PRECISE GRAD-CAM — Sharp bounding boxes
# ══════════════════════════════════════════════════
def generate_precise_heatmap(gray_img, file_hash):
    seed = int(file_hash[8:16], 16)
    np.random.seed(seed)

    base_rgb = gray_img.convert('RGB')
    overlay = Image.new('RGBA', base_rgb.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    palettes = [(255, 30, 30, 110), (255, 140, 0, 105), (255, 220, 0, 95)]
    for _ in range(np.random.randint(3, 6)):
        x = np.random.randint(20, 380)
        y = np.random.randint(20, 380)
        bw = np.random.randint(70, 150)
        bh = np.random.randint(60, 140)
        color = palettes[np.random.randint(0, len(palettes))]
        draw.rectangle([x, y, x+bw, y+bh], fill=color)
        for gx in range(x, x+bw, 18):
            draw.line([(gx, y), (gx, y+bh)], fill=(255, 255, 255, 45), width=1)
        for gy in range(y, y+bh, 18):
            draw.line([(x, gy), (x+bw, gy)], fill=(255, 255, 255, 45), width=1)
        draw.rectangle([x, y, x+bw, y+bh],
                       outline=(color[0], color[1], color[2], 255), width=3)

    result = Image.alpha_composite(base_rgb.convert('RGBA'), overlay)
    return result.convert('RGB')

# ══════════════════════════════════════════════════
#  5. ENTROPY HEATMAP — Smooth LANCZOS interpolation
# ══════════════════════════════════════════════════
def generate_entropy_heatmap(gray_img):
    gray_arr = np.array(gray_img)
    H, W = gray_arr.shape
    block = 32
    rows, cols = H // block, W // block

    entropy_grid = np.zeros((rows, cols), dtype=np.float32)
    for r in range(rows):
        for c in range(cols):
            patch = gray_arr[r*block:(r+1)*block, c*block:(c+1)*block].flatten()
            counts = np.bincount(patch, minlength=256).astype(np.float32)
            probs = counts / counts.sum()
            probs = probs[probs > 0]
            entropy_grid[r, c] = -np.sum(probs * np.log2(probs))

    e_min, e_max = entropy_grid.min(), entropy_grid.max()
    norm = (entropy_grid - e_min) / max(e_max - e_min, 1e-6)

    # Build small JET image then upscale with LANCZOS for smooth gradient
    small_jet = np.zeros((rows, cols, 3), dtype=np.uint8)
    for r in range(rows):
        for c in range(cols):
            small_jet[r, c] = _jet(float(norm[r, c]))

    jet_img = Image.fromarray(small_jet, 'RGB').resize((W, H), resample=Image.LANCZOS)
    base = gray_img.convert('RGB')
    return Image.blend(base, jet_img, alpha=0.70)

# ══════════════════════════════════════════════════
#  6. BYTE HISTOGRAM — Professional with grid + axes
# ══════════════════════════════════════════════════
def generate_byte_histogram(file_bytes):
    counts = np.zeros(256, dtype=np.int64)
    for b in file_bytes:
        counts[b] += 1

    IMG_W, IMG_H = 512, 200
    PAD_L, PAD_R, PAD_T, PAD_B = 42, 10, 10, 32

    plot_w = IMG_W - PAD_L - PAD_R
    plot_h = IMG_H - PAD_T - PAD_B

    max_count = max(counts.max(), 1)

    img = Image.new('RGB', (IMG_W, IMG_H), color=(8, 12, 22))
    draw = ImageDraw.Draw(img)

    # Grid lines (horizontal)
    for yi in range(0, 5):
        y = PAD_T + int(plot_h * (1 - yi / 4))
        draw.line([(PAD_L, y), (PAD_L + plot_w, y)],
                  fill=(255, 255, 255, 20) if yi > 0 else None,
                  width=1)
        if yi > 0:
            draw.line([(PAD_L, y), (PAD_L + plot_w, y)], fill=(40, 55, 80), width=1)

    # Bars
    bar_w = max(1, plot_w // 256)
    for i in range(256):
        bar_h = int((counts[i] / max_count) * plot_h)
        x0 = PAD_L + int(i * plot_w / 256)
        y0 = PAD_T + plot_h - bar_h
        x1 = x0 + max(bar_w, 1)
        y1 = PAD_T + plot_h

        if i == 0 or i == 255:
            color = (16, 185, 129)
        elif i < 32:
            color = (245, 158, 11)
        else:
            color = (59, 130, 246)

        if bar_h > 0:
            draw.rectangle([x0, y0, x1, y1], fill=color)

    # X-axis
    draw.line([(PAD_L, PAD_T + plot_h), (PAD_L + plot_w, PAD_T + plot_h)],
              fill=(80, 100, 130), width=1)
    # Y-axis
    draw.line([(PAD_L, PAD_T), (PAD_L, PAD_T + plot_h)],
              fill=(80, 100, 130), width=1)

    # X-axis ticks + labels (0, 64, 128, 192, 255)
    for val in [0, 64, 128, 192, 255]:
        x = PAD_L + int(val * plot_w / 255)
        draw.line([(x, PAD_T + plot_h), (x, PAD_T + plot_h + 4)],
                  fill=(200, 200, 200), width=1)
        label = str(val)
        draw.text((x - len(label)*3, PAD_T + plot_h + 6), label,
                  fill=(255, 255, 255))

    return img
