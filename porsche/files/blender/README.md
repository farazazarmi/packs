# Blender scripts

Written by Claude for Blender 5.x. They build everything from code: there is no .blend file to download.

- `cars911.py` - the eight 911 generations as eight separate models, each from its published length, width, height,
  wheelbase and tyre sizes. Previz models: right size, recognisable, not CAD.
- `lineup.py` - renders four views of each model, to check them against the reference sheets.
      Blender -b -P lineup.py
- `previz911.py` - the whole 57.5 s take: the road, the forest, the tunnel, the bridge, the lookout, the eight cars
  and ONE camera on a spline. Its render is what goes into the video model as the reference video.
      Blender -b -P previz911.py -- --stills 0.5,3.7,13.75     stills at these times (seconds)
      Blender -b -P previz911.py -- --render                   every frame as JPEG (it resumes if stopped)
      Blender -b -P previz911.py -- --blend                    saves a .blend to open and scrub

The three files sit in one folder. The previz is grey on purpose. The video model takes the camera path, the timing and where the car sits in the
frame from it, and takes how everything looks from the reference sheets.
