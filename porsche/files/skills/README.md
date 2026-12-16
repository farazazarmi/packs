# Claude skills

Three of the skills Claude worked from on this film. A skill is a folder with a `SKILL.md`: instructions Claude
loads when a job calls for them.

To use them in Claude Code, copy the folders into your project's `.claude/skills/` (or `~/.claude/skills/` for every
project). Claude then picks a skill up by its description, or you name it.

- `blender-3d` - art direction and build method for anything made in Blender from scripts: materials, light,
  camera, animation, render settings.
- `element-generation` - how to generate reference sheets, objects and plates as one matching set, and the checks
  before an image goes into an edit.
- `video-frame-qa` - a frame-by-frame check of every render: contact sheets of all frames, frozen frames, one-frame
  pops, on-screen text read back. `scripts/qa.py` needs python with numpy and opencv, ffmpeg, and macOS for the text
  reading (`ocr.js`).

They are written for one workspace, so they mention folders and other skills that are not in this pack. Change
them to your own set-up: they are plain text.
