# Roblox-style shorts — 3D render

Blender 5.2.3 (Eevee) scenes for animated shorts. `.github/workflows/render.yml` renders every shot on its own runner;
`gh_render.sh` triggers it, waits and downloads the frames into `<project>/shots/`.
`render_hybrid.sh` does the same while this Mac renders the first third of the shots, so both finish together.
The 3D text font is Fredoka Bold (SIL Open Font License, see `fonts/OFL.txt`), so frames from both machines match.
Audio, voices and music are not in this repository.
