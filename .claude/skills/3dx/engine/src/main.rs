//! tdx — the 3Dx verification engine.
//! Loads a GLB, renders it from fixed cameras, compares it with reference images and
//! checks geometry against physical rules and the brief's measurable constraints.
mod checks;
mod geom;
mod glb;
mod img;
mod raster;
mod refcmp;

use checks::Issue;
use img::Rgb;
use serde_json::{json, Value};
use std::collections::HashMap;

const USAGE: &str = "tdx <command> <model.glb> [options]

commands
  inspect <glb>                     part table: sizes, positions, thickness, contacts, stability
  render  <glb> --out DIR           labelled contact sheets (lit / depth / parts / normal) + per-view PNGs
            [--views front,right,back,left,top,iso | all] [--size 448] [--fov 35] [--az A --el E]
            [--hide 'tire,rim_*'] [--only 'spring,damper_*']   look inside assemblies (auto-zooms)
            [--singles]                                         also write one PNG per view and kind
  compare <glb> --ref IMG --out DIR compare one reference image
            [--view NAME | --az A --el E | --fit [--az-range lo,hi] [--el-range lo,hi]] [--fov 35] [--mask IMG] [--bg-tol 28] [--fill-holes]
  check   <glb> --spec brief.json   physical checks + brief constraints
  verify  <glb> --spec brief.json --out DIR
                                    everything: check + render + all references; writes report.json
  diff    <a.glb> <b.glb> [--tol T] parity between two exports (e.g. Three.js vs Blender)
  blind   --a IMG --b IMG --out DIR  side-by-side sheet with the two images in secret order (labels 1 / 2)
            [--seed N]              for judges who must not know which is the reference; key.json holds the answer
  mask    <image> --out PREFIX      cut one view out of a reference sheet / photo and build its mask
            [--crop x,y,w,h] [--rotate 90|180|270] [--tol 30] [--open 1] [--close 3] [--keep-all]
                                    writes PREFIX.png, PREFIX_mask.png, PREFIX_check.png (review this!)

conventions: metres, +Y up, +Z front, +X the viewer's right in the front view. fov 0 = orthographic.
exit code: 0 pass, 2 verification failed, 1 usage / IO error";

struct Args {
    pos: Vec<String>,
    opt: HashMap<String, String>,
}

impl Args {
    fn parse() -> Args {
        let mut pos = vec![];
        let mut opt = HashMap::new();
        let mut it = std::env::args().skip(1).peekable();
        while let Some(a) = it.next() {
            if let Some(k) = a.strip_prefix("--") {
                let v = match it.peek() {
                    Some(n) if !n.starts_with("--") => it.next().unwrap(),
                    _ => "true".to_string(),
                };
                opt.insert(k.to_string(), v);
            } else {
                pos.push(a);
            }
        }
        Args { pos, opt }
    }
    fn s(&self, k: &str) -> Option<&str> {
        self.opt.get(k).map(|s| s.as_str())
    }
    fn f(&self, k: &str, d: f32) -> Result<f32, String> {
        match self.s(k) {
            Some(v) => v.parse().map_err(|_| format!("--{k} expects a number")),
            None => Ok(d),
        }
    }
    fn need(&self, k: &str) -> Result<&str, String> {
        self.s(k).ok_or(format!("missing --{k}"))
    }
}

fn main() {
    let a = Args::parse();
    let code = match run(&a) {
        Ok(pass) => {
            if pass { 0 } else { 2 }
        }
        Err(e) => {
            eprintln!("tdx error: {e}");
            1
        }
    };
    std::process::exit(code);
}

fn out_dir(a: &Args) -> Result<String, String> {
    let d = a.need("out")?.to_string();
    std::fs::create_dir_all(&d).map_err(|e| format!("cannot create {d}: {e}"))?;
    Ok(d)
}

fn load_spec(a: &Args) -> Result<(Value, String), String> {
    match a.s("spec") {
        None => Ok((json!({}), ".".into())),
        Some(p) => {
            let t = std::fs::read_to_string(p).map_err(|e| format!("cannot read {p}: {e}"))?;
            let v: Value = serde_json::from_str(&t).map_err(|e| format!("{p}: invalid JSON: {e}"))?;
            let dir = std::path::Path::new(p).parent().map(|d| d.to_string_lossy().to_string()).filter(|d| !d.is_empty()).unwrap_or(".".into());
            Ok((v, dir))
        }
    }
}

fn print(v: &Value) {
    println!("{}", serde_json::to_string_pretty(v).unwrap());
}

fn run(a: &Args) -> Result<bool, String> {
    let cmd = a.pos.first().map(|s| s.as_str()).unwrap_or("");
    if cmd.is_empty() || cmd == "help" || a.opt.contains_key("help") {
        println!("{USAGE}");
        return Ok(true);
    }
    if cmd == "mask" {
        return make_mask(a);
    }
    if cmd == "blind" {
        return blind_sheet(a);
    }
    let path = a.pos.get(1).ok_or(format!("missing <model.glb>\n\n{USAGE}"))?;
    let mut scene = glb::load(path)?;
    // --hide / --only affect what is drawn (render, compare), never what is checked
    if matches!(cmd, "render" | "compare") {
        let pats = |k: &str| -> Vec<String> { a.s(k).map(|v| v.split(',').map(|x| x.to_string()).collect()).unwrap_or_default() };
        let (hide, only) = (pats("hide"), pats("only"));
        scene.parts.retain(|p| !hide.iter().any(|g| checks::glob(g, &p.name)) && (only.is_empty() || only.iter().any(|g| checks::glob(g, &p.name))));
        if scene.parts.is_empty() {
            return Err("--hide/--only left nothing to draw".into());
        }
    }
    match cmd {
        "inspect" => {
            let (spec, _) = load_spec(a)?;
            let an = checks::analyze(&scene, &spec);
            print(&overview(&an));
            Ok(true)
        }
        "render" => {
            let dir = out_dir(a)?;
            let files = render_views(&scene, a, &dir)?;
            print(&json!({"files": files, "layout": "sheets are grids, each cell labelled with its view name; depth: near=bright far=dark"}));
            Ok(true)
        }
        "compare" => {
            let dir = out_dir(a)?;
            let mut r = refcmp::load_ref(a.need("ref")?, a.s("mask"), a.f("bg-tol", 28.0)?)?;
            if a.opt.contains_key("fill-holes") {
                r.fill_holes = true;
                refcmp::fill_holes(&mut r.mask, r.w, r.h);
            }
            let fov = a.f("fov", 35.0)?;
            let (az, el, fitted) = if a.opt.contains_key("fit") {
                let rng = |k: &str| -> Result<Option<(f32, f32)>, String> {
                    match a.s(k) {
                        None => Ok(None),
                        Some(v) => {
                            let p: Vec<f32> = v.split(',').filter_map(|x| x.trim().parse().ok()).collect();
                            if p.len() == 2 { Ok(Some((p[0], p[1]))) } else { Err(format!("--{k} expects lo,hi")) }
                        }
                    }
                };
                let (az, el, _) = refcmp::fit_camera(&scene, &r, fov, rng("az-range")?, rng("el-range")?);
                (az, el, true)
            } else if let Some(v) = a.s("view") {
                let (az, el) = raster::view_angles(v).ok_or(format!("unknown view '{v}'"))?;
                (az, el, false)
            } else {
                (a.f("az", 0.0)?, a.f("el", 0.0)?, false)
            };
            let c = refcmp::compare(&scene, &r, az, el, fov)?;
            let f = format!("{dir}/compare.png");
            c.sheet.save(&f)?;
            let mut j = c.json;
            j["camera_fitted"] = json!(fitted);
            j["image"] = json!(f);
            print(&j);
            Ok(true)
        }
        "check" | "verify" => {
            let (spec, spec_dir) = load_spec(a)?;
            let an = checks::analyze(&scene, &spec);
            let mut issues: Vec<Issue> = an.physical(&spec);
            let (ci, cres) = an.constraints(&spec);
            issues.extend(ci);
            let mut report = overview(&an);
            report["constraints"] = Value::Array(cres);
            if cmd == "verify" {
                let dir = out_dir(a)?;
                report["renders"] = json!(render_views(&scene, a, &dir)?);
                let mut refs = Vec::new();
                let empty = vec![];
                for (i, rf) in spec["references"].as_array().unwrap_or(&empty).iter().enumerate() {
                    let img = rf["image"].as_str().ok_or(format!("references[{i}] needs \"image\""))?;
                    let rp = |p: &str| if std::path::Path::new(p).is_absolute() { p.to_string() } else { format!("{spec_dir}/{p}") };
                    let mask = rf["mask"].as_str().map(rp);
                    let mut r = refcmp::load_ref(&rp(img), mask.as_deref(), rf["bg_tol"].as_f64().unwrap_or(28.0) as f32)?;
                    if rf["fill_holes"].as_bool() == Some(true) {
                        r.fill_holes = true;
                        refcmp::fill_holes(&mut r.mask, r.w, r.h);
                    }
                    let fov = rf["fov"].as_f64().unwrap_or(35.0) as f32;
                    let (az, el, fitted) = if let Some(v) = rf["view"].as_str() {
                        let (az, el) = raster::view_angles(v).ok_or(format!("references[{i}]: unknown view '{v}'"))?;
                        (az, el, false)
                    } else if rf["az"].is_number() {
                        (rf["az"].as_f64().unwrap() as f32, rf["el"].as_f64().unwrap_or(0.0) as f32, false)
                    } else {
                        let rng = |k: &str| rf[k].as_array().filter(|v| v.len() == 2).map(|v| (v[0].as_f64().unwrap_or(0.0) as f32, v[1].as_f64().unwrap_or(0.0) as f32));
                        let (az, el, _) = refcmp::fit_camera(&scene, &r, fov, rng("az_range"), rng("el_range"));
                        (az, el, true)
                    };
                    let c = refcmp::compare(&scene, &r, az, el, fov)?;
                    let f = format!("{dir}/compare_{i}.png");
                    c.sheet.save(&f)?;
                    let min_iou = rf["min_iou"].as_f64().or(spec["thresholds"]["silhouette_iou"].as_f64()).unwrap_or(0.9) as f32;
                    if c.iou < min_iou {
                        issues.push(Issue {
                            severity: "error",
                            code: "reference_mismatch",
                            message: format!("reference[{i}] {img}: silhouette IoU {:.3} < {:.3} (camera az={az:.1} el={el:.1}{})", c.iou, min_iou, if fitted { ", auto-fitted" } else { "" }),
                            fix: if c.hints.is_empty() { format!("open {f} and fix the red (extra) / blue (missing) regions") } else { format!("see {f}; {}", c.hints.join(" | ")) },
                        });
                    }
                    if let Some(mn) = rf["min_region_match"].as_f64() {
                        let d = c.json["color"]["region_match"].as_f64().unwrap_or(0.0);
                        if d < mn {
                            issues.push(Issue { severity: "error", code: "interior_mismatch", message: format!("reference[{i}] {img}: only {:.0}% of the 8x8 colour regions match (need {:.0}%)", d * 100.0, mn * 100.0),
                                fix: c.json["color"]["hints"].as_array().map(|h| h.iter().filter_map(|x| x.as_str()).collect::<Vec<_>>().join(" | ")).unwrap_or_default() });
                        }
                    }
                    if let Some(mx) = rf["max_color_delta"].as_f64() {
                        let d = c.json["color"]["mean_delta_rgb"].as_f64().unwrap_or(0.0);
                        if d > mx {
                            issues.push(Issue { severity: "warn", code: "color_mismatch", message: format!("reference[{i}]: mean colour delta {d:.1} > {mx}"), fix: "compare the model/ref hex pairs in references[].color.cells and adjust material colours".into() });
                        }
                    }
                    let mut j = c.json;
                    j["image"] = json!(img);
                    j["camera_fitted"] = json!(fitted);
                    j["min_iou"] = json!(refcmp::r3(min_iou));
                    j["pass"] = json!(c.iou >= min_iou);
                    j["diff_image"] = json!(f);
                    refs.push(j);
                }
                report["references"] = Value::Array(refs);
            }
            issues.sort_by_key(|i| match i.severity { "error" => 0, "warn" => 1, _ => 2 });
            let errors = issues.iter().filter(|i| i.severity == "error").count();
            let warns = issues.iter().filter(|i| i.severity == "warn").count();
            report["issues"] = Value::Array(issues.iter().map(|i| i.json()).collect());
            report["summary"] = json!({"pass": errors == 0, "errors": errors, "warnings": warns,
                "next": if errors > 0 { "fix every error (top of the issues list first), re-export, re-run verify" }
                        else if warns > 0 { "no errors; resolve or consciously accept each warning, then do the visual review of the sheets" }
                        else { "machine checks pass; do the visual review of the sheets against the brief, then show the user" }});
            if cmd == "verify" {
                let f = format!("{}/report.json", a.need("out")?);
                std::fs::write(&f, serde_json::to_string_pretty(&report).unwrap()).map_err(|e| e.to_string())?;
                // concise stdout: full detail lives in report.json
                let mut brief = json!({"report": f, "summary": report["summary"], "issues": report["issues"], "renders": report["renders"]});
                if let Some(r) = report["references"].as_array() {
                    brief["references"] = Value::Array(r.iter().map(|x| json!({"image": x["image"], "silhouette_iou": x["silhouette_iou"], "pass": x["pass"], "camera": x["camera"], "diff_image": x["diff_image"], "hints": x["hints"],
                        "color_region_match": x["color"]["region_match"], "color_hints": x["color"]["hints"]})).collect());
                }
                print(&brief);
            } else {
                print(&report);
            }
            Ok(errors == 0)
        }
        "diff" => {
            let other = glb::load(a.pos.get(2).ok_or("diff needs two GLB files")?)?;
            let e = json!({});
            let (x, y) = (checks::analyze(&scene, &e), checks::analyze(&other, &e));
            let tol = a.f("tol", x.diag * 0.002)?;
            let norm = |n: &str| -> String {
                // Blender appends .001 to duplicated names; tdx appends #2
                let n = n.split('#').next().unwrap_or(n);
                match n.rsplit_once('.') {
                    Some((h, t)) if t.len() == 3 && t.chars().all(|c| c.is_ascii_digit()) => h.to_string(),
                    _ => n.to_string(),
                }
            };
            let mut rows = Vec::new();
            let mut pass = true;
            let dv = |p: glam::Vec3, q: glam::Vec3| (p - q).abs().max_element();
            let gd = dv(x.bb.min, y.bb.min).max(dv(x.bb.max, y.bb.max));
            if gd > tol {
                pass = false;
            }
            let mut used = vec![false; y.parts.len()];
            for p in &x.parts {
                let m = y.parts.iter().enumerate().find(|(i, q)| !used[*i] && norm(&q.name) == norm(&p.name));
                match m {
                    None => {
                        pass = false;
                        rows.push(json!({"part": p.name, "status": "missing in b"}));
                    }
                    Some((i, q)) => {
                        used[i] = true;
                        let d = dv(p.stats.bb.min, q.stats.bb.min).max(dv(p.stats.bb.max, q.stats.bb.max));
                        let ok = d <= tol;
                        pass &= ok;
                        rows.push(json!({"part": p.name, "status": if ok { "ok" } else { "moved/resized" }, "bbox_delta": checks::r5(d), "tris_a": p.stats.tris, "tris_b": q.stats.tris}));
                    }
                }
            }
            for (i, q) in y.parts.iter().enumerate() {
                if !used[i] {
                    pass = false;
                    rows.push(json!({"part": q.name, "status": "extra in b"}));
                }
            }
            print(&json!({"pass": pass, "tolerance": checks::r5(tol), "scene_bbox_delta": checks::r5(gd), "parts": rows}));
            Ok(pass)
        }
        _ => Err(format!("unknown command '{cmd}'\n\n{USAGE}")),
    }
}

fn overview(an: &checks::Analysis) -> Value {
    let (s, c) = (an.bb.size(), an.bb.center());
    json!({
        "scene": {
            "size_whd": [checks::r5(s.x), checks::r5(s.y), checks::r5(s.z)],
            "center": [checks::r5(c.x), checks::r5(c.y), checks::r5(c.z)],
            "min": [checks::r5(an.bb.min.x), checks::r5(an.bb.min.y), checks::r5(an.bb.min.z)],
            "max": [checks::r5(an.bb.max.x), checks::r5(an.bb.max.y), checks::r5(an.bb.max.z)],
            "parts": an.parts.len(),
            "tris": an.parts.iter().map(|p| p.stats.tris).sum::<usize>(),
            "tolerance": checks::r5(an.tol),
            "ground_y": checks::r5(an.ground_y),
            "center_of_mass": [checks::r5(an.com.x), checks::r5(an.com.y), checks::r5(an.com.z)],
            "stability_margin": an.stability_margin.map(checks::r5),
            "ground_contact_points": an.support_points,
        },
        "parts": an.parts_json(),
        "contacts": an.contacts_json(),
    })
}

fn render_views(scene: &glb::Scene, a: &Args, dir: &str) -> Result<Vec<String>, String> {
    let size = a.f("size", 448.0)? as usize;
    if !(32..=4096).contains(&size) {
        return Err("--size must be 32..4096".into());
    }
    let fov = a.f("fov", 35.0)?;
    let mut views: Vec<(String, f32, f32)> = Vec::new();
    if a.opt.contains_key("az") || a.opt.contains_key("el") {
        views.push(("custom".into(), a.f("az", 0.0)?, a.f("el", 0.0)?));
    } else {
        let list = a.s("views").unwrap_or("front,right,back,left,top,iso");
        for v in list.split(',') {
            if v == "all" {
                views.extend(raster::VIEWS.iter().map(|v| (v.0.to_string(), v.1, v.2)));
            } else {
                let (az, el) = raster::view_angles(v).ok_or(format!("unknown view '{v}'"))?;
                views.push((v.to_string(), az, el));
            }
        }
    }
    let (c, r, _) = raster::bounds(scene);
    let cols = views.len().min(3);
    let rows = views.len().div_ceil(cols);
    let kinds = ["lit", "depth", "parts", "normal"];
    let mut sheets: Vec<Rgb> = kinds.iter().map(|_| Rgb::new(cols * size, rows * size, [30, 30, 30])).collect();
    let single = a.opt.contains_key("singles");
    let mut files = Vec::new();
    for (i, (name, az, el)) in views.iter().enumerate() {
        let cam = raster::orbit(c, r, *az, *el, fov, size, size);
        let fr = raster::render(scene, &cam);
        let imgs = [fr.lit(&cam), fr.depth_img(), fr.parts_img(), fr.normal_img()];
        for (k, px) in imgs.into_iter().enumerate() {
            let im = Rgb::from(size, size, px);
            if single {
                let f = format!("{dir}/{name}_{}.png", kinds[k]);
                im.save(&f)?;
                files.push(f);
            }
            sheets[k].blit(&im, (i % cols) * size, (i / cols) * size);
            sheets[k].label((i % cols) * size + 4, (i / cols) * size + 4, &format!("{} {}", name, kinds[k]));
        }
    }
    for (k, s) in sheets.iter().enumerate() {
        let f = format!("{dir}/sheet_{}.png", kinds[k]);
        s.save(&f)?;
        files.push(f);
    }
    Ok(files)
}

fn make_mask(a: &Args) -> Result<bool, String> {
    let path = a.pos.get(1).ok_or("mask needs an image path")?;
    let prefix = a.need("out")?;
    if let Some(d) = std::path::Path::new(prefix).parent() {
        std::fs::create_dir_all(d).map_err(|e| e.to_string())?;
    }
    let mut im = image::open(path).map_err(|e| format!("cannot open {path}: {e}"))?.to_rgb8();
    if let Some(c) = a.s("crop") {
        let v: Vec<u32> = c.split(',').filter_map(|x| x.trim().parse().ok()).collect();
        if v.len() != 4 || v[0] + v[2] > im.width() || v[1] + v[3] > im.height() || v[2] < 8 || v[3] < 8 {
            return Err(format!("--crop x,y,w,h must lie inside the {}x{} image", im.width(), im.height()));
        }
        im = image::imageops::crop_imm(&im, v[0], v[1], v[2], v[3]).to_image();
    }
    im = match a.s("rotate") {
        Some("90") => image::imageops::rotate90(&im),
        Some("180") => image::imageops::rotate180(&im),
        Some("270") => image::imageops::rotate270(&im),
        Some(o) => return Err(format!("--rotate {o}: use 90, 180 or 270 (clockwise)")),
        None => im,
    };
    let (w, h) = (im.width() as usize, im.height() as usize);
    let rgb = im.into_raw();
    let m = refcmp::make_mask(&rgb, w, h, a.f("tol", 30.0)?, a.f("open", 1.0)? as usize, a.f("close", 3.0)? as usize, a.opt.contains_key("keep-all"));
    let cover = m.iter().filter(|x| **x).count() as f32 / (w * h) as f32;
    Rgb::from(w, h, rgb.clone()).save(&format!("{prefix}.png"))?;
    Rgb::from(w, h, m.iter().flat_map(|x| if *x { [255u8; 3] } else { [0u8; 3] }).collect()).save(&format!("{prefix}_mask.png"))?;
    // review image: original with the background tinted red, so mask errors are obvious
    let mut chk = rgb;
    for i in 0..w * h {
        if !m[i] {
            chk[i * 3] = chk[i * 3].saturating_add(110);
            chk[i * 3 + 1] /= 3;
            chk[i * 3 + 2] /= 3;
        }
    }
    Rgb::from(w, h, chk).save(&format!("{prefix}_check.png"))?;
    print(&json!({"image": format!("{prefix}.png"), "mask": format!("{prefix}_mask.png"), "check": format!("{prefix}_check.png"),
        "size": [w, h], "foreground_cover": refcmp::r3(cover),
        "note": "open the check image: red tint = treated as background. Re-run with a different --tol/--crop if the object is cut or background leaks in."}));
    Ok(true)
}

fn blind_sheet(a: &Args) -> Result<bool, String> {
    let dir = out_dir(a)?;
    let h = 640u32;
    let load = |k: &str| -> Result<image::RgbImage, String> {
        let p = a.need(k)?;
        let im = image::open(p).map_err(|e| format!("cannot open {p}: {e}"))?.to_rgb8();
        let w = (im.width() as f32 * h as f32 / im.height() as f32).round().max(1.0) as u32;
        Ok(image::imageops::resize(&im, w, h, image::imageops::FilterType::Triangle))
    };
    let (ia, ib) = (load("a")?, load("b")?);
    // order from a seed (or, by default, from the image bytes) so a judge cannot infer it from the command
    let seed = match a.s("seed") {
        Some(v) => v.parse::<u64>().map_err(|_| "--seed expects an integer")?,
        None => ia.as_raw().iter().chain(ib.as_raw().iter()).step_by(97).fold(1469598103934665603u64, |h, b| (h ^ *b as u64).wrapping_mul(1099511628211)),
    };
    let a_first = (seed ^ (seed >> 17) ^ (seed >> 31)) & 1 == 0;
    let (l, r) = if a_first { (&ia, &ib) } else { (&ib, &ia) };
    let mut sheet = Rgb::new((l.width() + r.width() + 12) as usize, h as usize + 34, [24, 24, 24]);
    sheet.blit(&Rgb::from(l.width() as usize, h as usize, l.as_raw().clone()), 0, 34);
    sheet.blit(&Rgb::from(r.width() as usize, h as usize, r.as_raw().clone()), l.width() as usize + 12, 34);
    sheet.text(8, 8, "1", 3, [255, 255, 255]);
    sheet.text(l.width() as usize + 20, 8, "2", 3, [255, 255, 255]);
    sheet.save(&format!("{dir}/blind_sheet.png"))?;
    let key = json!({"1": if a_first { "a" } else { "b" }, "2": if a_first { "b" } else { "a" }, "a": a.need("a")?, "b": a.need("b")?});
    std::fs::write(format!("{dir}/key.json"), serde_json::to_string_pretty(&key).unwrap()).map_err(|e| e.to_string())?;
    print(&json!({"sheet": format!("{dir}/blind_sheet.png"), "key": format!("{dir}/key.json"), "note": "give judges ONLY the sheet; do not read the key into a judge's prompt"}));
    Ok(true)
}
