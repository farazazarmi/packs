# Porsche 911 - "One road, sixty years" - the full pack

A spec film made for practice. Not affiliated with, sponsored or endorsed by Porsche.

## How it was built

1. **Idea.** One idea: a toy 911 drives through sixty years, in one take. Claude wrote the scenario shot by shot
   (`scenario.md`).
2. **References.** A six-view sheet and a detail sheet for each of the eight generations, plus the places on the
   road (`references/`). Made with an image model (Nano Banana in Google Flow), each checked against a list of facts
   and locked before any video was generated. Separate clean images work better than one crowded grid.
3. **Previz.** Before any AI video, Claude built all eight cars in Blender from scripts and flew ONE camera down
   the road for 57.5 seconds (`blender/`). Grey models, exact camera.
4. **Generate.** Happy Wan on Higgsfield, 720p. The previz goes in as the reference video, the sheets as reference
   images, and the prompt gives every file a job by name: `@video1` for the camera, an `@image` for each car and
   place. The take is too long for one request, so it was made in three pieces (19 s, 11 s, 30 s) and joined where
   something covers the whole frame: a tree trunk, the hill over the tunnel.
5. **Transform.** For each visible change of generation, Kling 4.5 Preview gets a first frame and a last frame cut
   from the finished body, three seconds apart, and builds the change in between. Drafted small first; only a draft
   that was right was made again at 1080p.
6. **Finish.** Stitch, upscale to 4K (Topaz Starlight), then the years, the title and the sound in the edit.

## Rules that saved the most time

- No text in the raw video. Years and titles are added in the edit, so they stay sharp and correctly spelled.
- Every reference file gets a job by name in the prompt, and the order of the files does not change.
- Say what must NOT be there: no driver, no lettering, no flash, no dissolve, no captions.
- Look at the frames of every result before paying for the next one. Remake only the stretch that is wrong.
- Join pieces where the frame is covered, never in the open.

## What is in the pack

- `prompts/` - all eleven prompts, exactly as they were sent.
- `scenario.md` - the timeline of the take.
- `blender/` - the scripts that build the eight cars and the previz.
- `skills/` - three Claude skills.
- `references/` - the reference sheets (cars, details, places).
