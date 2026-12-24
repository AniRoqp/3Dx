//! Geometry kernel: AABB, BVH (ray + closest point), mesh statistics, thickness, convex hull.
use glam::Vec3;
use std::collections::HashMap;

#[derive(Clone, Copy, Debug)]
pub struct Aabb {
    pub min: Vec3,
    pub max: Vec3,
}

impl Aabb {
    pub fn empty() -> Self {
        Aabb { min: Vec3::splat(f32::INFINITY), max: Vec3::splat(f32::NEG_INFINITY) }
    }
    pub fn grow(&mut self, p: Vec3) {
        self.min = self.min.min(p);
        self.max = self.max.max(p);
    }
    pub fn union(&mut self, o: &Aabb) {
        self.min = self.min.min(o.min);
        self.max = self.max.max(o.max);
    }
    pub fn size(&self) -> Vec3 {
        self.max - self.min
    }
    pub fn center(&self) -> Vec3 {
        (self.max + self.min) * 0.5
    }
    pub fn of(tris: &[[Vec3; 3]]) -> Self {
        let mut b = Aabb::empty();
        for t in tris {
            for p in t {
                b.grow(*p);
            }
        }
        b
    }
    pub fn dist_to_point(&self, p: Vec3) -> f32 {
        let d = (self.min - p).max(p - self.max).max(Vec3::ZERO);
        d.length()
    }
    pub fn overlaps(&self, o: &Aabb, tol: f32) -> bool {
        (0..3).all(|k| self.min[k] - tol <= o.max[k] && o.min[k] - tol <= self.max[k])
    }
    fn ray(&self, o: Vec3, inv: Vec3, tmax: f32) -> bool {
        let t1 = (self.min - o) * inv;
        let t2 = (self.max - o) * inv;
        let lo = t1.min(t2);
        let hi = t1.max(t2);
        let tn = lo.x.max(lo.y).max(lo.z).max(0.0);
        let tf = hi.x.min(hi.y).min(hi.z).min(tmax);
        tn <= tf
    }
}

struct Node {
    bb: Aabb,
    left: u32,
    right: u32,
    start: u32,
    count: u32,
}

pub struct Bvh {
    nodes: Vec<Node>,
    pub tris: Vec<[Vec3; 3]>,
}

impl Bvh {
    pub fn build(src: &[[Vec3; 3]]) -> Self {
        let mut tris = src.to_vec();
        let mut nodes = Vec::with_capacity(tris.len() / 2 + 1);
        let n = tris.len();
        Self::rec(&mut nodes, &mut tris, 0, n);
        Bvh { nodes, tris }
    }

    fn rec(nodes: &mut Vec<Node>, tris: &mut [[Vec3; 3]], start: usize, end: usize) -> u32 {
        let bb = Aabb::of(&tris[start..end]);
        let id = nodes.len() as u32;
        nodes.push(Node { bb, left: 0, right: 0, start: start as u32, count: (end - start) as u32 });
        if end - start > 4 {
            let s = bb.size();
            let ax = if s.x >= s.y && s.x >= s.z { 0 } else if s.y >= s.z { 1 } else { 2 };
            let mid = (start + end) / 2;
            tris[start..end].select_nth_unstable_by(mid - start, |a, b| {
                let ca = a[0][ax] + a[1][ax] + a[2][ax];
                let cb = b[0][ax] + b[1][ax] + b[2][ax];
                ca.partial_cmp(&cb).unwrap_or(std::cmp::Ordering::Equal)
            });
            let l = Self::rec(nodes, tris, start, mid);
            let r = Self::rec(nodes, tris, mid, end);
            let nd = &mut nodes[id as usize];
            nd.left = l;
            nd.right = r;
            nd.count = 0;
        }
        id
    }

    /// Nearest hit along ray (t in (tmin, tmax)).
    pub fn ray(&self, o: Vec3, d: Vec3, tmin: f32, tmax: f32) -> Option<f32> {
        let mut best = tmax;
        let mut hit = false;
        self.walk_ray(o, d, &mut |t, _| {
            if t > tmin && t < best {
                best = t;
                hit = true;
            }
            best
        }, tmax);
        hit.then_some(best)
    }

    /// All hits along the ray, sorted, as (t, entering). Hits on a shared edge are de-duplicated.
    pub fn hits(&self, o: Vec3, d: Vec3) -> Vec<(f32, bool)> {
        let mut v: Vec<(f32, bool)> = Vec::new();
        self.walk_ray(o, d, &mut |t, e| {
            if t > 0.0 {
                v.push((t, e));
            }
            f32::INFINITY
        }, f32::INFINITY);
        v.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));
        let scale = self.nodes.first().map(|n| n.bb.size().length()).unwrap_or(1.0);
        v.dedup_by(|b, a| a.1 == b.1 && (b.0 - a.0).abs() < scale * 1e-6);
        v
    }

    /// How many solids contain p (signed crossing count; works for merged, overlapping solids).
    fn winding_along(&self, p: Vec3, d: Vec3) -> i32 {
        self.hits(p, d).iter().map(|(_, e)| if *e { -1 } else { 1 }).sum()
    }

    pub fn winding(&self, p: Vec3) -> i32 {
        const DIRS: [Vec3; 3] = [
            Vec3::new(0.5412, 0.7071, 0.4553),
            Vec3::new(-0.6731, 0.3113, 0.6708),
            Vec3::new(0.2297, -0.5831, -0.7792),
        ];
        let mut w = [self.winding_along(p, DIRS[0]), self.winding_along(p, DIRS[1]), self.winding_along(p, DIRS[2])];
        w.sort();
        w[1]
    }

    /// Point-in-solid test (median of 3 signed-crossing rays).
    pub fn inside(&self, p: Vec3) -> bool {
        self.winding(p) >= 1
    }

    fn walk_ray(&self, o: Vec3, d: Vec3, f: &mut dyn FnMut(f32, bool) -> f32, tmax0: f32) {
        if self.nodes.is_empty() {
            return;
        }
        let inv = Vec3::new(1.0 / d.x, 1.0 / d.y, 1.0 / d.z);
        let mut tmax = tmax0;
        let mut stack = vec![0u32];
        while let Some(i) = stack.pop() {
            let n = &self.nodes[i as usize];
            if !n.bb.ray(o, inv, tmax) {
                continue;
            }
            if n.count > 0 {
                for t in &self.tris[n.start as usize..(n.start + n.count) as usize] {
                    if let Some((tt, e)) = ray_tri(o, d, t) {
                        tmax = f(tt, e);
                    }
                }
            } else {
                stack.push(n.left);
                stack.push(n.right);
            }
        }
    }

    /// Distance from p to the surface, early-out bounded by `max_d`.
    pub fn closest(&self, p: Vec3, max_d: f32) -> f32 {
        if self.nodes.is_empty() {
            return max_d;
        }
        let mut best = max_d;
        let mut stack = vec![0u32];
        while let Some(i) = stack.pop() {
            let n = &self.nodes[i as usize];
            if n.bb.dist_to_point(p) >= best {
                continue;
            }
            if n.count > 0 {
                for t in &self.tris[n.start as usize..(n.start + n.count) as usize] {
                    let d = (closest_on_tri(p, t) - p).length();
                    if d < best {
                        best = d;
                    }
                }
            } else {
                let (l, r) = (n.left, n.right);
                let dl = self.nodes[l as usize].bb.dist_to_point(p);
                let dr = self.nodes[r as usize].bb.dist_to_point(p);
                if dl < dr {
                    stack.push(r);
                    stack.push(l);
                } else {
                    stack.push(l);
                    stack.push(r);
                }
            }
        }
        best
    }
}

/// Returns (t, entering): entering = the ray hits the front (outward) side of the triangle.
fn ray_tri(o: Vec3, d: Vec3, t: &[Vec3; 3]) -> Option<(f32, bool)> {
    let e1 = t[1] - t[0];
    let e2 = t[2] - t[0];
    let p = d.cross(e2);
    let det = e1.dot(p);
    if det.abs() < 1e-12 {
        return None;
    }
    let inv = 1.0 / det;
    let s = o - t[0];
    let u = s.dot(p) * inv;
    if !(0.0..=1.0).contains(&u) {
        return None;
    }
    let q = s.cross(e1);
    let v = d.dot(q) * inv;
    if v < 0.0 || u + v > 1.0 {
        return None;
    }
    Some((e2.dot(q) * inv, det > 0.0))
}

pub fn closest_on_tri(p: Vec3, t: &[Vec3; 3]) -> Vec3 {
    let (a, b, c) = (t[0], t[1], t[2]);
    let ab = b - a;
    let ac = c - a;
    let ap = p - a;
    let d1 = ab.dot(ap);
    let d2 = ac.dot(ap);
    if d1 <= 0.0 && d2 <= 0.0 {
        return a;
    }
    let bp = p - b;
    let d3 = ab.dot(bp);
    let d4 = ac.dot(bp);
    if d3 >= 0.0 && d4 <= d3 {
        return b;
    }
    let vc = d1 * d4 - d3 * d2;
    if vc <= 0.0 && d1 >= 0.0 && d3 <= 0.0 {
        return a + ab * (d1 / (d1 - d3));
    }
    let cp = p - c;
    let d5 = ab.dot(cp);
    let d6 = ac.dot(cp);
    if d6 >= 0.0 && d5 <= d6 {
        return c;
    }
    let vb = d5 * d2 - d1 * d6;
    if vb <= 0.0 && d2 >= 0.0 && d6 <= 0.0 {
        return a + ac * (d2 / (d2 - d6));
    }
    let va = d3 * d6 - d5 * d4;
    if va <= 0.0 && (d4 - d3) >= 0.0 && (d5 - d6) >= 0.0 {
        return b + (c - b) * ((d4 - d3) / ((d4 - d3) + (d5 - d6)));
    }
    let denom = 1.0 / (va + vb + vc);
    a + ab * (vb * denom) + ac * (vc * denom)
}

#[derive(Clone, Debug)]
pub struct Stats {
    pub bb: Aabb,
    pub tris: usize,
    pub degenerate: usize,
    pub area: f64,
    /// signed volume (meaningful only when watertight)
    pub volume: f64,
    pub watertight: bool,
    pub boundary_edges: usize,
    pub nonmanifold_edges: usize,
    pub inverted: bool,
    /// volume centroid when watertight, else area centroid
    pub centroid: Vec3,
}

pub fn stats(tris: &[[Vec3; 3]], scene_diag: f32) -> Stats {
    let bb = Aabb::of(tris);
    let q = (scene_diag * 1e-5).max(1e-9);
    let key = |p: Vec3| -> (i64, i64, i64) {
        ((p.x / q).round() as i64, (p.y / q).round() as i64, (p.z / q).round() as i64)
    };
    let mut ids: HashMap<(i64, i64, i64), u32> = HashMap::new();
    let mut edges: HashMap<(u32, u32), (u32, u32)> = HashMap::new(); // (forward, backward) counts
    let mut area = 0f64;
    let mut vol = 0f64;
    let mut vc = [0f64; 3];
    let mut ac = [0f64; 3];
    let mut degenerate = 0;
    let o = bb.center();
    for t in tris {
        let mut v = [0u32; 3];
        for k in 0..3 {
            let n = ids.len() as u32;
            v[k] = *ids.entry(key(t[k])).or_insert(n);
        }
        let a = (t[1] - t[0]).cross(t[2] - t[0]).length() as f64 * 0.5;
        if v[0] == v[1] || v[1] == v[2] || v[0] == v[2] || a <= 0.0 {
            degenerate += 1;
            continue;
        }
        area += a;
        let (p0, p1, p2) = (t[0] - o, t[1] - o, t[2] - o);
        let sv = p0.dot(p1.cross(p2)) as f64 / 6.0;
        vol += sv;
        let c = (p0 + p1 + p2) / 3.0;
        let c4 = (p0 + p1 + p2) / 4.0;
        for k in 0..3 {
            ac[k] += c[k] as f64 * a;
            vc[k] += c4[k] as f64 * sv;
        }
        for k in 0..3 {
            let (a, b) = (v[k], v[(k + 1) % 3]);
            if a < b {
                edges.entry((a, b)).or_insert((0, 0)).0 += 1;
            } else {
                edges.entry((b, a)).or_insert((0, 0)).1 += 1;
            }
        }
    }
    let mut boundary = 0;
    let mut nonmanifold = 0;
    for (_, (f, b)) in &edges {
        // closed <=> every edge is used as often forward as backward (the surface has no boundary).
        // This also accepts merged solids whose faces coincide (an edge shared 2+2 times).
        if f + b == 1 {
            boundary += 1;
        } else if f != b {
            nonmanifold += 1;
        }
    }
    let watertight = boundary == 0 && nonmanifold == 0 && area > 0.0;
    let centroid = if watertight && vol.abs() > 1e-18 {
        o + Vec3::new((vc[0] / vol) as f32, (vc[1] / vol) as f32, (vc[2] / vol) as f32)
    } else if area > 0.0 {
        o + Vec3::new((ac[0] / area) as f32, (ac[1] / area) as f32, (ac[2] / area) as f32)
    } else {
        o
    };
    Stats {
        bb,
        tris: tris.len(),
        degenerate,
        area,
        volume: vol,
        watertight,
        boundary_edges: boundary,
        nonmanifold_edges: nonmanifold,
        inverted: watertight && vol < 0.0,
        centroid,
    }
}

#[derive(Clone, Debug, Default)]
pub struct Thickness {
    pub min: f32,
    pub p05: f32,
    pub median: f32,
    /// share of samples whose inward ray never hit anything (open / single-sided surface)
    pub open_ratio: f32,
    pub samples: usize,
}

/// Inward ray-cast wall thickness on area-stratified surface samples.
pub fn thickness(bvh: &Bvh, inverted: bool, scene_diag: f32, max_samples: usize) -> Thickness {
    let tris = &bvh.tris;
    let areas: Vec<f32> = tris.iter().map(|t| (t[1] - t[0]).cross(t[2] - t[0]).length() * 0.5).collect();
    let total: f32 = areas.iter().sum();
    if total <= 0.0 {
        return Thickness::default();
    }
    let n = max_samples.min(tris.len().max(64) * 4).max(1);
    let step = total / n as f32;
    let eps = scene_diag * 1e-4;
    let mut out = Vec::with_capacity(n);
    let mut open = 0usize;
    let mut acc = 0f32;
    let mut next = step * 0.5;
    let mut k = 0u32;
    for (t, a) in tris.iter().zip(&areas) {
        acc += a;
        while next <= acc {
            next += step;
            k += 1;
            // low-discrepancy barycentric jitter
            let r1 = (k as f32 * 0.754_877_7).fract();
            let r2 = (k as f32 * 0.569_840_3).fract();
            let (u, v) = if r1 + r2 > 1.0 { (1.0 - r1, 1.0 - r2) } else { (r1, r2) };
            let c = (t[0] + t[1] + t[2]) / 3.0;
            // pull 20% toward the centroid so samples stay off shared edges
            let p = (t[0] + (t[1] - t[0]) * u + (t[2] - t[0]) * v) * 0.8 + c * 0.2;
            let mut nrm = (t[1] - t[0]).cross(t[2] - t[0]).normalize_or_zero();
            if nrm == Vec3::ZERO {
                continue;
            }
            if inverted {
                nrm = -nrm;
            }
            // a sample on a face buried inside another merged solid is not on the real surface
            if bvh.winding(p + nrm * eps) >= 1 {
                continue;
            }
            // walk inward until we leave the union of solids
            let mut depth = 1;
            let mut found = None;
            for (t, entering) in bvh.hits(p - nrm * eps, -nrm) {
                depth += if entering { 1 } else { -1 };
                if depth <= 0 {
                    found = Some(t);
                    break;
                }
            }
            match found {
                Some(d) => out.push(d + eps),
                None => open += 1,
            }
        }
    }
    let samples = out.len() + open;
    if out.is_empty() {
        return Thickness { open_ratio: 1.0, samples, ..Default::default() };
    }
    out.sort_by(|a, b| a.partial_cmp(b).unwrap());
    Thickness {
        min: out[0],
        p05: out[(out.len() as f32 * 0.05) as usize],
        median: out[out.len() / 2],
        open_ratio: open as f32 / samples as f32,
        samples,
    }
}

/// 2D convex hull (monotone chain), CCW.
pub fn hull2(mut pts: Vec<[f32; 2]>) -> Vec<[f32; 2]> {
    pts.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    pts.dedup();
    if pts.len() < 3 {
        return pts;
    }
    let cross = |o: [f32; 2], a: [f32; 2], b: [f32; 2]| (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    let mut h: Vec<[f32; 2]> = Vec::new();
    for pass in 0..2 {
        let start = h.len();
        let it: Box<dyn Iterator<Item = &[f32; 2]>> = if pass == 0 { Box::new(pts.iter()) } else { Box::new(pts.iter().rev()) };
        for p in it {
            while h.len() >= start + 2 && cross(h[h.len() - 2], h[h.len() - 1], *p) <= 0.0 {
                h.pop();
            }
            h.push(*p);
        }
        h.pop();
    }
    h
}

/// Signed distance of p to a CCW convex polygon boundary: positive inside.
pub fn hull_margin(h: &[[f32; 2]], p: [f32; 2]) -> f32 {
    let mut m = f32::INFINITY;
    for i in 0..h.len() {
        let a = h[i];
        let b = h[(i + 1) % h.len()];
        let e = [b[0] - a[0], b[1] - a[1]];
        let l = (e[0] * e[0] + e[1] * e[1]).sqrt().max(1e-12);
        let d = (e[0] * (p[1] - a[1]) - e[1] * (p[0] - a[0])) / l;
        m = m.min(d);
    }
    m
}

#[cfg(test)]
mod tests {
    use super::*;

    fn cube(min: Vec3, max: Vec3) -> Vec<[Vec3; 3]> {
        let p = |i: usize| Vec3::new(if i & 1 == 0 { min.x } else { max.x }, if i & 2 == 0 { min.y } else { max.y }, if i & 4 == 0 { min.z } else { max.z });
        // outward-facing quads
        let q = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]];
        q.iter().flat_map(|f| [[p(f[0]), p(f[1]), p(f[2])], [p(f[0]), p(f[2]), p(f[3])]]).collect()
    }

    #[test]
    fn cube_stats() {
        let t = cube(Vec3::ZERO, Vec3::new(2.0, 1.0, 0.5));
        let s = stats(&t, 3.0);
        assert!(s.watertight && !s.inverted);
        assert!((s.volume - 1.0).abs() < 1e-5, "volume {}", s.volume);
        assert!((s.area - 7.0).abs() < 1e-5);
        assert!((s.centroid - Vec3::new(1.0, 0.5, 0.25)).length() < 1e-5);
    }

    #[test]
    fn open_box_detected() {
        let mut t = cube(Vec3::ZERO, Vec3::ONE);
        t.truncate(10); // drop one face
        let s = stats(&t, 2.0);
        assert!(!s.watertight);
        assert_eq!(s.boundary_edges, 4);
    }

    #[test]
    fn bvh_queries() {
        let b = Bvh::build(&cube(Vec3::ZERO, Vec3::ONE));
        assert!(b.inside(Vec3::splat(0.5)));
        assert!(!b.inside(Vec3::new(1.5, 0.5, 0.5)));
        assert!((b.closest(Vec3::new(2.0, 0.5, 0.5), 10.0) - 1.0).abs() < 1e-6);
        let t = b.ray(Vec3::new(-1.0, 0.4, 0.6), Vec3::X, 0.0, f32::INFINITY).unwrap();
        assert!((t - 1.0).abs() < 1e-6);
    }

    #[test]
    fn slab_thickness() {
        let b = Bvh::build(&cube(Vec3::ZERO, Vec3::new(1.0, 0.02, 1.0)));
        let th = thickness(&b, false, 1.5, 1000);
        assert!((th.p05 - 0.02).abs() < 1e-3, "p05 {}", th.p05);
        assert_eq!(th.open_ratio, 0.0);
    }

    #[test]
    fn hull_and_margin() {
        let h = hull2(vec![[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.5, 0.5]]);
        assert_eq!(h.len(), 4);
        assert!((hull_margin(&h, [0.5, 0.5]) - 0.5).abs() < 1e-6);
        assert!(hull_margin(&h, [1.5, 0.5]) < 0.0);
    }
}
