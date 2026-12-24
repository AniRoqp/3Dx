//! Deterministic CPU rasterizer: albedo, depth, normal and part-id buffers.
use crate::geom::Aabb;
use crate::glb::Scene;
use glam::{Mat4, Vec3};

pub struct Camera {
    pub view: Mat4,
    pub proj: Mat4,
    pub w: usize,
    pub h: usize,
}

pub const VIEWS: [(&str, f32, f32); 8] = [
    ("front", 0.0, 0.0),
    ("right", 90.0, 0.0),
    ("back", 180.0, 0.0),
    ("left", -90.0, 0.0),
    ("top", 0.0, 90.0),
    ("bottom", 0.0, -90.0),
    ("iso", 35.0, 25.0),
    ("iso_back", 215.0, 25.0),
];

pub fn view_angles(name: &str) -> Option<(f32, f32)> {
    VIEWS.iter().find(|v| v.0 == name).map(|v| (v.1, v.2))
}

/// Bounding sphere used for auto-framing: bbox center + max vertex distance.
pub fn bounds(scene: &Scene) -> (Vec3, f32, Aabb) {
    let mut bb = Aabb::empty();
    for p in &scene.parts {
        bb.union(&Aabb::of(&p.tris));
    }
    let c = bb.center();
    let mut r = 0f32;
    for p in &scene.parts {
        for t in &p.tris {
            for v in t {
                r = r.max((*v - c).length());
            }
        }
    }
    (c, r.max(1e-6), bb)
}

/// Orbit camera. az: 0 = from +Z (front), 90 = from +X (right). el: degrees up.
/// fov: vertical field of view in degrees, 0 = orthographic. The bounding sphere
/// is always framed with a 5% margin, so renders are zoom-independent.
pub fn orbit(center: Vec3, radius: f32, az: f32, el: f32, fov: f32, w: usize, h: usize) -> Camera {
    let (a, e) = (az.to_radians(), el.to_radians());
    let dir = Vec3::new(a.sin() * e.cos(), e.sin(), a.cos() * e.cos());
    let up = if el.abs() > 89.9 { -Vec3::new(a.sin(), 0.0, a.cos()) * el.signum() } else { Vec3::Y };
    let aspect = w as f32 / h as f32;
    let margin = 1.05;
    let (dist, proj);
    if fov > 0.0 {
        let half_v = (fov.to_radians() * 0.5).min(1.4);
        let half_h = (half_v.tan() * aspect).atan();
        let half = half_v.min(half_h);
        dist = radius * margin / half.sin();
        let near = (dist - radius * 1.01).max(dist * 1e-3);
        proj = Mat4::perspective_rh(half_v * 2.0, aspect, near, dist + radius * 1.01);
    } else {
        dist = radius * 3.0;
        let hh = radius * margin / aspect.min(1.0);
        proj = Mat4::orthographic_rh(-hh * aspect, hh * aspect, -hh, hh, dist - radius * 1.01, dist + radius * 1.01);
    }
    let eye = center + dir * dist;
    Camera { view: Mat4::look_at_rh(eye, center, up), proj, w, h }
}

pub struct Frame {
    pub w: usize,
    pub h: usize,
    /// linear view-space distance along the view axis; INFINITY = background
    pub depth: Vec<f32>,
    pub part: Vec<u32>,
    pub normal: Vec<Vec3>,
    pub albedo: Vec<[f32; 3]>,
}

pub const BG: u32 = u32::MAX;

pub fn render(scene: &Scene, cam: &Camera) -> Frame {
    let (w, h) = (cam.w, cam.h);
    let n = w * h;
    let mut f = Frame {
        w,
        h,
        depth: vec![f32::INFINITY; n],
        part: vec![BG; n],
        normal: vec![Vec3::ZERO; n],
        albedo: vec![[0.0; 3]; n],
    };
    for (pi, part) in scene.parts.iter().enumerate() {
        for (ti, t) in part.tris.iter().enumerate() {
            let mut sx = [0f32; 3];
            let mut sy = [0f32; 3];
            let mut zv = [0f32; 3];
            let mut iw = [0f32; 3];
            let mut ok = true;
            for k in 0..3 {
                let v = cam.view.transform_point3(t[k]);
                let c = cam.proj * v.extend(1.0);
                if c.w <= 1e-7 {
                    ok = false;
                    break;
                }
                sx[k] = (c.x / c.w * 0.5 + 0.5) * w as f32;
                sy[k] = (0.5 - c.y / c.w * 0.5) * h as f32;
                zv[k] = -v.z;
                iw[k] = 1.0 / c.w;
            }
            if !ok {
                continue;
            }
            let area = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (sy[1] - sy[0]);
            if area.abs() < 1e-9 {
                continue;
            }
            let x0 = sx.iter().cloned().fold(f32::INFINITY, f32::min).floor().max(0.0) as usize;
            let x1 = (sx.iter().cloned().fold(f32::NEG_INFINITY, f32::max).ceil() as isize).min(w as isize - 1);
            let y0 = sy.iter().cloned().fold(f32::INFINITY, f32::min).floor().max(0.0) as usize;
            let y1 = (sy.iter().cloned().fold(f32::NEG_INFINITY, f32::max).ceil() as isize).min(h as isize - 1);
            if x1 < 0 || y1 < 0 {
                continue;
            }
            let face_n = (t[1] - t[0]).cross(t[2] - t[0]).normalize_or_zero();
            let vn = part.normals.as_ref().map(|n| n[ti]);
            let inv_area = 1.0 / area;
            for y in y0..=y1 as usize {
                let py = y as f32 + 0.5;
                for x in x0..=x1 as usize {
                    let px = x as f32 + 0.5;
                    let w0 = ((sx[1] - px) * (sy[2] - py) - (sx[2] - px) * (sy[1] - py)) * inv_area;
                    let w1 = ((sx[2] - px) * (sy[0] - py) - (sx[0] - px) * (sy[2] - py)) * inv_area;
                    let w2 = 1.0 - w0 - w1;
                    if w0 < 0.0 || w1 < 0.0 || w2 < 0.0 {
                        continue;
                    }
                    let (b0, b1, b2) = (w0 * iw[0], w1 * iw[1], w2 * iw[2]);
                    let s = b0 + b1 + b2;
                    let z = (b0 * zv[0] + b1 * zv[1] + b2 * zv[2]) / s;
                    let i = y * w + x;
                    if z < f.depth[i] {
                        f.depth[i] = z;
                        f.part[i] = pi as u32;
                        f.albedo[i] = part.colors[ti];
                        let mut nn = match &vn {
                            Some(v) => ((v[0] * b0 + v[1] * b1 + v[2] * b2) / s).normalize_or_zero(),
                            None => face_n,
                        };
                        if nn == Vec3::ZERO {
                            nn = face_n;
                        }
                        f.normal[i] = nn;
                    }
                }
            }
        }
    }
    f
}

pub fn srgb(x: f32) -> u8 {
    let x = x.clamp(0.0, 1.0);
    let y = if x <= 0.003_130_8 { 12.92 * x } else { 1.055 * x.powf(1.0 / 2.4) - 0.055 };
    (y * 255.0 + 0.5) as u8
}

impl Frame {
    pub fn mask(&self) -> Vec<bool> {
        self.part.iter().map(|p| *p != BG).collect()
    }

    /// Lit preview with part/depth outlines; white background.
    pub fn lit(&self, cam: &Camera) -> Vec<u8> {
        let inv = cam.view.inverse();
        let right = inv.transform_vector3(Vec3::X);
        let up = inv.transform_vector3(Vec3::Y);
        let back = inv.transform_vector3(Vec3::Z);
        let l = (right * -0.45 + up * 0.6 + back * 0.66).normalize();
        let (dmin, dmax) = self.depth_range();
        let dthr = (dmax - dmin).max(1e-9) * 0.03;
        let mut out = vec![255u8; self.w * self.h * 3];
        for y in 0..self.h {
            for x in 0..self.w {
                let i = y * self.w + x;
                let mut edge = false;
                for (dx, dy) in [(1usize, 0usize), (0, 1)] {
                    if x + dx < self.w && y + dy < self.h {
                        let j = (y + dy) * self.w + x + dx;
                        if self.part[i] != self.part[j]
                            || (self.part[i] != BG && (self.depth[i] - self.depth[j]).abs() > dthr)
                        {
                            edge = true;
                        }
                    }
                }
                if self.part[i] == BG && !edge {
                    continue;
                }
                let mut c = [0.0f32; 3];
                if self.part[i] != BG {
                    let n = self.normal[i];
                    let sh = 0.32 + 0.68 * n.dot(l).max(0.0);
                    for k in 0..3 {
                        c[k] = self.albedo[i][k] * sh;
                    }
                }
                let e = if edge { 0.35 } else { 1.0 };
                for k in 0..3 {
                    out[i * 3 + k] = (srgb(c[k]) as f32 * e) as u8;
                }
                if self.part[i] == BG {
                    out[i * 3..i * 3 + 3].copy_from_slice(&[60, 60, 60]);
                }
            }
        }
        out
    }

    pub fn albedo_srgb(&self) -> Vec<u8> {
        let mut out = vec![255u8; self.w * self.h * 3];
        for i in 0..self.w * self.h {
            if self.part[i] != BG {
                for k in 0..3 {
                    out[i * 3 + k] = srgb(self.albedo[i][k]);
                }
            }
        }
        out
    }

    pub fn depth_range(&self) -> (f32, f32) {
        let mut lo = f32::INFINITY;
        let mut hi = f32::NEG_INFINITY;
        for d in &self.depth {
            if d.is_finite() {
                lo = lo.min(*d);
                hi = hi.max(*d);
            }
        }
        (lo, hi)
    }

    /// Near = bright, far = dark, background = black.
    pub fn depth_img(&self) -> Vec<u8> {
        let (lo, hi) = self.depth_range();
        let span = (hi - lo).max(1e-9);
        let mut out = vec![0u8; self.w * self.h * 3];
        for i in 0..self.w * self.h {
            if self.depth[i].is_finite() {
                let v = (255.0 - (self.depth[i] - lo) / span * 205.0) as u8;
                out[i * 3..i * 3 + 3].copy_from_slice(&[v, v, v]);
            }
        }
        out
    }

    pub fn normal_img(&self) -> Vec<u8> {
        let mut out = vec![0u8; self.w * self.h * 3];
        for i in 0..self.w * self.h {
            if self.part[i] != BG {
                for k in 0..3 {
                    out[i * 3 + k] = ((self.normal[i][k] * 0.5 + 0.5) * 255.0) as u8;
                }
            }
        }
        out
    }

    pub fn parts_img(&self) -> Vec<u8> {
        let mut out = vec![0u8; self.w * self.h * 3];
        for i in 0..self.w * self.h {
            if self.part[i] != BG {
                out[i * 3..i * 3 + 3].copy_from_slice(&part_color(self.part[i]));
            }
        }
        out
    }
}

pub fn part_color(i: u32) -> [u8; 3] {
    let h = (i as f32 * 0.618_034).fract() * 6.0;
    let v = if i % 2 == 0 { 1.0 } else { 0.72 };
    let x = 1.0 - (h % 2.0 - 1.0).abs();
    let (r, g, b) = match h as u32 {
        0 => (1.0, x, 0.0),
        1 => (x, 1.0, 0.0),
        2 => (0.0, 1.0, x),
        3 => (0.0, x, 1.0),
        4 => (x, 0.0, 1.0),
        _ => (1.0, 0.0, x),
    };
    let f = |c: f32| ((0.25 + 0.75 * c) * v * 255.0) as u8;
    [f(r), f(g), f(b)]
}
