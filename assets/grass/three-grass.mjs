/** Build independently switchable grass clumps and short turf from two verified mesh buffers. */
const names = ["macro", "sward"];

async function meshFrom(THREE, record) {
  const { manifest, buffer } = record;
  if (!(buffer instanceof ArrayBuffer) || manifest.binary.endianness !== "little" ||
      buffer.byteLength !== manifest.binary.byteLength) throw new Error("Unexpected grass buffer layout");
  const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", buffer));
  const hex = Array.from(bytes, x => x.toString(16).padStart(2, "0")).join("");
  if (hex !== manifest.binary.sha256) throw new Error("Grass mesh hash mismatch");
  const geometry = new THREE.BufferGeometry();
  const materials = [];
  const selectors = [];
  try {
    for (const [name, width] of [["position", 3], ["color", 3], ["uv", 2], ["heightT", 1]]) {
      const attr = manifest.attributes[name];
      if (attr.itemSize !== width || attr.componentType !== "float32" ||
          attr.count !== manifest.attributes.position.count || !Number.isSafeInteger(attr.count) ||
          attr.count <= 0) throw new Error("Invalid grass attribute " + name);
      geometry.setAttribute(name, new THREE.BufferAttribute(new Float32Array(buffer, attr.byteOffset, attr.count * width), width));
    }
    const index = manifest.index;
    if (index.componentType !== "uint32" || index.itemSize !== 1 || index.count % 3 !== 0) {
      throw new Error("Invalid grass triangles");
    }
    const ids = new Uint32Array(buffer, index.byteOffset, index.count);
    if (ids.some(id => id >= geometry.attributes.position.count)) throw new Error("Triangle index outside grass vertices");
    geometry.setIndex(new THREE.BufferAttribute(ids, 1));
    let first = 0;
    for (const group of manifest.groups) {
      if (group.firstIndex !== first || group.indexCount <= 0 || group.indexCount % 3 !== 0) {
        throw new Error("Invalid grass draw group");
      }
      const mat = new THREE.MeshStandardMaterial({
        color: 0xffffff, vertexColors: true, roughness: 0.91, metalness: 0, side: THREE.DoubleSide
      });
      geometry.addGroup(first, group.indexCount, materials.length);
      materials.push(mat);
      selectors.push({ domain: group.domain, module: group.module, material: mat });
      first += group.indexCount;
    }
    if (first !== ids.length) throw new Error("Draw groups do not cover grass geometry");
    geometry.computeVertexNormals();
    geometry.computeBoundingSphere();
    const mesh = new THREE.Mesh(geometry, materials);
    mesh.userData.sourceSHA256 = hex;
    return { mesh, selectors };
  } catch (error) {
    geometry.dispose();
    for (const m of materials) m.dispose();
    throw error;
  }
}

export async function createGrassLayers(THREE, { macro, sward }) {
  if (sward.manifest.provenance.macroBinarySHA256 !== macro.manifest.binary.sha256 ||
      sward.manifest.provenance.ledgerSHA256 !== macro.manifest.provenance.ledgerSHA256) {
    throw new Error("Grass clumps and short turf must share the same frozen site");
  }
  for (const record of [macro, sward]) {
    if (record.manifest.units !== "metres" || record.manifest.up !== "+Z") {
      throw new Error("Expected grass meshes in metres with +Z up");
    }
  }
  const group = new THREE.Group();
  const layers = new Map();
  function dispose() {
    group.removeFromParent();
    for (const { mesh } of layers.values()) {
      mesh.geometry.dispose();
      for (const mat of mesh.material) mat.dispose();
    }
    group.clear();
    layers.clear();
  }
  try {
    // Sequential creation lets us release the first layer if the second file fails validation.
    for (const [name, input] of [["macro", macro], ["sward", sward]]) {
      const layer = await meshFrom(THREE, input);
      layer.mesh.name = name;
      layers.set(name, layer);
      group.add(layer.mesh);
    }
  } catch (error) {
    dispose();
    throw error;
  }
  return {
    group,
    setLayerVisible(name, visible) {
      if (!names.includes(name) || !layers.has(name)) throw new Error("Unknown or disposed grass layer");
      layers.get(name).mesh.visible = Boolean(visible);
    },
    setModuleVisible(name, domain, module, visible) {
      const matches = layers.get(name)?.selectors.filter(item => item.domain === domain && item.module === module);
      if (!matches?.length) throw new Error("Unknown grass layer/domain/module");
      for (const item of matches) item.material.visible = Boolean(visible);
    },
    dispose
  };
}
