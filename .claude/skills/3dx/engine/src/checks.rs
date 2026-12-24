//! Physical / causal analysis and brief-constraint evaluation.
use crate::geom::{self, Aabb, Bvh, Stats, Thickness};
use crate::glb::Scene;
use crate::refcmp::r3;
use glam::Vec3;
use rayon::prelude::*;
use serde_json::{json, Value};

pub struct PartInfo {
    pub name: String,
    pub stats: Stats,
    pub thick: Thickness,
    pub bvh: Bvh,
    samples: Vec<Vec3>,
    edges: Vec<(Vec3, Vec3)>,
}

pub struct Pair {
    pub a: usize,
    pub b: usize,
    pub dist: f32,
    /// fraction of a's samples inside b / b's inside a
    pub a_in_b: f32,
    pub b_in_a: f32,
    /// deepest penetration found
    pub depth: f32,
    pub crossing: bool,
}

pub struct Analysis {
    pub parts: Vec<PartInfo>,
    pub pairs: Vec<Pair>,
    pub bb: Aabb,
    pub diag: f32,
    pub tol: f32,
    pub ground_y: f32,
    pub ground_explicit: bool,
    pub grounded: Vec<bool>,
    pub supported: Vec<bool>,
    pub com: Vec3,
    pub support_points: usize,
    /// >0: COM inside support polygon by this distance; <0 outside; None: degenerate support
    pub stability_margin: Option<f32>,
    pub support_extent: f32,
}

pub struct Issue {
    pub severity: &'static str,
    pub code: &'static str,
    pub message: String,
    pub fix: String,
}

impl Issue {
    pub fn json(&self) -> Value {
        json!({"severity": self.severity, "code": self.code, "message": self.message, "fix": self.fix})
    }
}

fn stride_take<T: Clone>(v: &[T], cap: usize) -> Vec<T> {
    let step = (v.len() / cap.max(1)).max(1);
    v.iter().step_by(step).cloned().collect()
}

pub fn glob(pat: &str, s: &str) -> bool {
    let (p, t): (Vec<char>, Vec<char>) = (pat.chars().collect(), s.chars().collect());
    let (mut i, mut j, mut star, mut mark) = (0, 0, usize::MAX, 0);
    while j < t.len() {
        if i < p.len() && (p[i] == '?' || p[i] == t[j]) {
            i += 1;
            j += 1;
        } else if i < p.len() && p[i] == '*' {
            star = i;
            mark = j;
            i += 1;
        } else if star != usize::MAX {
            i = star + 1;
            mark += 1;
            j = mark;
        } else {
            return false;
        }
    }
    while i < p.len() && p[i] == '*' {
        i += 1;
    }
    i == p.len()
}

pub fn analyze(scene: &Scene, spec: &Value) -> Analysis {
    let mut bb = Aabb::empty();
    for p in &scene.parts {
        bb.union(&Aabb::of(&p.tris));
    }
    let diag = bb.size().length().max(1e-9);
    let tol = spec["tolerance"].as_f64().map(|v| v as f32).unwrap_or(diag * 0.002);
    let parts: Vec<PartInfo> = scene
        .parts
        .par_iter()
        .map(|p| {
            let mut stats = geom::stats(&p.tris, diag);
            let bvh = Bvh::build(&p.tris);
            let thick = geom::thickness(&bvh, stats.inverted, diag, 1500);
            // CSG output is geometrically closed but has T-junctions, so the strict edge test fails.
            // Accept it as a solid when every inward ray hits the far wall.
            if !stats.watertight && thick.samples >= 200 && thick.open_ratio == 0.0 && stats.volume > 0.0 {
                stats.watertight = true;
            }
            let mut verts: Vec<Vec3> = Vec::with_capacity(p.tris.len() * 4);
            let mut edges = Vec::with_capacity(p.tris.len() * 3);
            for t in &p.tris {
                verts.extend_from_slice(t);
                verts.push((t[0] + t[1] + t[2]) / 3.0);
                for k in 0..3 {
                    edges.push((t[k], t[(k + 1) % 3]));
                }
            }
            PartInfo { name: p.name.clone(), stats, thick, bvh, samples: stride_take(&verts, 4000), edges: stride_take(&edges, 3000) }
        })
        .collect();

    let mut cand = Vec::new();
    for a in 0..parts.len() {
        for b in a + 1..parts.len() {
            if parts[a].stats.bb.overlaps(&parts[b].stats.bb, tol * 4.0) {
                cand.push((a, b));
            }
        }
    }
    let pairs: Vec<Pair> = cand
        .par_iter()
        .map(|&(a, b)| {
            let (pa, pb) = (&parts[a], &parts[b]);
            let big = diag;
            let mut dist = big;
            for p in &pa.samples {
                dist = pb.bvh.closest(*p, dist);
            }
            for p in &pb.samples {
                dist = pa.bvh.closest(*p, dist);
            }
            let inside = |x: &PartInfo, y: &PartInfo| -> (f32, f32) {
                if !y.stats.watertight {
                    return (0.0, 0.0);
                }
                let (mut n, mut depth) = (0usize, 0f32);
                for p in &x.samples {
                    if y.stats.bb.dist_to_point(*p) == 0.0 && y.bvh.inside(*p) {
                        let d = y.bvh.closest(*p, big);
                        if d > tol * 0.5 {
                            n += 1;
                            depth = depth.max(d);
                        }
                    }
                }
                (n as f32 / x.samples.len().max(1) as f32, depth)
            };
            let (a_in_b, d1) = inside(pa, pb);
            let (b_in_a, d2) = inside(pb, pa);
            let cross = |x: &PartInfo, y: &PartInfo| -> bool {
                let big = diag;
                x.edges.iter().any(|(p, q)| {
                    let l = (*q - *p).length();
                    if l < tol * 4.0 {
                        return false;
                    }
                    let d = (*q - *p) / l;
                    match y.bvh.ray(*p, d, tol, l - tol) {
                        None => false,
                        // coplanar touching also produces hits: require the edge to really dive into the solid
                        Some(t) if y.stats.watertight => {
                            let q = *p + d * (t + tol * 2.0).min(l);
                            y.bvh.inside(q) && y.bvh.closest(q, big) > tol * 0.5
                        }
                        Some(_) => true,
                    }
                })
            };
            let crossing = cross(pa, pb) || cross(pb, pa);
            Pair { a, b, dist, a_in_b, b_in_a, depth: d1.max(d2), crossing }
        })
        .collect();

    let ground_explicit = spec["ground_y"].is_number();
    let ground_y = spec["ground_y"].as_f64().map(|v| v as f32).unwrap_or(bb.min.y);
    let grounded: Vec<bool> = parts.iter().map(|p| p.stats.bb.min.y <= ground_y + tol).collect();
    let mut supported = grounded.clone();
    loop {
        let mut changed = false;
        for p in &pairs {
            let linked = p.dist <= tol || p.crossing || p.a_in_b > 0.0 || p.b_in_a > 0.0;
            if linked && supported[p.a] != supported[p.b] {
                supported[p.a] = true;
                supported[p.b] = true;
                changed = true;
            }
        }
        if !changed {
            break;
        }
    }

    // centre of mass
    let mut mass = 0f64;
    let mut com = [0f64; 3];
    for p in &parts {
        let dens = density(spec, &p.name);
        let m = dens * if p.stats.watertight { p.stats.volume.abs() } else { p.stats.area * tol as f64 };
        mass += m;
        for k in 0..3 {
            com[k] += p.stats.centroid[k] as f64 * m;
        }
    }
    let com = if mass > 0.0 { Vec3::new((com[0] / mass) as f32, (com[1] / mass) as f32, (com[2] / mass) as f32) } else { bb.center() };
    let mut pts = Vec::new();
    for (i, p) in parts.iter().enumerate() {
        if grounded[i] {
            for t in &p.bvh.tris {
                for v in t {
                    if v.y <= ground_y + tol {
                        pts.push([v.x, v.z]);
                    }
                }
            }
        }
    }
    let support_points = pts.len();
    let hull = geom::hull2(pts);
    let mut ext = 0f32;
    for a in &hull {
        for b in &hull {
            ext = ext.max(((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2)).sqrt());
        }
    }
    let hull_area: f32 = (0..hull.len())
        .map(|i| {
            let (a, b) = (hull[i], hull[(i + 1) % hull.len()]);
            a[0] * b[1] - a[1] * b[0]
        })
        .sum::<f32>()
        .abs()
        * 0.5;
    let stability_margin = if hull.len() >= 3 && hull_area > (tol * 2.0).powi(2) {
        Some(geom::hull_margin(&hull, [com.x, com.z]))
    } else {
        None
    };
    Analysis { parts, pairs, bb, diag, tol, ground_y, ground_explicit, grounded, supported, com, support_points, stability_margin, support_extent: ext }
}

fn density(spec: &Value, name: &str) -> f64 {
    if let Some(m) = spec["densities"].as_object() {
        for (k, v) in m {
            if glob(k, name) {
                return v.as_f64().unwrap_or(1.0);
            }
        }
    }
    1.0
}

fn listed(spec: &Value, key: &str, name: &str) -> bool {
    spec[key].as_array().map(|a| a.iter().any(|v| v.as_str().map(|p| glob(p, name)).unwrap_or(false))).unwrap_or(false)
}

impl Analysis {
    pub fn select(&self, pat: &str) -> Vec<usize> {
        if pat == "$scene" {
            return (0..self.parts.len()).collect();
        }
        (0..self.parts.len()).filter(|i| glob(pat, &self.parts[*i].name)).collect()
    }

    fn bbox_of(&self, ids: &[usize]) -> Aabb {
        let mut b = Aabb::empty();
        for i in ids {
            b.union(&self.parts[*i].stats.bb);
        }
        b
    }

    /// Metric of a part set. Sizes: w (x) h (y) d (z). Others: cx cy cz minx..maxz volume area thickness tris.
    pub fn metric(&self, ids: &[usize], prop: &str) -> Option<f64> {
        if ids.is_empty() {
            return None;
        }
        let b = self.bbox_of(ids);
        let (s, c) = (b.size(), b.center());
        Some(match prop {
            "w" => s.x as f64,
            "h" => s.y as f64,
            "d" => s.z as f64,
            "cx" => c.x as f64,
            "cy" => c.y as f64,
            "cz" => c.z as f64,
            "minx" => b.min.x as f64,
            "miny" => b.min.y as f64,
            "minz" => b.min.z as f64,
            "maxx" => b.max.x as f64,
            "maxy" => b.max.y as f64,
            "maxz" => b.max.z as f64,
            "volume" => ids.iter().map(|i| self.parts[*i].stats.volume.abs()).sum(),
            "area" => ids.iter().map(|i| self.parts[*i].stats.area).sum(),
            "tris" => ids.iter().map(|i| self.parts[*i].stats.tris as f64).sum(),
            "thickness" => ids.iter().map(|i| self.parts[*i].thick.median as f64).fold(f64::INFINITY, f64::min),
            _ => return None,
        })
    }

    fn expr(&self, e: &str) -> Result<(Vec<usize>, String), String> {
        let (part, prop) = e.rsplit_once('.').ok_or(format!("bad expression '{e}' (want 'part.prop')"))?;
        let ids = self.select(part);
        if ids.is_empty() {
            return Err(format!("no part matches '{part}'"));
        }
        Ok((ids, prop.to_string()))
    }

    fn pair(&self, a: usize, b: usize) -> Option<&Pair> {
        let (x, y) = (a.min(b), a.max(b));
        self.pairs.iter().find(|p| p.a == x && p.b == y)
    }

    pub fn parts_json(&self) -> Value {
        Value::Array(
            self.parts
                .iter()
                .enumerate()
                .map(|(i, p)| {
                    let (s, c) = (p.stats.bb.size(), p.stats.bb.center());
                    json!({
                        "name": p.name,
                        "size_whd": [r5(s.x), r5(s.y), r5(s.z)],
                        "center": [r5(c.x), r5(c.y), r5(c.z)],
                        "min": [r5(p.stats.bb.min.x), r5(p.stats.bb.min.y), r5(p.stats.bb.min.z)],
                        "max": [r5(p.stats.bb.max.x), r5(p.stats.bb.max.y), r5(p.stats.bb.max.z)],
                        "tris": p.stats.tris,
                        "watertight": p.stats.watertight,
                        "volume": if p.stats.watertight { json!(p.stats.volume.abs()) } else { Value::Null },
                        "thickness": {"min": r5(p.thick.min), "p05": r5(p.thick.p05), "median": r5(p.thick.median), "open_ratio": r3(p.thick.open_ratio)},
                        "mates": self.pairs.iter().filter(|q| (q.a == i || q.b == i) && (q.dist <= self.tol || q.crossing || q.a_in_b > 0.0 || q.b_in_a > 0.0)).count(),
                        "grounded": self.grounded[i],
                        "supported": self.supported[i],
                    })
                })
                .collect(),
        )
    }

    pub fn contacts_json(&self) -> Value {
        Value::Array(
            self.pairs
                .iter()
                .filter(|p| p.dist <= self.tol || p.crossing || p.depth > 0.0)
                .map(|p| {
                    json!({"a": self.parts[p.a].name, "b": self.parts[p.b].name, "gap": r5(p.dist),
                           "overlap_depth": r5(p.depth), "crossing": p.crossing,
                           "a_inside_b": r3(p.a_in_b), "b_inside_a": r3(p.b_in_a)})
                })
                .collect(),
        )
    }

    /// Built-in physical plausibility checks (always run).
    pub fn physical(&self, spec: &Value) -> Vec<Issue> {
        let mut out = Vec::new();
        let th = &spec["thresholds"];
        // Floating parts, reported once per disconnected island with the gap that would re-attach it.
        let linked = |q: &Pair| q.dist <= self.tol || q.crossing || q.a_in_b > 0.0 || q.b_in_a > 0.0;
        let mut comp: Vec<usize> = (0..self.parts.len()).collect();
        loop {
            let mut changed = false;
            for q in self.pairs.iter().filter(|q| linked(q)) {
                let m = comp[q.a].min(comp[q.b]);
                if comp[q.a] != m || comp[q.b] != m {
                    comp[q.a] = m;
                    comp[q.b] = m;
                    changed = true;
                }
            }
            if !changed {
                break;
            }
        }
        let mut islands: std::collections::BTreeMap<usize, Vec<usize>> = Default::default();
        for i in 0..self.parts.len() {
            if !self.supported[i] {
                islands.entry(comp[i]).or_default().push(i);
            }
        }
        for (_, members) in islands {
            let bad: Vec<&str> = members.iter().map(|i| self.parts[*i].name.as_str()).filter(|n| !listed(spec, "allow_floating", n)).collect();
            if bad.is_empty() {
                continue;
            }
            // closest approach between this island and anything outside it
            let bridge = self
                .pairs
                .iter()
                .filter(|q| members.contains(&q.a) != members.contains(&q.b))
                .min_by(|x, y| x.dist.partial_cmp(&y.dist).unwrap());
            let low = members.iter().map(|i| self.parts[*i].stats.bb.min.y).fold(f32::INFINITY, f32::min);
            let how = match bridge {
                Some(q) => format!("closest link to the rest of the model: '{}' <-> '{}', gap {:.4} (tolerance {:.4})", self.parts[q.a].name, self.parts[q.b].name, q.dist, self.tol),
                None => format!("nothing else is near it; its lowest point is {:.4} above the ground", low - self.ground_y),
            };
            let shown = if bad.len() > 8 { format!("{}, … (+{} more)", bad[..8].join(", "), bad.len() - 8) } else { bad.join(", ") };
            out.push(Issue {
                severity: "error",
                code: "floating",
                message: format!("{} part(s) form an island with no chain of touching parts to the ground: {shown}; {how}", bad.len()),
                fix: "close that one gap (derive the position from the neighbour's surface, or extend/embed the connector) and the whole island becomes supported; use allow_floating only if the brief wants it to hover".into(),
            });
        }
        for (i, p) in self.parts.iter().enumerate() {
            let _ = i;
            let n = &p.name;
            if self.ground_explicit && p.stats.bb.min.y < self.ground_y - self.tol {
                out.push(Issue {
                    severity: "error",
                    code: "below_ground",
                    message: format!("'{n}' sinks {:.4} below ground_y={}", self.ground_y - p.stats.bb.min.y, self.ground_y),
                    fix: "raise the part (or the whole model) so its lowest point sits on the ground plane".into(),
                });
            }
            if p.stats.inverted {
                out.push(Issue {
                    severity: "error",
                    code: "inverted_normals",
                    message: format!("'{n}' is inside-out (negative volume)"),
                    fix: "flip the winding / remove the negative scale".into(),
                });
            }
            if !p.stats.watertight && !listed(spec, "allow_open", n) {
                out.push(Issue {
                    severity: "warn",
                    code: "open_mesh",
                    message: format!("'{n}' is not a closed solid ({} boundary edges, {} non-manifold): it has zero physical thickness there", p.stats.boundary_edges, p.stats.nonmanifold_edges),
                    fix: "cap the open ends / give the surface real thickness (ExtrudeGeometry, closed LatheGeometry profile, Solidify in Blender), or list it in allow_open".into(),
                });
            }
            if let Some(mt) = th["min_thickness"].as_f64() {
                if p.thick.samples > 0 && p.thick.open_ratio < 0.5 && (p.thick.p05 as f64) < mt && !listed(spec, "allow_thin", n) {
                    out.push(Issue {
                        severity: "error",
                        code: "too_thin",
                        message: format!("'{n}' wall thickness p05={:.5} (min {:.5}, median {:.5}) is below min_thickness={mt}", p.thick.p05, p.thick.min, p.thick.median),
                        fix: format!("thicken the part to at least {mt}"),
                    });
                }
            }
            if p.stats.tris > 0 && p.stats.degenerate * 2 > p.stats.tris {
                out.push(Issue {
                    severity: "warn",
                    code: "degenerate",
                    message: format!("'{n}': {} of {} triangles are degenerate", p.stats.degenerate, p.stats.tris),
                    fix: "check for zero scale or collapsed geometry".into(),
                });
            }
            let lower = n.to_lowercase();
            if lower.starts_with("node") || lower.starts_with("mesh") || lower.starts_with("object") || lower.is_empty() {
                out.push(Issue {
                    severity: "warn",
                    code: "unnamed",
                    message: format!("part '{n}' has a generic name"),
                    fix: "give every mesh a semantic name (mesh.name = 'leg_front_left') so constraints and reports can address it".into(),
                });
            }
        }
        for p in &self.pairs {
            for (x, y, f) in [(p.a, p.b, p.a_in_b), (p.b, p.a, p.b_in_a)] {
                if f >= 0.98 && !listed(spec, "allow_hidden", &self.parts[x].name) {
                    out.push(Issue {
                        severity: "warn",
                        code: "hidden",
                        message: format!("'{}' is entirely inside '{}' and can never be seen", self.parts[x].name, self.parts[y].name),
                        fix: "delete it, move it out, or list it in allow_hidden".into(),
                    });
                }
            }
        }
        // ---- hardware audit: bolts must clamp something, washers/nuts must sit ON a surface ----
        let hw = &spec["hardware"];
        if hw.is_object() {
            let is = |key: &str, n: &str| hw[key].as_array().map(|a| a.iter().any(|v| v.as_str().map(|p| glob(p, n)).unwrap_or(false))).unwrap_or(false);
            let max_seat = hw["max_seat_overlap"].as_f64().unwrap_or(0.0005) as f32;
            let touching = |q: &Pair| q.dist <= self.tol || q.crossing || q.a_in_b > 0.0 || q.b_in_a > 0.0;
            for (i, p) in self.parts.iter().enumerate() {
                let n = &p.name;
                let (bolt, seated) = (is("bolts", n), is("seated", n));
                if !bolt && !seated {
                    continue;
                }
                let mates: Vec<&Pair> = self.pairs.iter().filter(|q| (q.a == i || q.b == i) && touching(q)).collect();
                let other = |q: &Pair| if q.a == i { q.b } else { q.a };
                let structural = mates.iter().filter(|q| { let o = &self.parts[other(q)].name; !is("bolts", o) && !is("seated", o) }).count();
                if mates.len() < 2 {
                    out.push(Issue {
                        severity: "error",
                        code: "loose_hardware",
                        message: format!("'{n}' touches {} part(s): a fastener must bear on at least two (what it clamps, its washer or nut)", mates.len()),
                        fix: "seat it: put the head/washer face exactly on the clamped surface and run the shank through to the nut or the threaded part".into(),
                    });
                }
                if bolt && structural == 0 {
                    out.push(Issue {
                        severity: "error",
                        code: "idle_fastener",
                        message: format!("'{n}' does not pass through or into any structural part"),
                        fix: "move it onto the joint it is supposed to hold, or delete it".into(),
                    });
                }
                if seated {
                    for q in &mates {
                        let o = &self.parts[other(q)].name;
                        if !is("bolts", o) && !is("seated", o) && q.depth > max_seat {
                            out.push(Issue {
                                severity: "error",
                                code: "buried_hardware",
                                message: format!("'{n}' is sunk {:.2} mm into '{o}' (allowed {:.2} mm): washers and nuts sit on the surface", q.depth * 1000.0, max_seat * 1000.0),
                                fix: format!("move '{n}' out along the bolt axis by {:.2} mm", (q.depth - max_seat * 0.5) * 1000.0),
                            });
                        }
                    }
                }
            }
        }
        if spec["stability"].as_bool() != Some(false) {
            match self.stability_margin {
                Some(m) if m < 0.0 => out.push(Issue {
                    severity: "error",
                    code: "unstable",
                    message: format!("centre of mass ({:.4}, {:.4}, {:.4}) falls {:.4} OUTSIDE the support polygon: the object would tip over", self.com.x, self.com.y, self.com.z, -m),
                    fix: "widen/move the base under the centre of mass, shift heavy parts back over the base, or set densities / \"stability\": false if it is anchored".into(),
                }),
                Some(m) if m < self.support_extent * 0.05 => out.push(Issue {
                    severity: "warn",
                    code: "barely_stable",
                    message: format!("centre of mass is only {:.4} inside the support polygon edge", m),
                    fix: "consider a wider base or lower centre of mass".into(),
                }),
                None if self.parts.len() > 0 => out.push(Issue {
                    severity: "warn",
                    code: "point_support",
                    message: "the model touches the ground only at a point or along a line (it would roll or tip)".into(),
                    fix: "give it a flat base / at least three non-collinear ground contacts, or set \"stability\": false for objects that are meant to roll or hang".into(),
                }),
                _ => {}
            }
        }
        if let Some(mx) = th["max_tris"].as_u64() {
            let t: usize = self.parts.iter().map(|p| p.stats.tris).sum();
            if t as u64 > mx {
                out.push(Issue { severity: "error", code: "tri_budget", message: format!("{t} triangles exceeds max_tris={mx}"), fix: "reduce segment counts on curved primitives".into() });
            }
        }
        out
    }

    /// Evaluate brief constraints. Returns (issues, per-constraint results).
    pub fn constraints(&self, spec: &Value) -> (Vec<Issue>, Vec<Value>) {
        let mut issues = Vec::new();
        let mut results = Vec::new();
        let empty = vec![];
        for (ci, c) in spec["constraints"].as_array().unwrap_or(&empty).iter().enumerate() {
            let ty = c["type"].as_str().unwrap_or("");
            let note = c["note"].as_str().unwrap_or("");
            let sev: &'static str = if c["severity"].as_str() == Some("warn") { "warn" } else { "error" };
            let label = format!("constraint[{ci}] {ty}{}", if note.is_empty() { String::new() } else { format!(" ({note})") });
            let fail = |msg: String, fix: String, issues: &mut Vec<Issue>| {
                issues.push(Issue { severity: sev, code: "constraint", message: format!("{label}: {msg}"), fix });
            };
            let before = issues.len();
            let mut measured = Value::Null;
            match ty {
                "range" => {
                    let e = c["expr"].as_str().unwrap_or("");
                    match self.expr(e) {
                        Err(m) => fail(m, "fix the part name in the brief or name the mesh accordingly".into(), &mut issues),
                        Ok((ids, prop)) => {
                            let groups: Vec<Vec<usize>> = if c["each"].as_bool() == Some(true) { ids.iter().map(|i| vec![*i]).collect() } else { vec![ids] };
                            let mut vals = Vec::new();
                            for g in groups {
                                let Some(v) = self.metric(&g, &prop) else {
                                    fail(format!("unknown property '{prop}'"), "use w h d cx cy cz minx..maxz volume area thickness tris".into(), &mut issues);
                                    break;
                                };
                                vals.push(json!(r6(v)));
                                let who = if c["each"].as_bool() == Some(true) { format!("{}.{}", self.parts[g[0]].name, prop) } else { e.to_string() };
                                range_check(&who, v, c, &mut |m, f| fail(m, f, &mut issues));
                            }
                            measured = if vals.len() == 1 { vals[0].clone() } else { Value::Array(vals) };
                        }
                    }
                }
                "ratio" => {
                    let (ea, eb) = (c["a"].as_str().unwrap_or(""), c["b"].as_str().unwrap_or(""));
                    match (self.expr(ea), self.expr(eb)) {
                        (Ok((ia, pa)), Ok((ib, pb))) => match (self.metric(&ia, &pa), self.metric(&ib, &pb)) {
                            (Some(a), Some(b)) if b.abs() > 1e-12 => {
                                let v = a / b;
                                measured = json!(r6(v));
                                range_check(&format!("{ea} / {eb}"), v, c, &mut |m, f| fail(format!("{m} [{ea}={a:.5}, {eb}={b:.5}]"), f, &mut issues));
                            }
                            _ => fail("cannot evaluate ratio (unknown property or zero denominator)".into(), String::new(), &mut issues),
                        },
                        (Err(m), _) | (_, Err(m)) => fail(m, "fix the part name".into(), &mut issues),
                    }
                }
                "count" => {
                    let n = self.select(c["part"].as_str().unwrap_or("")).len() as u64;
                    measured = json!(n);
                    if let Some(eq) = c["equals"].as_u64() {
                        if n != eq {
                            fail(format!("found {n} parts matching '{}', expected {eq}", c["part"].as_str().unwrap_or("")), format!("{} {} part(s)", if n < eq { "add" } else { "remove" }, n.abs_diff(eq)), &mut issues);
                        }
                    }
                    if let Some(mn) = c["min"].as_u64() {
                        if n < mn {
                            fail(format!("found {n} parts matching '{}', need at least {mn}", c["part"].as_str().unwrap_or("")), "add the missing parts".into(), &mut issues);
                        }
                    }
                }
                "envelope" => {
                    // every matched part must stay inside the section's box
                    let ids = self.select(c["part"].as_str().unwrap_or(""));
                    let v3 = |k: &str| -> Option<Vec3> {
                        let a = c[k].as_array()?;
                        Some(Vec3::new(a.first()?.as_f64()? as f32, a.get(1)?.as_f64()? as f32, a.get(2)?.as_f64()? as f32))
                    };
                    match (ids.is_empty(), v3("min"), v3("max")) {
                        (true, _, _) => fail("no part matches".into(), "fix the part name".into(), &mut issues),
                        (_, Some(lo), Some(hi)) => {
                            let tol = c["tol"].as_f64().map(|v| v as f32).unwrap_or(self.tol);
                            let (mut worst, mut who, mut axis) = (0f32, String::new(), "");
                            for i in &ids {
                                let b = &self.parts[*i].stats.bb;
                                for k in 0..3 {
                                    for (d, nm) in [(lo[k] - b.min[k], ["-x", "-y", "-z"][k]), (b.max[k] - hi[k], ["+x", "+y", "+z"][k])] {
                                        if d > worst {
                                            worst = d;
                                            who = self.parts[*i].name.clone();
                                            axis = nm;
                                        }
                                    }
                                }
                            }
                            measured = json!(r5(worst));
                            if worst > tol {
                                fail(format!("'{who}' sticks {worst:.5} out of the section envelope on the {axis} side"), format!("pull it back inside by {worst:.5}, or the envelope in the brief is wrong (then say so)"), &mut issues);
                            }
                        }
                        _ => fail("envelope needs \"min\": [x,y,z] and \"max\": [x,y,z]".into(), String::new(), &mut issues),
                    }
                }
                "fastened" => {
                    // some part of a and some part of b are both touched by >= min fasteners matching `by`
                    let (ia, ib) = (self.select(c["a"].as_str().unwrap_or("")), self.select(c["b"].as_str().unwrap_or("")));
                    let by = self.select(c["by"].as_str().unwrap_or(""));
                    let need = c["min"].as_u64().unwrap_or(1) as usize;
                    if ia.is_empty() || ib.is_empty() || by.is_empty() {
                        fail(format!("no part matches '{}'", if ia.is_empty() { c["a"].as_str().unwrap_or("") } else if ib.is_empty() { c["b"].as_str().unwrap_or("") } else { c["by"].as_str().unwrap_or("") }), "fix the part name / add the fasteners".into(), &mut issues);
                    } else {
                        let touches = |f: usize, set: &[usize]| set.iter().any(|x| *x != f && self.pair(f, *x).map(|q| q.dist <= self.tol || q.crossing || q.a_in_b > 0.0 || q.b_in_a > 0.0).unwrap_or(false));
                        let n = by.iter().filter(|f| touches(**f, &ia) && touches(**f, &ib)).count();
                        measured = json!(n);
                        if n < need {
                            fail(format!("'{}' and '{}' are joined by {n} fastener(s) matching '{}', need {need}", c["a"].as_str().unwrap_or(""), c["b"].as_str().unwrap_or(""), c["by"].as_str().unwrap_or("")),
                                 "each fastener must touch both parts: head (or washer) on one, shank or nut on the other".into(), &mut issues);
                        }
                    }
                }
                "symmetric" => {
                    let ids = self.select(c["part"].as_str().unwrap_or("$scene"));
                    if ids.is_empty() {
                        fail("no part matches".into(), String::new(), &mut issues);
                    } else {
                        let ax = match c["axis"].as_str().unwrap_or("x") { "y" => 1, "z" => 2, _ => 0 };
                        let plane = c["at"].as_f64().map(|v| v as f32).unwrap_or(self.bbox_of(&ids).center()[ax]);
                        let tol = c["tol"].as_f64().map(|v| v as f32).unwrap_or(self.tol * 2.0);
                        let (mut worst, mut who) = (0f32, String::new());
                        for i in &ids {
                            for s in &self.parts[*i].samples {
                                let mut m = *s;
                                m[ax] = 2.0 * plane - m[ax];
                                let mut d = self.diag;
                                for j in &ids {
                                    d = self.parts[*j].bvh.closest(m, d);
                                }
                                if d > worst {
                                    worst = d;
                                    who = self.parts[*i].name.clone();
                                }
                            }
                        }
                        measured = json!(r5(worst));
                        if worst > tol {
                            fail(format!("mirror deviation {worst:.5} > {tol:.5} across {}={plane:.4}; worst at '{who}'", ["x", "y", "z"][ax]),
                                 format!("mirror '{who}' exactly across the plane (generate left/right parts from one function with sign = +1/-1)"), &mut issues);
                        }
                    }
                }
                "relation" => {
                    let kind = c["kind"].as_str().unwrap_or("");
                    let (na, nb) = (c["a"].as_str().unwrap_or(""), c["b"].as_str().unwrap_or(""));
                    let (ia, ib) = (self.select(na), self.select(nb));
                    let tol = c["tol"].as_f64().map(|v| v as f32).unwrap_or(self.tol);
                    if ia.is_empty() || ib.is_empty() {
                        fail(format!("no part matches '{}'", if ia.is_empty() { na } else { nb }), "fix the part name".into(), &mut issues);
                    } else {
                        let (ba, bb) = (self.bbox_of(&ia), self.bbox_of(&ib));
                        // (axis, a must be on the + side of b)
                        let dir = match kind {
                            "above" => Some((1, true)),
                            "below" => Some((1, false)),
                            "right_of" => Some((0, true)),
                            "left_of" => Some((0, false)),
                            "in_front_of" => Some((2, true)),
                            "behind" => Some((2, false)),
                            _ => None,
                        };
                        if let Some((ax, plus)) = dir {
                            let gap = if plus { ba.min[ax] - bb.max[ax] } else { bb.min[ax] - ba.max[ax] };
                            measured = json!(r5(gap));
                            if gap < -tol {
                                fail(format!("'{na}' must be {kind} '{nb}' but overlaps it by {:.5} along {}", -gap, ["x", "y", "z"][ax]),
                                     format!("move '{na}' by {:.5} toward {}{}", -gap, if plus { "+" } else { "-" }, ["x", "y", "z"][ax]), &mut issues);
                            }
                        } else {
                            match kind {
                                "contact" | "no_intersect" | "inside" => {
                                    let mut best_gap = f32::INFINITY;
                                    let (mut depth, mut crossing, mut min_in) = (0f32, false, 1f32);
                                    for a in &ia {
                                        for b in &ib {
                                            if a == b {
                                                continue;
                                            }
                                            match self.pair(*a, *b) {
                                                Some(p) => {
                                                    best_gap = best_gap.min(p.dist);
                                                    depth = depth.max(p.depth);
                                                    crossing |= p.crossing;
                                                    min_in = min_in.min(if p.a == *a { p.a_in_b } else { p.b_in_a });
                                                }
                                                None => min_in = 0.0,
                                            }
                                        }
                                    }
                                    measured = json!({"gap": if best_gap.is_finite() { json!(r5(best_gap)) } else { Value::Null }, "overlap_depth": r5(depth), "crossing": crossing});
                                    if kind == "contact" && !(best_gap <= tol || crossing || depth > 0.0) {
                                        fail(format!("'{na}' and '{nb}' must touch but the gap is {}", if best_gap.is_finite() { format!("{best_gap:.5}") } else { "large (bounding boxes do not even meet)".into() }),
                                             "close the gap: compute the position from the neighbour's surface instead of hard-coding it".into(), &mut issues);
                                    }
                                    if kind == "no_intersect" && (depth > tol || crossing) {
                                        fail(format!("'{na}' and '{nb}' interpenetrate (depth {depth:.5}{})", if crossing { ", edges cross surfaces" } else { "" }),
                                             format!("separate them by at least {depth:.5}, or resize so surfaces meet without overlapping"), &mut issues);
                                    }
                                    if kind == "inside" && min_in < 0.98 {
                                        fail(format!("'{na}' must be inside '{nb}' but only {:.0}% of it is (the container must be a closed solid)", min_in * 100.0), "shrink/move it into the container".into(), &mut issues);
                                    }
                                }
                                "centered_x" | "centered_y" | "centered_z" | "aligned_top" | "aligned_bottom" => {
                                    let d = match kind {
                                        "centered_x" => ba.center().x - bb.center().x,
                                        "centered_y" => ba.center().y - bb.center().y,
                                        "centered_z" => ba.center().z - bb.center().z,
                                        "aligned_top" => ba.max.y - bb.max.y,
                                        _ => ba.min.y - bb.min.y,
                                    };
                                    measured = json!(r5(d));
                                    if d.abs() > tol {
                                        fail(format!("'{na}' is off by {d:+.5} relative to '{nb}' ({kind})"), format!("shift '{na}' by {:+.5}", -d), &mut issues);
                                    }
                                }
                                _ => fail(format!("unknown relation kind '{kind}'"), "see references/brief-spec.md".into(), &mut issues),
                            }
                        }
                    }
                }
                _ => fail(format!("unknown constraint type '{ty}'"), "see references/brief-spec.md".into(), &mut issues),
            }
            results.push(json!({"index": ci, "type": ty, "note": note, "pass": issues.len() == before, "measured": measured}));
        }
        (issues, results)
    }
}

fn range_check(who: &str, v: f64, c: &Value, fail: &mut dyn FnMut(String, String)) {
    let (mut lo, mut hi) = (c["min"].as_f64(), c["max"].as_f64());
    if let Some(t) = c["target"].as_f64() {
        let tol = c["tol_pct"].as_f64().unwrap_or(5.0) / 100.0 * t.abs();
        lo = Some(t - tol);
        hi = Some(t + tol);
    }
    let rng = format!("[{}, {}]", lo.map(|x| format!("{x:.5}")).unwrap_or("-inf".into()), hi.map(|x| format!("{x:.5}")).unwrap_or("+inf".into()));
    if let Some(l) = lo {
        if v < l {
            fail(format!("{who} = {v:.5}, must be in {rng}"), format!("increase by at least {:.5} ({:.1}%)", l - v, (l - v) / v.abs().max(1e-12) * 100.0));
        }
    }
    if let Some(h) = hi {
        if v > h {
            fail(format!("{who} = {v:.5}, must be in {rng}"), format!("decrease by at least {:.5} ({:.1}%)", v - h, (v - h) / v.abs().max(1e-12) * 100.0));
        }
    }
}

pub fn r5(x: f32) -> f64 {
    ((x as f64) * 1e5).round() / 1e5
}
fn r6(x: f64) -> f64 {
    (x * 1e6).round() / 1e6
}
