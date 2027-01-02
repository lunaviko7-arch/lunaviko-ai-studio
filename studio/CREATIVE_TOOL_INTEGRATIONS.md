# Optional creative-tool integrations

This integration layer is intentionally additive. Blender remains the primary
renderer for original Roblox-inspired 3D Shorts; FFmpeg remains the standard
final mux/export path. External tools are opt-in and must not block a normal
render when unavailable.

## Tool roles

| Tool | Studio role | Current integration stage |
|---|---|---|
| [REA Video](https://github.com/JuneYaooo/rea-video) | Analyse a permitted reference video and produce a shot-planning aid | Adapter scaffold; not installed or invoked automatically |
| [Video Shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | Reusable camera/motion recipes for product-style shots, adapted to original story scenes | Adapter scaffold; evaluate before runtime adoption |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Optional captions, titles, transitions and editable 2D overlay project | Existing optional renderer in `render_hyperframes.py` |
| [GSAP](https://github.com/greensock/GSAP) | Smooth title and motion-graphic animation inside the composition layer | Planned composition dependency; do not duplicate Blender animation |
| [Earshot](https://github.com/Leonxlnx/earshot) | Procedural sound-effect and ambience generation | Adapter scaffold; not installed or invoked automatically |

The machine-readable registry is `creative_integrations.json`. Inspect it with:

```bash
python studio/creative_integrations.py
```

## Integration rules

- No third-party repository is cloned or executed automatically.
- No package is added to the core requirements just to make an optional tool available.
- Keep the Blender scene/render path independent of Node.js and browser dependencies.
- HyperFrames/GSAP may create a separate overlay/editing project; they do not replace
  the Blender 3D scene renderer.
- REA Video may analyse reference footage only when the user has rights to use it.
  Its output must guide original shots, not reproduce another creator's film.
- Review each tool's current licence and all bundled fonts, footage, sounds and
  plugins separately before commercial use. Remotion and media assets can carry
  additional terms beyond Video Shotcraft's repository licence.
- Generated sound effects must be reviewed and mixed appropriately.
- No integration may upload, publish, or distribute a video automatically.

## Rollout

1. Keep this registry and its tests as the integration contract.
2. Add REA Video as a separate, optional pre-production adapter after its CLI/API
   interface is pinned and tested.
3. Add Video Shotcraft recipes as data/templates, not as a replacement renderer.
4. Extend the existing HyperFrames renderer with a GSAP composition template.
5. Add Earshot behind an optional sound-generation adapter with a fallback to the
   current audio pipeline.
6. Run unit tests, then a small local smoke test for each adapter before enabling it.

The registry intentionally distinguishes an existing renderer from a scaffold:
listing a tool here does not mean its package has been installed or its runtime
has passed an end-to-end test.
