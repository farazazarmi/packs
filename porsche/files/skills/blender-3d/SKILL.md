---
name: blender-3d
description: Art direction and build method for anything made in Blender - a single 3D element for a reel, a rotating sprite set, an in-world motion poster, or a whole ad film made in 3D. Covers the look (materials, textures, lighting, camera, lens, colour), animation and physics, render settings that work on this Mac, and how renders reach Remotion. Use whenever a piece needs a real 3D object, a 3D scene, 3D type, a camera move through a world, glass/metal/ceramic/neon materials, or when the user says something looks flat, like an image, static, templated or "not 3D", or asks for a Blender look.
---

# Blender 3D

Blender runs headless from Python scripts: `/Applications/Blender.app/Contents/MacOS/Blender -b -P script.py -- args`
(written against Blender 5.x). Every scene is a script kept in the project's `work/blender/`, so a change
is an edit and a re-render, never a manual rebuild. Renders over ~2 minutes run in the background.

Keep the scripts of earlier scenes and read the closest one before writing a new one.

## 1. Direct it first

Decide these before any modelling, in one short paragraph, and check them against the client's brief:

- **The idea.** What does this object or world mean for the line being said? An object that means nothing is cut.
- **Material story.** Two or three materials that belong to the brand, used everywhere in the piece
  (for example: a dental clinic - glossy white ceramic + brushed gold + sapphire glass; a pilates studio - liquid glass in magenta, violet and cyan; a gym - glossy coated plastic, a ribbon in the brand colours, neon glass). Never reuse another client's set.
- **Light story.** Where is the key, what colour is the rim, what does the object reflect?
- **Camera.** Lens and move. One motivated move beats three small ones.

## 2. Materials and textures

Principled BSDF, set by input name and guarded (`if k in p.inputs`) so scripts survive version changes.

- **Nothing is perfectly clean.** A flat colour with one roughness value is what reads as "AI template". Break it up:
  noise or a scratch map into Roughness (small range, e.g. 0.15-0.35), a faint bump, a gradient across the object
  (Texture Coordinate -> Separate XYZ -> Map Range -> Color Ramp), fingerprints or brushing on metal
  (anisotropic or a stretched noise).
- **Bevel every edge.** Sharp CG edges catch no light. Bevel modifier or curve bevel, 3+ segments.
- **Glass and liquid:** low roughness (~0.08), Coat Weight 1 with coat roughness ~0.03, IOR ~1.45, some transmission,
  a little subsurface and thin-film for the iridescent edge, slight emission from the same ramp so it never goes
  dead black. Give it something to refract: glass in an empty world looks grey.
- **Metal:** Metallic 1, roughness 0.2-0.4 with variation, and an environment worth reflecting. Gold is
  about (1.0, 0.77, 0.34) linear-ish, not yellow.
- **Ceramic / glossy plastic:** base colour + Coat Weight 0.6-1, soft roughness.
- **Emission / neon:** emissive core plus bloom (compositor glare), and let it light nearby surfaces. An emissive
  object that lights nothing looks pasted on.
- **Image textures** (logo on a surface, generated texture, screen content): Cubic interpolation, correct colour
  space (sRGB for colour, Non-Color for roughness/normal maps). The logo is always the client's untouched file,
  mapped on, never re-drawn.
- **Transparency in EEVEE:** blended materials break depth of field - set `surface_render_method = "DITHERED"`.

## 3. Lighting

- Three area lights as a start, never a single flat one: a large soft **key** (45 degrees, slightly warm or brand
  tinted), a **fill** at a third of the key, and a strong narrow **rim** from behind in the accent colour to cut the
  object out. Disk-shaped areas with Track To on the subject, so they stay aimed when things move.
- **The world is half the lighting.** Reflective objects show the environment: use a gradient world in brand
  colours, or the footage's own background frame as the backdrop/world when the object must sit in real footage, so its reflections match the shot.
- For a moving camera, parent a key and a rim to the camera rig so every subject stays sculpted.
- Elements composited over footage need a real **contact shadow**: shadow-catcher plane, rendered as its own pass.
- Light can animate: a sweep across a logo, a glint travelling along an edge, a pulse on the beat. Static light on a
  moving object looks cheap.
- Check the result at phone size. If the silhouette does not read in a 300 px thumbnail, add rim or contrast.

## 4. Camera

- Real focal lengths: 35-50 mm for worlds, 60-85 mm for single objects (less distortion, more premium).
- Depth of field with a focus target (an empty), not a fixed distance, and pull focus between subjects.
- Paths are **splines through keys** (Catmull-Rom, continuous velocity). The camera never stops dead and never
  starts from rest mid-shot. Ease in at the very start, ease out at the very end only.
- Add a touch of life: slow drift or a few millimetres of handheld noise on holds.
- Motion blur on (shutter ~0.5) for anything fast.

## 5. Animation and physics

- An element arrives fast, settles, lives in a slow loop, then **changes into** the next thing (shape keys, morphs,
  one object's motion carrying the cut). No pops, no two elements animated the same way.
- Loops must wrap invisibly: match position and velocity at the seam.
- Physics is real or it is not shown: ropes and strings are simulated chains that bend and whip; hanging things
  swing with damping; vehicles point along their path tangent and bank; heavy things have weight (overshoot and
  settle). Scrub every moving object before render and ask whether it obeys physics and its path.
- Text and logo belong **in the world** for posters and ad pieces: signs, engraved surfaces, screens, extruded 3D
  type - not flat type laid on top afterwards. All words fully built before any exit.
- Time everything from the audio: read word timings and beat grid, drive keyframes from those numbers.

## 6. Render

| Use | Engine | Settings |
| --- | --- | --- |
| Element sprites and stills, glass and metal that must look real | Cycles | ~26 samples + denoise, adaptive threshold 0.03, `film_transparent`, PNG RGBA, view transform Standard (keeps brand colours exact for compositing) |
| Long camera moves, full films | EEVEE | raytracing on, 64 TAA samples, AgX + "Medium High Contrast", motion blur, bloom via compositor |

- Guard engine names and settings with `hasattr` / try (the EEVEE identifier changed between versions).
- Render a few stills first (start, middle, end, and the busiest frame). Look at them. Only then render the range.
- For Remotion: transparent PNG sequences or yaw sprite sets into `studio/public/<slug>/el/`, at the size they
  will be shown (do not render 4K for a 300 px element). 30 fps to match the studio unless the comp says otherwise.
- Full films: render PNG frames, then encode with ffmpeg. Never render straight to a video file - one crash loses everything.

## 7. Before showing anything

1. Does it look made for this brand, or could it be dropped into any client's video? If the second, redo the material and light story.
2. Flat? Add bevels, roughness variation, a rim light, a real environment.
3. Static? Something must move in every hold: light, camera, the object itself.
4. Run `video-frame-qa` on the render: pops, frozen frames, flicker, half-built text.
5. Inside Instagram's safe area when it is composited (see `motion-style`).

## Whole ad in Blender

Same rules, plus: write the script and timing first (`reel-scenario`), score the music early (`ad-music-scoring`)
and animate to it, build one continuous world rather than separate scenes, show the user key frames for approval
before the long render, and budget render time honestly (say how long it will take before starting).

## Where assets come from

Only sources with a clear licence. Everything downloaded goes to `tools/assets/<type>/` (shared, reusable) with the
source URL in a `SOURCES.md` beside it. Say what is being downloaded (name, site, size) before fetching it.

| Need | Source | Licence |
| --- | --- | --- |
| HDRI environments (studio softboxes, city night, sunset), PBR textures, some models | polyhaven.com | CC0 - any use, no credit needed. Download from the site; its live API has separate terms, read them before scripting against it. |
| PBR materials: metal, concrete, fabric, wood, scratches, fingerprints, imperfections | ambientcg.com | CC0 |
| Fonts for 3D type | Already in `studio/public/fonts/` (Fontshare and Google Fonts families). New ones only from fontshare.com or fonts.google.com. | free for commercial use; check each family's licence page |
| Brand logos, real people | The client's own files only | - |

Not allowed: ripped models, "free download" mirror sites, paid-marketplace assets without a receipt from the user,
anything whose licence page cannot be found. If a needed asset is not on a CC0 source, model it or generate a
texture (`element-generation`).

Choosing an HDRI: studio softbox HDRIs for product-style objects (clean, controllable reflections); a real location
HDRI only when the scene is meant to be in that kind of place. Rotate it until the reflection falls where the
shape needs it, and keep area lights on top for the key and rim - an HDRI alone is flat.

## Camera moves (pick by meaning)

| Move | Says | Notes |
| --- | --- | --- |
| Push in (dolly) | This matters, come closer | Slow for weight, fast for impact |
| Pull back / reveal | Here is the bigger picture | Start on a detail that turns out to be part of something |
| Orbit / arc | Look at this object | 20-60 degrees is enough; full spins read as a turntable demo |
| Crane / boom up or down | Arrival, scale | Pair with a tilt to keep the subject framed |
| Truck (sideways) with parallax | Travel, progress, a list of things | Needs foreground objects to sell depth |
| Follow / lead | We are going somewhere with the subject | Keep slight lag, then catch up |
| Dolly zoom | Unease, realisation | Once per film at most |
| Whip pan | Energy, a cut hidden in motion blur | Match direction and speed on both sides of the cut |
| Rack focus | Now look at this instead | Needs shallow depth of field |
| Top-down to eye level | From plan to reality | Good for maps and layouts |
| Fly-through (through a ring, a letter, a doorway) | Entering a new idea | The object flown through should be the outgoing subject |
| Locked-off | Calm, authority | Then something in frame must move |

Lens language: 24-35 mm feels wide, fast and energetic (gym, music); 50 mm neutral; 85 mm+ calm, premium,
compressed (clinic, product). Low angle = power, high angle = overview, eye level = trust.

## Transitions (the outgoing thing causes the incoming thing)

Object wipe (something crosses frame and carries the cut) - match cut on shape (circle to circle) - morph (shape
keys or one mesh becoming another) - whip or spin with motion blur - push through (camera enters the object, exits
in the next scene) - light: flash, sweep, bloom-out and bloom-in - focus: blur out, refocus on the new subject -
mask by a 3D form (letter, logo, ring grows to fill frame) - cut on the beat with no effect at all (often the
strongest in gym and music pieces).

One family of transitions per film, each one tied to what is said at that moment. Calm clients: morphs, focus,
light. Energetic clients: whips, hard beat cuts, object wipes.
