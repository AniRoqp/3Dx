//! Minimal GLB (binary glTF 2.0) loader -> world-space triangle soup per named part.
use glam::{Mat4, Quat, Vec3};
use serde_json::Value;

#[derive(Clone)]
pub struct Part {
    pub name: String,
    pub tris: Vec<[Vec3; 3]>,
    /// per-vertex normals (world space), same length as tris when present
    pub normals: Option<Vec<[Vec3; 3]>>,
    /// linear RGB base color per triangle
    pub colors: Vec<[f32; 3]>,
}

pub struct Scene {
    pub parts: Vec<Part>,
}

fn err<T>(m: impl Into<String>) -> Result<T, String> {
    Err(m.into())
}

struct Doc<'a> {
    j: &'a Value,
    bin: &'a [u8],
}

impl<'a> Doc<'a> {
    /// Returns (bytes, stride, count, componentType, numComponents)
    fn accessor(&self, idx: usize) -> Result<(&'a [u8], usize, usize, u64, usize), String> {
        let a = &self.j["accessors"][idx];
        if a.is_null() {
            return err(format!("accessor {idx} missing"));
        }
        if !a["sparse"].is_null() {
            return err("sparse accessors are not supported");
        }
        let ct = a["componentType"].as_u64().unwrap_or(0);
        let count = a["count"].as_u64().unwrap_or(0) as usize;
        let nc = match a["type"].as_str().unwrap_or("") {
            "SCALAR" => 1,
            "VEC2" => 2,
            "VEC3" => 3,
            "VEC4" => 4,
            t => return err(format!("unsupported accessor type {t}")),
        };
        let cs = match ct {
            5120 | 5121 => 1,
            5122 | 5123 => 2,
            5125 | 5126 => 4,
            _ => return err(format!("unsupported componentType {ct}")),
        };
        let bvi = a["bufferView"].as_u64().ok_or("accessor without bufferView")? as usize;
        let bv = &self.j["bufferViews"][bvi];
        if bv["buffer"].as_u64().unwrap_or(0) != 0 {
            return err("only the embedded GLB buffer (buffer 0) is supported");
        }
        let off = bv["byteOffset"].as_u64().unwrap_or(0) as usize
            + a["byteOffset"].as_u64().unwrap_or(0) as usize;
        let stride = bv["byteStride"].as_u64().map(|s| s as usize).filter(|s| *s > 0).unwrap_or(cs * nc);
        let need = if count == 0 { 0 } else { off + stride * (count - 1) + cs * nc };
        if need > self.bin.len() {
            return err("accessor out of buffer bounds");
        }
        Ok((&self.bin[off..], stride, count, ct, nc))
    }

    fn vec3s(&self, idx: usize) -> Result<Vec<Vec3>, String> {
        let (b, stride, count, ct, nc) = self.accessor(idx)?;
        if ct != 5126 || nc != 3 {
            return err("POSITION/NORMAL must be float VEC3");
        }
        let f = |o: usize| f32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]]);
        Ok((0..count)
            .map(|i| {
                let o = i * stride;
                Vec3::new(f(o), f(o + 4), f(o + 8))
            })
            .collect())
    }

    fn indices(&self, idx: usize) -> Result<Vec<u32>, String> {
        let (b, stride, count, ct, _) = self.accessor(idx)?;
        Ok((0..count)
            .map(|i| {
                let o = i * stride;
                match ct {
                    5121 => b[o] as u32,
                    5123 => u16::from_le_bytes([b[o], b[o + 1]]) as u32,
                    _ => u32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]]),
                }
            })
            .collect())
    }
}

fn node_matrix(n: &Value) -> Mat4 {
    if let Some(m) = n["matrix"].as_array() {
        let mut a = [0f32; 16];
        for (i, v) in m.iter().enumerate().take(16) {
            a[i] = v.as_f64().unwrap_or(0.0) as f32;
        }
        return Mat4::from_cols_array(&a);
    }
    let g = |k: &str, d: &[f32]| -> Vec<f32> {
        n[k].as_array()
            .map(|a| a.iter().map(|v| v.as_f64().unwrap_or(0.0) as f32).collect())
            .unwrap_or_else(|| d.to_vec())
    };
    let t = g("translation", &[0.0, 0.0, 0.0]);
    let r = g("rotation", &[0.0, 0.0, 0.0, 1.0]);
    let s = g("scale", &[1.0, 1.0, 1.0]);
    Mat4::from_scale_rotation_translation(
        Vec3::new(s[0], s[1], s[2]),
        Quat::from_xyzw(r[0], r[1], r[2], r[3]).normalize(),
        Vec3::new(t[0], t[1], t[2]),
    )
}

pub fn load(path: &str) -> Result<Scene, String> {
    let data = std::fs::read(path).map_err(|e| format!("cannot read {path}: {e}"))?;
    if data.len() < 20 || &data[0..4] != b"glTF" {
        return err(format!("{path} is not a GLB file (export binary glTF)"));
    }
    let u32at = |o: usize| u32::from_le_bytes([data[o], data[o + 1], data[o + 2], data[o + 3]]) as usize;
    let mut off = 12;
    let mut json: Option<&[u8]> = None;
    let mut bin: &[u8] = &[];
    while off + 8 <= data.len() {
        let len = u32at(off);
        let kind = &data[off + 4..off + 8];
        let end = (off + 8 + len).min(data.len());
        let body = &data[off + 8..end];
        if kind == b"JSON" {
            json = Some(body);
        } else if kind == b"BIN\0" && bin.is_empty() {
            bin = body;
        }
        off = end;
    }
    let j: Value = serde_json::from_slice(json.ok_or("GLB has no JSON chunk")?).map_err(|e| e.to_string())?;
    let doc = Doc { j: &j, bin };
    let nodes = j["nodes"].as_array().cloned().unwrap_or_default();
    let roots: Vec<usize> = {
        let si = j["scene"].as_u64().unwrap_or(0) as usize;
        match j["scenes"][si]["nodes"].as_array() {
            Some(a) => a.iter().filter_map(|v| v.as_u64().map(|x| x as usize)).collect(),
            None => (0..nodes.len()).collect(),
        }
    };
    let mut parts: Vec<Part> = Vec::new();
    let mut stack: Vec<(usize, Mat4)> = roots.into_iter().rev().map(|r| (r, Mat4::IDENTITY)).collect();
    let mut visited = 0usize;
    while let Some((ni, parent)) = stack.pop() {
        visited += 1;
        if visited > 1_000_000 || ni >= nodes.len() {
            return err("invalid node graph");
        }
        let n = &nodes[ni];
        let m = parent * node_matrix(n);
        if let Some(ch) = n["children"].as_array() {
            for c in ch.iter().rev() {
                if let Some(c) = c.as_u64() {
                    stack.push((c as usize, m));
                }
            }
        }
        let Some(mi) = n["mesh"].as_u64() else { continue };
        let mesh = &j["meshes"][mi as usize];
        let name = n["name"]
            .as_str()
            .or(mesh["name"].as_str())
            .map(|s| s.to_string())
            .unwrap_or_else(|| format!("node{ni}"));
        let flip = m.determinant() < 0.0;
        let nm = m.inverse().transpose();
        let mut part = Part { name, tris: vec![], normals: Some(vec![]), colors: vec![] };
        for prim in mesh["primitives"].as_array().cloned().unwrap_or_default() {
            if prim["mode"].as_u64().unwrap_or(4) != 4 {
                continue;
            }
            let Some(pa) = prim["attributes"]["POSITION"].as_u64() else { continue };
            let pos: Vec<Vec3> = doc.vec3s(pa as usize)?.into_iter().map(|p| m.transform_point3(p)).collect();
            let nor: Option<Vec<Vec3>> = match prim["attributes"]["NORMAL"].as_u64() {
                Some(a) => Some(
                    doc.vec3s(a as usize)?
                        .into_iter()
                        .map(|v| nm.transform_vector3(v).normalize_or_zero())
                        .collect(),
                ),
                None => None,
            };
            let idx: Vec<u32> = match prim["indices"].as_u64() {
                Some(a) => doc.indices(a as usize)?,
                None => (0..pos.len() as u32).collect(),
            };
            let mut col = [0.8f32, 0.8, 0.8];
            if let Some(mat) = prim["material"].as_u64() {
                if let Some(c) = j["materials"][mat as usize]["pbrMetallicRoughness"]["baseColorFactor"].as_array() {
                    for k in 0..3 {
                        col[k] = c.get(k).and_then(|v| v.as_f64()).unwrap_or(1.0) as f32;
                    }
                } else {
                    col = [1.0, 1.0, 1.0];
                }
            }
            if nor.is_none() {
                part.normals = None;
            }
            for t in idx.chunks_exact(3) {
                let (a, mut b, mut c) = (t[0] as usize, t[1] as usize, t[2] as usize);
                if a >= pos.len() || b >= pos.len() || c >= pos.len() {
                    return err("index out of range");
                }
                if flip {
                    std::mem::swap(&mut b, &mut c);
                }
                part.tris.push([pos[a], pos[b], pos[c]]);
                part.colors.push(col);
                if let (Some(n), Some(pn)) = (&nor, part.normals.as_mut()) {
                    pn.push([n[a], n[b], n[c]]);
                }
            }
        }
        if !part.tris.is_empty() {
            parts.push(part);
        }
    }
    // de-duplicate names
    let mut seen = std::collections::HashMap::<String, usize>::new();
    for p in parts.iter_mut() {
        let c = seen.entry(p.name.clone()).or_insert(0);
        *c += 1;
        if *c > 1 {
            p.name = format!("{}#{}", p.name, c);
        }
    }
    if parts.is_empty() {
        return err("GLB contains no triangle meshes");
    }
    Ok(Scene { parts })
}
