# Water for Three.js

An original meter-scale water material for small landscape pools. It captures the current opaque bed and depth, refracts that image through the water mesh, and attenuates it over the reconstructed underwater path. The surface mesh supplies the shoreline and holes. Two time-dependent normal layers work in world meters. The realistic profile uses smooth normals. The lowpoly profile calculates normals on a stationary triangular lattice.

![Three profiles in one pool](comparison.webp)

[Same-camera motion](motion.webp) · [Measured sample](sample.json) · [Meter and layer contract](contract.json)

~~~js
import { createWaterProvider } from './water.mjs';

const water = createWaterProvider(THREE, {
  renderer, scene, surface, up: [0, 0, 1], axisU: [1, 0, 0], metersPerUnit: 1
});
function draw(seconds) {
  water.prepare(camera, {
    mode: 'lowpoly', timeSeconds: seconds,
    layers: { caustics: true, ripple: false }
  });
  renderer.render(scene, camera);
}
~~~

Pass a flat water mesh and an opaque submerged bed, banks and islands. An above-water perspective or orthographic camera can use the entire output viewport. Use `excludeFromCapture` for additional objects to hide during capture. Conventional WebGL depth, linear capture and one output color conversion are required. Reprojection near discontinuities, shorelines or the viewport edge falls back to an unshifted sample.

Select `mode: 'original'` to restore the mesh's source slot. Other controls include the two modes, `waveTimeSeconds`, `causticTimeSeconds` and the named layers in the contract. The caustic layer uses a procedural F2–F1 approximation sampled at the submerged hit. The reflection uses sky color, Fresnel and a fixed directional highlight.

The [independent fixture](basin-demo.mjs) accepts `createBasinDemo(THREE, canvas)` and returns `frame(options)`. All fixture geometry, shaders and previews are original to this package. Tested with Three.js r185, WebGL2 and an Intel D3D11 adapter. Call `water.dispose()` on removal. Offline callers provide their own Three.js runtime.
