//! Reference-image comparison: silhouette IoU, width profile, aspect, colour, camera fitting.
use crate::glb::Scene;
use crate::img::Rgb;
use crate::raster::{self, Frame};
use rayon::prelude::*;
use serde_json::{json, Value};

pub struct RefImage {
    pub w: usize,
    pub h: usize,
    pub rgb: Vec<u8>,
    pub mask: Vec<bool>,
    pub mask_source: &'static str,
    /// compare outer outlines only: interior holes are filled in both reference and model masks
    pub fill_holes: bool,
}

pub fn load_ref(path: &str, mask_path: Option<&str>, bg_tol: f32) -> Result<RefImage, String> {
    let im = image::open(path).map_err(|e| format!("cannot open reference {path}: {e}"))?.to_rgba8();
    let (w, h) = (im.width() as usize, im.height() as usize);
    let raw = im.into_raw();
    let rgb: Vec<u8> = raw.chunks_exact(4).flat_map(|p| [p[0], p[1], p[2]]).collect();
    let (mut mask, src): (Vec<bool>, &'static str);
    if let Some(mp) = mask_path {
        let m = image::open(mp).map_err(|e| format!("cannot open mask {mp}: {e}"))?.to_luma8();
        if m.width() as usize != w || m.height() as usize != h {
            return Err("mask size must equal reference image size".into());
        }
        mask = m.into_raw().iter().map(|v| *v > 127).collect();
        src = "explicit-mask";
    } else if raw.chunks_exact(4).filter(|p| p[3] < 128).count() * 200 > w * h {
        mask = raw.chunks_exact(4).map(|p| p[3] >= 128).collect();
        src = "alpha";
    } else {
        // background = median colour of the image border
        let mut border: Vec<[u8; 3]> = Vec::new();
        for x in 0..w {
            for y in [0, h - 1] {
                let i = (y * w + x) * 3;
                border.push([rgb[i], rgb[i + 1], rgb[i + 2]]);
            }
        }
        for y in 0..h {
            for x in [0, w - 1] {
                let i = (y * w + x) * 3;
                border.push([rgb[i], rgb[i + 1], rgb[i + 2]]);
            }
        }
        let mut bg = [0f32; 3];
        for k in 0..3 {
            let mut v: Vec<u8> = border.iter().map(|c| c[k]).collect();
            v.sort();
            bg[k] = v[v.len() / 2] as f32;
        }
        mask = rgb
            .chunks_exact(3)
            .map(|p| {
                let d: f32 = (0..3).map(|k| (p[k] as f32 - bg[k]).powi(2)).sum();
                d.sqrt() > bg_tol
            })
            .collect();
        src = "border-colour";
    }
    despeckle(&mut mask, w, h);
    if !mask.iter().any(|m| *m) {
        return Err(format!("reference {path}: no foreground found (try --mask or a different --bg-tol)"));
    }
    Ok(RefImage { w, h, rgb, mask, mask_source: src, fill_holes: false })
}

/// Fill every background region that is not connected to the image border.
pub fn fill_holes(mask: &mut [bool], w: usize, h: usize) {
    let mut outside = vec![false; w * h];
    let mut stack: Vec<usize> = Vec::new();
    for x in 0..w {
        stack.push(x);
        stack.push((h - 1) * w + x);
    }
    for y in 0..h {
        stack.push(y * w);
        stack.push(y * w + w - 1);
    }
    while let Some(i) = stack.pop() {
        if mask[i] || outside[i] {
            continue;
        }
        outside[i] = true;
        let (x, y) = (i % w, i / w);
        if x > 0 { stack.push(i - 1); }
        if x + 1 < w { stack.push(i + 1); }
        if y > 0 { stack.push(i - w); }
        if y + 1 < h { stack.push(i + w); }
    }
    for i in 0..w * h {
        mask[i] = !outside[i];
    }
}

/// Square-kernel dilation (grow = true) or erosion, radius r.
fn morph(mask: &[bool], w: usize, h: usize, r: usize, grow: bool) -> Vec<bool> {
    if r == 0 {
        return mask.to_vec();
    }
    let pass = |src: &[bool], horizontal: bool| -> Vec<bool> {
        let mut out = vec![false; w * h];
        for y in 0..h {
            for x in 0..w {
                let (pos, len) = if horizontal { (x, w) } else { (y, h) };
                let mut v = !grow;
                for k in pos.saturating_sub(r)..=(pos + r).min(len - 1) {
                    let s = if horizontal { src[y * w + k] } else { src[k * w + x] };
                    if s == grow {
                        v = grow;
                        break;
                    }
                }
                out[y * w + x] = v;
            }
        }
        out
    };
    pass(&pass(mask, true), false)
}

/// Build a foreground mask for an illustration/photo on a smooth (possibly graded) background.
/// Background colour is interpolated from the four corner patches; thin lines are removed by
/// opening, gaps closed, interior holes filled and only the largest blob kept.
pub fn make_mask(rgb: &[u8], w: usize, h: usize, tol: f32, open: usize, close: usize, keep_all: bool) -> Vec<bool> {
    let patch = (w.min(h) / 12).max(2);
    let corner = |x0: usize, y0: usize| -> [f32; 3] {
        let mut c = [0f32; 3];
        for k in 0..3 {
            let mut v: Vec<u8> = Vec::new();
            for y in y0..y0 + patch {
                for x in x0..x0 + patch {
                    v.push(rgb[(y * w + x) * 3 + k]);
                }
            }
            v.sort();
            c[k] = v[v.len() / 2] as f32;
        }
        c
    };
    let (c00, c10, c01, c11) = (corner(0, 0), corner(w - patch, 0), corner(0, h - patch), corner(w - patch, h - patch));
    let mut m = vec![false; w * h];
    for y in 0..h {
        for x in 0..w {
            let (u, v) = (x as f32 / (w - 1).max(1) as f32, y as f32 / (h - 1).max(1) as f32);
            let mut d = 0f32;
            for k in 0..3 {
                let bg = (c00[k] * (1.0 - u) + c10[k] * u) * (1.0 - v) + (c01[k] * (1.0 - u) + c11[k] * u) * v;
                d += (rgb[(y * w + x) * 3 + k] as f32 - bg).powi(2);
            }
            m[y * w + x] = d.sqrt() > tol;
        }
    }
    let m = morph(&morph(&m, w, h, open, false), w, h, open, true);
    let mut m = morph(&morph(&m, w, h, close, true), w, h, close, false);
    fill_holes(&mut m, w, h);
    if !keep_all {
        despeckle_frac(&mut m, w, h, 1.0);
    } else {
        despeckle(&mut m, w, h);
    }
    m
}

fn despeckle(mask: &mut [bool], w: usize, h: usize) {
    despeckle_frac(mask, w, h, 0.02)
}

/// Drop connected components smaller than `frac` of the largest one (1.0 keeps only the largest).
fn despeckle_frac(mask: &mut [bool], w: usize, h: usize, frac: f32) {
    let mut label = vec![0u32; w * h];
    let mut sizes = vec![0usize];
    let mut stack = Vec::new();
    for s in 0..w * h {
        if !mask[s] || label[s] != 0 {
            continue;
        }
        let id = sizes.len() as u32;
        sizes.push(0);
        label[s] = id;
        stack.push(s);
        while let Some(i) = stack.pop() {
            sizes[id as usize] += 1;
            let (x, y) = (i % w, i / w);
            let mut push = |j: usize| {
                if mask[j] && label[j] == 0 {
                    label[j] = id;
                    stack.push(j);
                }
            };
            if x > 0 { push(i - 1); }
            if x + 1 < w { push(i + 1); }
            if y > 0 { push(i - w); }
            if y + 1 < h { push(i + w); }
        }
    }
    let keep = (sizes.iter().max().copied().unwrap_or(0) as f32 * frac) as usize;
    for i in 0..w * h {
        if mask[i] && sizes[label[i] as usize] < keep {
            mask[i] = false;
        }
    }
}

#[derive(Clone, Copy)]
struct Fit {
    x0: usize,
    y0: usize,
    bw: usize,
    bh: usize,
    /// sub-pixel alignment refinement (canvas px) and scale multiplier
    dx: f32,
    dy: f32,
    ds: f32,
}

fn bbox(mask: &[bool], w: usize, h: usize) -> Option<Fit> {
    let (mut x0, mut y0, mut x1, mut y1) = (usize::MAX, usize::MAX, 0, 0);
    for y in 0..h {
        for x in 0..w {
            if mask[y * w + x] {
                x0 = x0.min(x);
                x1 = x1.max(x);
                y0 = y0.min(y);
                y1 = y1.max(y);
            }
        }
    }
    (x0 != usize::MAX).then(|| Fit { x0, y0, bw: x1 - x0 + 1, bh: y1 - y0 + 1, dx: 0.0, dy: 0.0, ds: 1.0 })
}

/// Maps a canvas pixel back to a source pixel (bbox-fit, uniform scale, centred).
fn src_px(f: &Fit, n: usize, cx: usize, cy: usize, w: usize, h: usize) -> Option<usize> {
    let pad = n as f32 * 0.04;
    let s = (n as f32 - 2.0 * pad) / f.bw.max(f.bh) as f32 * f.ds;
    let x = (cx as f32 + 0.5 - f.dx - n as f32 * 0.5) / s + f.x0 as f32 + f.bw as f32 * 0.5;
    let y = (cy as f32 + 0.5 - f.dy - n as f32 * 0.5) / s + f.y0 as f32 + f.bh as f32 * 0.5;
    if x < 0.0 || y < 0.0 || x >= w as f32 || y >= h as f32 {
        return None;
    }
    Some(y as usize * w + x as usize)
}

fn canvas_mask(mask: &[bool], w: usize, h: usize, n: usize) -> Option<(Vec<bool>, Fit)> {
    let f = bbox(mask, w, h)?;
    Some((canvas_with(mask, w, h, n, &f), f))
}

fn canvas_with(mask: &[bool], w: usize, h: usize, n: usize, f: &Fit) -> Vec<bool> {
    let f = *f;
    let mut out = vec![false; n * n];
    for cy in 0..n {
        for cx in 0..n {
            if let Some(i) = src_px(&f, n, cx, cy, w, h) {
                out[cy * n + cx] = mask[i];
            }
        }
    }
    out
}

/// Boundary-tolerant IoU on square canvases: a disagreeing pixel is forgiven when the other
/// mask is set within 1 px, so resampling jitter along edges does not cap the score.
fn iou(a: &[bool], b: &[bool]) -> f32 {
    let n = (a.len() as f64).sqrt() as usize;
    let near = |m: &[bool], x: usize, y: usize| -> bool {
        for yy in y.saturating_sub(1)..=(y + 1).min(n - 1) {
            for xx in x.saturating_sub(1)..=(x + 1).min(n - 1) {
                if m[yy * n + xx] {
                    return true;
                }
            }
        }
        false
    };
    let mut i = 0u32;
    let mut u = 0u32;
    for y in 0..n {
        for x in 0..n {
            let (p, q) = (a[y * n + x], b[y * n + x]);
            if p || q {
                u += 1;
                if (p && q) || (p && near(b, x, y)) || (q && near(a, x, y)) {
                    i += 1;
                }
            }
        }
    }
    if u == 0 { 0.0 } else { i as f32 / u as f32 }
}

/// Per-band (10 bands, bottom to top) mean width and horizontal centre offset, in units of bbox height.
fn profile(mask: &[bool], w: usize, f: &Fit) -> Vec<(f32, f32)> {
    let mut out = Vec::new();
    for b in 0..10 {
        let ya = f.y0 + f.bh - (f.bh * (b + 1)) / 10;
        let yb = f.y0 + f.bh - (f.bh * b) / 10;
        let (mut cnt, mut sumx, mut rows) = (0f32, 0f32, 0f32);
        for y in ya..yb.max(ya + 1).min(f.y0 + f.bh) {
            rows += 1.0;
            for x in f.x0..f.x0 + f.bw {
                if mask[y * w + x] {
                    cnt += 1.0;
                    sumx += x as f32 + 0.5;
                }
            }
        }
        let width = if rows > 0.0 { cnt / rows / f.bh as f32 } else { 0.0 };
        let cx = if cnt > 0.0 { (sumx / cnt - (f.x0 as f32 + f.bw as f32 * 0.5)) / f.bh as f32 } else { 0.0 };
        out.push((width, cx));
    }
    out
}

fn score_view(scene: &Scene, c: glam::Vec3, r: f32, az: f32, el: f32, fov: f32, size: usize, refc: &[bool], n: usize, fill: bool) -> f32 {
    let cam = raster::orbit(c, r, az, el, fov, size, size);
    let fr = raster::render(scene, &cam);
    let mut mm = fr.mask();
    if fill {
        fill_holes(&mut mm, size, size);
    }
    match canvas_mask(&mm, size, size, n) {
        Some((m, _)) => iou(&m, refc),
        None => 0.0,
    }
}

/// Search azimuth/elevation maximising silhouette IoU against the reference.
/// `az_range` / `el_range` restrict the search (degrees). Filled silhouettes of compact objects are
/// ambiguous, so give the engine what the view label already tells you ("front-right 3/4 from above").
pub fn fit_camera(scene: &Scene, r: &RefImage, fov: f32, az_range: Option<(f32, f32)>, el_range: Option<(f32, f32)>) -> (f32, f32, f32) {
    let ok = |a: f32, e: f32| -> bool {
        let in_az = az_range.map(|(lo, hi)| {
            let d = ((a - lo) % 360.0 + 360.0) % 360.0;
            d <= ((hi - lo) % 360.0 + 360.0) % 360.0 + 1e-3
        });
        in_az.unwrap_or(true) && el_range.map(|(lo, hi)| e >= lo - 1e-3 && e <= hi + 1e-3).unwrap_or(true)
    };
    let n = 96;
    let Some((refc, _)) = canvas_mask(&r.mask, r.w, r.h, n) else { return (0.0, 0.0, 0.0) };
    let (c, rad, _) = raster::bounds(scene);
    let mut cands = Vec::new();
    for a in 0..24 {
        for e in [-30.0, -15.0, 0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0] {
            if ok(a as f32 * 15.0, e) {
                cands.push((a as f32 * 15.0, e));
            }
        }
    }
    if cands.is_empty() {
        // range narrower than the coarse grid: seed with its centre
        let a = az_range.map(|(lo, hi)| (lo + hi) / 2.0).unwrap_or(0.0);
        let e = el_range.map(|(lo, hi)| (lo + hi) / 2.0).unwrap_or(0.0);
        cands.push((a, e));
    }
    let eval = |cands: &[(f32, f32)], size: usize| -> (f32, f32, f32) {
        cands
            .par_iter()
            .map(|(a, e)| (score_view(scene, c, rad, *a, *e, fov, size, &refc, n, r.fill_holes), *a, *e))
            .reduce(|| (-1.0, 0.0, 0.0), |x, y| if y.0 > x.0 || (y.0 == x.0 && (y.1, y.2) < (x.1, x.2)) { y } else { x })
    };
    let (_, a0, e0) = eval(&cands, 128);
    let mut fine = Vec::new();
    for i in -4..=4 {
        for j in -4..=4 {
            let e: f32 = e0 + j as f32 * 2.5;
            if e.abs() <= 90.0 && ok(a0 + i as f32 * 2.5, e) {
                fine.push((a0 + i as f32 * 2.5, e));
            }
        }
    }
    if fine.is_empty() {
        fine.push((a0, e0));
    }
    let (s, a, e) = eval(&fine, 160);
    (((a % 360.0) + 360.0) % 360.0, e, s)
}

fn hex(c: [f32; 3]) -> String {
    format!("#{:02x}{:02x}{:02x}", c[0] as u8, c[1] as u8, c[2] as u8)
}

pub struct CmpOut {
    pub json: Value,
    pub iou: f32,
    pub hints: Vec<String>,
    pub sheet: Rgb,
}

pub fn compare(scene: &Scene, r: &RefImage, az: f32, el: f32, fov: f32) -> Result<CmpOut, String> {
    let size = 512;
    let n = 320;
    let (c, rad, _) = raster::bounds(scene);
    let cam = raster::orbit(c, rad, az, el, fov, size, size);
    let fr: Frame = raster::render(scene, &cam);
    let mut mm = fr.mask();
    if r.fill_holes {
        fill_holes(&mut mm, size, size);
    }
    let (mut mc, mut mf) = canvas_mask(&mm, size, size, n).ok_or("model renders empty from this camera")?;
    let (rc, rf) = canvas_mask(&r.mask, r.w, r.h, n).ok_or("reference mask is empty")?;
    let mut iou_v = iou(&mc, &rc);
    // Small alignment refinement (+-2 px, +-2% scale) so bbox quantisation and a stray
    // protrusion do not dominate the score. Real shape errors are far larger than this.
    let base = mf;
    let mut vars = Vec::new();
    for ds in [0.98f32, 0.99, 1.0, 1.01, 1.02] {
        for ix in -2..=2 {
            for iy in -2..=2 {
                vars.push(Fit { ds, dx: ix as f32, dy: iy as f32, ..base });
            }
        }
    }
    let best = vars
        .par_iter()
        .map(|f| (iou(&canvas_with(&mm, size, size, n, f), &rc), *f))
        .reduce(|| (-1.0, base), |a, b| if b.0 > a.0 { b } else { a });
    if best.0 > iou_v {
        iou_v = best.0;
        mf = best.1;
        mc = canvas_with(&mm, size, size, n, &mf);
    }
    let ar_m = mf.bw as f32 / mf.bh as f32;
    let ar_r = rf.bw as f32 / rf.bh as f32;
    let fill = |m: &[bool], f: &Fit| m.iter().filter(|x| **x).count() as f32 / (f.bw * f.bh) as f32;
    let (fill_m, fill_r) = (fill(&mm, &mf), fill(&r.mask, &rf));
    let pm = profile(&mm, size, &mf);
    let pr = profile(&r.mask, r.w, &rf);

    let mut hints = Vec::new();
    let ar_d = ar_m / ar_r - 1.0;
    if ar_d.abs() > 0.04 {
        hints.push(format!(
            "overall proportion: model silhouette width/height = {:.3}, reference = {:.3} -> model is {:.0}% too {} for its height",
            ar_m, ar_r, ar_d.abs() * 100.0, if ar_d > 0.0 { "wide" } else { "narrow" }
        ));
    }
    let mut bands = Vec::new();
    for b in 0..10 {
        let (wm, cm) = pm[b];
        let (wr, cr) = pr[b];
        bands.push(json!({"band": format!("{}-{}%", b * 10, b * 10 + 10), "model_width": r3(wm), "ref_width": r3(wr), "model_center": r3(cm), "ref_center": r3(cr)}));
        let d = wm - wr;
        if d.abs() > (0.08 * wr).max(0.03) {
            hints.push(format!(
                "height band {}-{}% (0% = bottom): model width {:.2}H vs reference {:.2}H -> make it {} by ~{:.2}H{}",
                b * 10, b * 10 + 10, wm, wr, if d > 0.0 { "narrower" } else { "wider" }, d.abs(),
                if wr < 0.005 { " (reference is EMPTY here: remove geometry)" } else if wm < 0.005 { " (model is EMPTY here: geometry is missing)" } else { "" }
            ));
        }
        let dc = cm - cr;
        if dc.abs() > 0.035 && wm > 0.005 && wr > 0.005 {
            hints.push(format!(
                "height band {}-{}%: model mass is shifted {:.2}H to the image {} of the reference",
                b * 10, b * 10 + 10, dc.abs(), if dc > 0.0 { "right" } else { "left" }
            ));
        }
    }
    if (fill_m - fill_r).abs() > 0.06 {
        hints.push(format!(
            "bbox fill ratio: model {:.2} vs reference {:.2} -> model is too {}",
            fill_m, fill_r, if fill_m > fill_r { "solid/bulky (needs gaps, tapering or thinner members)" } else { "sparse/thin (needs more mass)" }
        ));
    }

    // colour grid (advisory: reference lighting is unknown)
    let alb = fr.albedo_srgb();
    let g = 8;
    let mut cells = Vec::new();
    let mut worst: Vec<(f32, usize, usize, String, String)> = Vec::new();
    let (mut dsum, mut dn) = (0f32, 0f32);
    for gy in 0..g {
        for gx in 0..g {
            let (mut sm, mut sr, mut cnt) = ([0f32; 3], [0f32; 3], 0f32);
            for cy in gy * n / g..(gy + 1) * n / g {
                for cx in gx * n / g..(gx + 1) * n / g {
                    if !(mc[cy * n + cx] && rc[cy * n + cx]) {
                        continue;
                    }
                    let (Some(i), Some(j)) = (src_px(&mf, n, cx, cy, size, size), src_px(&rf, n, cx, cy, r.w, r.h)) else { continue };
                    for k in 0..3 {
                        sm[k] += alb[i * 3 + k] as f32;
                        sr[k] += r.rgb[j * 3 + k] as f32;
                    }
                    cnt += 1.0;
                }
            }
            if cnt < 24.0 {
                continue;
            }
            let m = [sm[0] / cnt, sm[1] / cnt, sm[2] / cnt];
            let rr = [sr[0] / cnt, sr[1] / cnt, sr[2] / cnt];
            let d = (0..3).map(|k| (m[k] - rr[k]).powi(2)).sum::<f32>().sqrt();
            dsum += d;
            dn += 1.0;
            cells.push(json!({"row": gy, "col": gx, "model": hex(m), "ref": hex(rr), "delta": r3(d)}));
            worst.push((d, gy, gx, hex(m), hex(rr)));
        }
    }
    let color_delta = if dn > 0.0 { dsum / dn } else { 0.0 };
    // interior check: the silhouette cannot see what is inside the outline, colour regions can
    worst.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());
    let where_ = |gy: usize, gx: usize| -> String {
        let v = ["top", "upper", "upper-middle", "middle", "middle", "lower-middle", "lower", "bottom"][gy];
        let h = ["far left", "left", "left of centre", "centre", "centre", "right of centre", "right", "far right"][gx];
        format!("{v} / {h}")
    };
    let color_hints: Vec<String> = worst
        .iter()
        .take(6)
        .filter(|w| w.0 > 70.0)
        .map(|w| format!("{} of the view: reference is {} but the model shows {} (delta {:.0}) -> a different part/material is visible there", where_(w.1, w.2), w.4, w.3, w.0))
        .collect();
    let matched = worst.iter().filter(|w| w.0 <= 70.0).count() as f32 / worst.len().max(1) as f32;

    // triptych: reference | model | overlay
    let lit = fr.lit(&cam);
    let mut sheet = Rgb::new(n * 3 + 8, n + 26, [30, 30, 30]);
    for cy in 0..n {
        for cx in 0..n {
            if let Some(j) = src_px(&rf, n, cx, cy, r.w, r.h) {
                sheet.set(cx, cy + 26, [r.rgb[j * 3], r.rgb[j * 3 + 1], r.rgb[j * 3 + 2]]);
            }
            let m = match src_px(&mf, n, cx, cy, size, size) {
                Some(i) => [lit[i * 3], lit[i * 3 + 1], lit[i * 3 + 2]],
                None => [255, 255, 255],
            };
            sheet.set(n + 4 + cx, cy + 26, m);
            let o = match (rc[cy * n + cx], mc[cy * n + cx]) {
                (true, true) => [70, 190, 90],
                (false, true) => [230, 60, 50],
                (true, false) => [50, 110, 240],
                _ => [245, 245, 245],
            };
            sheet.set(2 * n + 8 + cx, cy + 26, o);
        }
    }
    sheet.text(4, 6, "REFERENCE", 2, [255, 255, 255]);
    sheet.text(n + 8, 6, &format!("MODEL AZ={:.0} EL={:.0}", az, el), 2, [255, 255, 255]);
    sheet.text(2 * n + 12, 6, &format!("IOU={:.3} RED=EXTRA BLUE=MISSING", iou_v), 1, [255, 255, 255]);

    let j = json!({
        "camera": {"az": r3(az), "el": r3(el), "fov": fov},
        "mask_source": r.mask_source,
        "silhouette_iou": r3(iou_v),
        "aspect": {"model": r3(ar_m), "ref": r3(ar_r), "delta_pct": r3(ar_d * 100.0)},
        "fill": {"model": r3(fill_m), "ref": r3(fill_r)},
        "width_profile": bands,
        "color": {"mean_delta_rgb": r3(color_delta), "region_match": r3(matched), "hints": color_hints, "cells": cells,
                  "note": "8x8 grid, model albedo vs reference colour. region_match = share of cells within delta 70. Lighting shifts values, so read it as: is the right part in the right place?"},
        "hints": hints,
    });
    Ok(CmpOut { json: j, iou: iou_v, hints, sheet })
}

pub fn r3(x: f32) -> f64 {
    ((x as f64) * 1000.0).round() / 1000.0
}
