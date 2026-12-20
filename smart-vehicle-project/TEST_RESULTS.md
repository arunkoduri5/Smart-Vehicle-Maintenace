# Verification

- 32 Python integration tests passed (`python -m pytest -q` from project directory).
- JavaScript syntax checks passed for `frontend/app.js` and `frontend/viewer.js`.
- BMW M4 GLB geometry/material inspection passed: all 30 meshes load, the car is upright and grounded, and tyre/logo/interior textures are preserved. Paint, glass and rubber finishes target material names verified against the actual asset. Bitmap decoding was substituted during this Node check; it does not validate GPU output.
- A DOM integration workflow against an isolated live backend passed: navigation, account creation, vehicle creation, full/partial refills, mileage calculation, due reminders, service completion, monthly expenses, dark/light modes, notifications and logout.
- Static frontend routes, direct page loads, self-hosted 3D dependencies, model signature and file-access isolation are tested.
- The DOM test substitutes the 3D renderer. GPU rendering, touch ergonomics and live visual layout could not be inspected because the available browser blocks the local server. Verify the viewer on a local WebGL2-capable browser.
- One Starlette/httpx TestClient deprecation warning remains. It does not affect application behavior.

These are local functional checks, not production capacity tests. No QA accounts or databases are included in the archive.

## 15-car catalog update

- Backend integration checks verify 15 cars, 90 refills, 30 services, 60 schedules, 30 reminders, independent owners, preserved custom vehicles, idempotent seeding, colour persistence/validation and matching model IDs.
- Every catalog asset is served locally and its declared paint/glass material names and embedded license are checked against the actual GLB.
- Node geometry checks loaded all five complete models. Source geometry counts and precise bounds were preserved during compatible static mesh batching. An unrelated, detached X6M object is excluded from framing; the source file remains intact. All models are upright, centred, grounded and fit to a 4.7-unit showroom length.
- Batching reduced the M8 from 920 to 105 meshes and the Challenger from 1417 to 100 meshes in the geometry check, without changing triangle counts. This is a draw-call reduction, not a measured GPU frame-rate claim.
- Actual OrbitControls traversed all four quadrants during a full automatic orbit.
- A DOM workflow against a live isolated backend verified demo login, 15 car cards, all five selected model asset paths, colour persistence to SQLite and propagation to the viewer, and non-duplicating reseeding. The renderer was substituted.
- The packaged sample SQLite database passed integrity checking and contains only fictional demo data and a public demo account.
- Live WebGL visuals and performance still require checking in the user's local browser.
