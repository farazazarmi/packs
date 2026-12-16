---
name: element-generation
description: How to generate images for a video - objects, textures, background plates, key frames, master illustrations to split into layers - using the user's own ChatGPT and Google Flow in their Chrome, and when to use paid generation instead. Covers which tool for which job, how to prompt for a matching set, how to get clean cutouts and pixel-aligned edits, and the checks before an image goes into an edit. Use whenever a piece needs a generated object, texture, plate, key frame or illustration, and before spending any credits on image or video generation.
---

# Element generation

Generated images are raw material, not the final look. A PNG laid on footage reads as "an image, not 3D" and has
been rejected. Generated elements either become textures and plates inside a Blender or Remotion scene, or they
are animated with real depth, light and motion.

## Which tool

| Job | Tool | Why |
| --- | --- | --- |
| A set of objects in one material language; a master illustration; a background plate with no people | ChatGPT images, in the user's Chrome | Included in their plan. Strong at whole, well-designed objects. Re-frames on edits. |
| Editing an existing image and keeping every pixel in place: remove the people, remove the hands, clean plate, change one thing | Google Flow image model, in the user's Chrome | Edits stay pixel-aligned, so layers still line up. |
| Turning an approved still or key frames into motion | Google Flow video | Has a monthly credit allowance - check the balance shown in the UI and say what a job will cost first. |
| Anything on Higgsfield | Only when the user allowed it for this project | Preflight the quote, state the credits, stay under the limit they gave. |

Model names and limits change. Read what the tool's own menu offers today and use the best image model listed
there; do not rely on a model name remembered from an earlier project. If a newer model appears, note it in the
project's `PROMPTS.md`.

Browser use: these run in the user's signed-in Chrome (Claude in Chrome tools). Never sign in, enter a password or
card, change the account or plan, or accept new terms - if a login or paywall appears, stop and tell the user.
Downloads go into the project's `work/gen/`.

## Prompting for a set

1. Write the **material and light sentence once** and paste it into every prompt of the set: material, finish,
   light direction, background, camera angle, lens. That is what makes eight objects look like one family.
2. One object per image, centred, whole (nothing cropped), on a plain background that contrasts with it, soft
   contact shadow or none. Ask for 3/4 view unless the scene needs another.
3. Say what must **not** be there: no text, no logos, no hands, no people, no extra props.
4. Never generate the client's logo, a real person's face, or on-screen text. Logos and type are added from the
   real files; real people come from real footage or real portraits.
5. Keep every prompt in `work/gen/PROMPTS.md` next to the file it produced, so a set can be extended later.

## Layers from one master

For illustrated or collage scenes: generate ONE master image, get it approved, then split it - ask for "only the
<thing>, everything else removed" per layer, and a clean plate with the things removed. All layers then share one
style and one light. ChatGPT extracts whole figures well but moves them (re-align by matching features); Flow
keeps pixels in place (best for clean plates). Props can be cut by difference matte: master minus clean plate.
Flow's filter can refuse some words for people - describe them neutrally ("adult woman singer").

## From image to something alive

- Object needed in real 3D (must rotate, catch moving light): model it in Blender (`blender-3d`) and use the
  generated image as reference or as its texture.
- Object that only needs depth and life: cut it out (`tools/matte.py`), then in Remotion give it a curved entry
  from depth, a slow 3D turn, a light sweep, a contact shadow and its own loop.
- Plate or background: add parallax layers, moving light or particles; never a frozen still for more than a beat.

## Checks before it goes in the edit

- Edges: no halo, no double edge, no soft box around the object. Hair and feet look real.
- Light direction matches the footage it sits in.
- Hands, numbers, letters, equipment mechanics: zoom in and look. Regenerate rather than hide.
- It matches the client's brief (palette, material story) and is not an element used for another client.
- Client export for brands that ask for it: strip AI/C2PA metadata on the final file.
