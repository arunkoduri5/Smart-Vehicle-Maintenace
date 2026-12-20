# Third-party asset notices

## Three.js

Three.js 0.180.0 — MIT License, copyright Three.js authors. The full license is bundled at `frontend/vendor/three/LICENSE`. The project includes selected loaders, controls and environment modules from this version.

Source: https://github.com/mrdoob/three.js/tree/r180

## Bundled car models

Original GLB geometry, textures and embedded asset attribution are retained. Runtime adjustments apply the saved paint colour, glass finishes, studio lighting and normalized placement. Compatible opaque static meshes are batched for fewer draw calls. One tiny detached X6M object (`Object_42`) is excluded at runtime to avoid distorting the framing. The source asset is unchanged.

### BMW M4 Competition

File: `frontend/assets/cars/bmw-m4.glb`.

Creator: 𝙎𝙍𝙏 𝙋𝙚𝙧𝙛𝙤𝙢𝙖𝙣𝙘𝙚™ (https://sketchfab.com/TheRealSRT).

Original source: https://sketchfab.com/3d-models/bmw-m4-competition-m-package-5c0a2dafb1ad408d9fc9eeef9aee531b

License: CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/).

### BMW M8 Coupe

File: `frontend/assets/cars/bmw-m8.glb`.

Creator: Outlaw Games™ (https://sketchfab.com/WarEntertainment).

Original source: https://sketchfab.com/3d-models/2020-bmw-m8-coupe-f69bc7c528804552b2ff032d7c1e9fb4

License: CC-BY-NC-4.0 (http://creativecommons.org/licenses/by-nc/4.0/).

### BMW X6M Competition

File: `frontend/assets/cars/bmw-x6m.glb`.

Creator: vecarz (https://sketchfab.com/heynic).

Original source: https://sketchfab.com/3d-models/bmw-x6m-competition-assetto-wwwvecarzcom-3979a908081948e0971f5a5380b60a0f

License: CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/).

### Dodge Challenger R/T

File: `frontend/assets/cars/dodge-challenger.glb`.

Creator: vecarz (https://sketchfab.com/heynic).

Original source: https://sketchfab.com/3d-models/dodge-challenger-rt-wwwvecarzcom-73b11a33ba8c4a64a7c06ebb0fe7a93a

License: CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/).

### Toyota Supra MK4 A80

File: `frontend/assets/cars/toyota-supra.glb`.

Creator: temich (https://sketchfab.com/temich_).

Original source: https://sketchfab.com/3d-models/toyota-supra-mk4-a80-61d402d6de904374bfe5a98907c85b1d

License: CC-BY-NC-4.0 (http://creativecommons.org/licenses/by-nc/4.0/).

Download copies for M8, X6M, Challenger and Supra: https://github.com/Vivekkk-1/3D-Models/tree/main/Cars . M4 copy: https://github.com/coopercodes/bmwGLB . The embedded per-asset licenses govern the models, separately from the repositories or application code. BMW M8 and Toyota Supra are **non-commercial** assets (CC BY-NC 4.0); replace them before commercial reuse. All creators are credited in the dynamic viewer credits. Names and emblems belong to their respective owners; no endorsement is implied.

## Draco decoder

Bundled from the Three.js 0.180.0 package. Draco is Apache License 2.0, copyright The Draco Authors. See `frontend/vendor/three/draco/README.md`. The Apache 2.0 license text is included in `frontend/vendor/three/draco/LICENSE`.

## Fallback vehicle image

`frontend/assets/bmw-m4-preview.png` is an original generated BMW M4 illustration used while loading and when WebGL is unavailable. It is a static fallback, not an interactive 3D rendering or a photograph of the user's car. Created using the built-in image-generation tool; the transparent PNG alpha is preserved.

Generation prompt: photorealistic dark metallic blue BMW M4 Competition G82 two-door coupe, stock body, closed roof, accurate BMW badge and twin kidney grille, black rubber tyres, dark graphite multi-spoke wheels, clear subtly tinted windows, dark interior; front three-quarter view, nose facing left, entire vehicle visible; soft neutral studio lighting, controlled paint highlights and soft contact shadow; transparent background, no people, pedestal, scenery, captions or watermark.
