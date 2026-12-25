"""Inference math extracted from the local v11/v12 research pipeline."""

import numpy as np

SLICES = [(0, 60), (60, 348), (348, 476)]


def features(patches):
    # High pass within each window, then pool stationary statistics across 64x64 tiles.
    n, s, _, _ = patches.shape
    a = patches.astype("float32").transpose(0, 3, 1, 2)
    a = np.pad(a, ((0, 0), (0, 0), (1, 1), (1, 1)), mode="reflect")
    d = a[:, :, 1:-1, 1:-1] - 0.25 * (
        a[:, :, 2:, 1:-1] + a[:, :, :-2, 1:-1] + a[:, :, 1:-1, 2:] + a[:, :, 1:-1, :-2]
    )
    t = s // 64
    d = (
        d.reshape(n, 3, t, 64, t, 64)
        .transpose(0, 1, 2, 4, 3, 5)
        .reshape(n, 3, t * t, 64, 64)
    )
    residual = np.tanh(d / 3.0)

    def mean(v):
        return v.mean(axis=(-1, -2))

    norm = np.sqrt(mean(residual**2) + 0.0005)
    q = residual / norm[..., None, None]
    stat = [mean(q[:, i] * q[:, j]) for i, j in [(0, 1), (1, 2), (0, 2)]]
    for x in [d.mean(1), d[:, 0] - d[:, 1], d[:, 2] - d[:, 1]]:
        for scale in (1.0, 3.0, 8.0):
            z = np.tanh(x / scale)
            e = mean(z * z) + 0.0001
            stat.extend([np.sqrt(e), mean(abs(z)) / np.sqrt(e), mean(z**4) / e])
    stat = np.stack(stat, axis=-1)
    local = np.concatenate([stat.mean(1), stat.std(1)], 1)
    y = residual.mean(1)
    chrom = residual[:, 1] - 0.5 * (residual[:, 0] + residual[:, 2])
    w = np.hanning(64).astype("float32")
    corr = []
    spect = []
    fine = []
    for x in [y, chrom]:
        X = np.fft.rfft2(x * w[:, None] * w[None, :], axes=(-2, -1))
        power = (X.real**2 + X.imag**2) / 580
        power /= power.mean(axis=(-1, -2), keepdims=True) + 0.0001
        pool = np.log1p(power * 2).mean(1)
        p = power.mean(1)
        c = np.fft.irfft2(p, s=(64, 64), axes=(-2, -1))
        c /= c[:, :1, :1] + 0.001
        c = np.roll(c, 8, axis=2)[:, :9, :17].reshape(n, -1)
        corr.append(c[:, 9:])
        sym = (pool[:, 1:33, :32] + pool[:, :31:-1, :32]) / 2
        spect.append(sym.reshape(n, 8, 4, 8, 4).mean((2, 4)).reshape(n, -1))
        hi = sym - 0.25 * (
            np.roll(sym, 1, 1)
            + np.roll(sym, -1, 1)
            + np.roll(sym, 1, 2)
            + np.roll(sym, -1, 2)
        )
        fine.append(hi[:, 1:-1, 1:-1].reshape(n, -1))
    blocks = [
        local,
        np.concatenate(corr, 1),
        np.concatenate(spect, 1),
        np.concatenate(fine, 1),
    ]
    return np.concatenate(blocks, axis=1).astype("float64")


def kernel(parts, spec):
    return np.exp(
        -spec["gamma"]
        * sum(w * d for d, w in zip(parts, spec["mix"]))
        / sum(spec["mix"])
    )


def squash(z):
    # Only a display transform. The classifier's boundary is margin 0.
    return 1 / (1 + np.exp(-2 * np.clip(z, -100, 100)))


def grid(im):
    w, h = im.size
    if min(w, h) < 128 or max(w, h) / min(w, h) > 12:
        raise ValueError("短边至少 128 像素，长宽比须在 12 倍以内")
    s = 256 if min(w, h) >= 256 else 128
    nx, ny = (5, 3) if w >= h else (3, 5)
    coords = [
        (round(u * (w - s)), round(v * (h - s)))
        for v in np.linspace(0.03, 0.97, ny)
        for u in np.linspace(0.03, 0.97, nx)
    ]
    out = features(
        np.stack([np.asarray(im.crop((x, y, x + s, y + s))) for x, y in coords])
    )[:, :476]
    assert out.shape == (15, 476) and np.isfinite(out).all()
    return out


def encode(x, mu, sd):
    t = np.clip((x - mu) / sd, -5, 5)
    parts = []
    for start, end in SLICES[:3]:
        b = t[..., start:end]
        parts.append(
            b / np.sqrt(np.sum(b * b, axis=-1, keepdims=True) + 0.10 * (end - start))
        )
    return np.concatenate(parts, axis=-1)


def parts(u, v):
    out = []
    for start, end in SLICES[:3]:
        x = u[:, start:end]
        y = v[:, start:end]
        out.append((x * x).sum(1)[:, None] + (y * y).sum(1)[None, :] - 2 * x @ y.T)
    return out


def pool(x, mode):
    if mode == "mean":
        return x.mean(1)
    if mode == "trim":
        return np.sort(x, axis=1)[:, 2:-2].mean(1)
    if mode == "median_mix":
        return 0.5 * x.mean(1) + 0.5 * np.median(x, axis=1)
    raise ValueError(mode)


def classify(bundle, x):
    spec, m = bundle
    v = encode(x, m["mu"], m["sd"])
    return squash(
        kernel(parts(v, m["support"]), spec) @ m["dual"] + float(m["bias"].item())
    )


def score12(bundle, x):
    spec = bundle[0]
    main = pool(x, spec["pool"])
    omit = np.stack(
        [pool(np.delete(x, i, axis=1), spec["pool"]) for i in range(15)], axis=1
    )
    flat = np.concatenate([main[:, None], x, omit], 1)
    return classify(bundle, flat.reshape(-1, 476)).reshape(len(x), 31)
