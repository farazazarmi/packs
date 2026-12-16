---
name: video-frame-qa
description: Frame-by-frame quality check for every video or motion poster before it is shown or delivered. Use after EACH render (each scene, each motion poster, each final film) and before moving on to the next piece of work - extracts every frame into numbered contact sheets, flags pops, frozen and blank frames, reads all on-screen text (brand spelling), and lists exactly what to inspect by eye. Use whenever the user asks to check, review, verify or "see all the frames/pixels" of a video.
---

# Video frame QA

A video is not done until every frame has been looked at. The client notices single-frame details: a sleeve cut open on a hand, letters showing before they animate in, a halo around a head, a logo that resembles another brand. This skill makes that check systematic.

## When

- After every render, before showing it or moving to the next scene/video. One video at a time: render -> QA -> fix -> re-render -> QA again until clean -> next.
- Before building any delivery zip: run it on every video in the zip.

## Step 1 - automatic pass

```bash
python3 -I ~/.claude/skills/video-frame-qa/scripts/qa.py VIDEO.mp4 OUTDIR [--ref FINAL_STILL.png] [--sheet-fps 12]
```

- Every frame by default (use `--sheet-fps 12` only for long films over ~30 s, and then still view the fast-motion parts at every frame).
- Brand spelling: `qa.py` collects all on-screen text in `alltext`; add your own brand's rules there.
- `--ref` compares the last frame with the approved still (motion posters).
- Exit code 1 = an automatic check failed. Fix first.

## Step 2 - look at everything (required, not optional)

Open with the Read tool:
1. **Every** `OUTDIR/sheets/sheet_*.jpg` - all frames, in order. Do not sample.
2. `OUTDIR/pops.jpg` - full-size crops of the biggest frame-to-frame changes (frame before / frame / after).
3. Then full-size crops (crop the frame, do not shrink it) of every element that moves fast, enters, exits, or touches another layer. Make them with a short python/cv2 snippet from the video.

On every frame check:
- **Cut-outs and layers**: no cut lines, no missing pieces, no open/hollow ends (sleeves, cuffs, collars, hands, hair), no halos or outlines from a layer behind, no hard straight edges where something should be soft, no holes.
- **Layer order**: what passes in front must be in front from its first frame; nothing appears before it animates in (no pieces of the finished poster baked into a moving layer).
- **People**: real faces only (never AI-changed), no head shake, same size as the body behind, no double/ghost faces during entrances.
- **Text**: spelling, brand casing exactly as the brand writes it, nothing cut by the frame edge unless intended, no stray letters.
- **Icons/props**: nothing that resembles another brand's logo (e.g. a paper plane = Telegram).
- **Motion**: no one-frame pops, jumps, flicker, frozen stretches that are not intended, no element snapping into place.
- **Colour**: the brand's palette only.
- **Edges of frame**: corners clean (no "+" marks), no black or crushed borders (the script flags them), safe area respected.
- **Sound**: listen-check proxies - no clipped peaks, no hiss beds (each effect denoised, no constant-noise ambience), no sound reused, every effect lands on its action.

## Step 3 - log, fix, repeat

Write findings to `OUTDIR/findings.md` as a list: frame number(s), what, where, cause, fix. Fix the cause in the source (layer, script, mask), re-render, and run Steps 1-2 again on the new render. Only when a full pass finds nothing:
- say so plainly to the user, with the number of frames checked,
- then move on to the next video.

Never tell the user a video is fixed or ready without a clean pass of this skill on the exact file being delivered.
