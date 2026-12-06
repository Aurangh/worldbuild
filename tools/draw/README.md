# Map Drawing — source

The tool ships as one standalone file, `site/draw/index.html`. Its source lives here and is
joined into that file by a small build step, so the published tool stays a single offline file.

```
tools/draw/index.template.html   page markup and styles, with a /*@modules*/ marker for the script
tools/draw/src/*.js              the script, in numbered files joined in order (one shared scope)
tools/draw/build.py              writes site/draw/index.html   (--check: fail if it is out of date)
tools/draw/check.py              build is current + no duplicate top-level names
tests/draw/run.py                browser tests (Playwright); any page error fails the run
```

## Editing

1. Edit a file in `tools/draw/src/` (or the template).
2. `python3 tools/draw/build.py`
3. `python3 tools/draw/check.py && python3 tests/draw/run.py`
4. Commit the source and the rebuilt `site/draw/index.html` together.

Formatting: `npx prettier@3 --config tools/draw/.prettierrc.json --write tools/draw/src/*.js`

All files share one global scope, as in the single file: a top-level function or constant
with a name already used elsewhere silently replaces the earlier one. `check.py` refuses that.

## Where things are

| File | What it holds |
| --- | --- |
| 00-core.js | constants, sun and season state, small utilities |
| 01-terrain.js | terrain list (append only: saved maps store indices), colour ramps |
| 02-textures.js | procedural, tileable terrain textures |
| 03-map-grid.js | map state, square and hex grid geometry |
| 04-walls-stairs-doors.js | walls, wall materials, wall chains, all stair shapes, doors, structure drawing |
| 05-objects.js | object registry and the core objects (nature, dungeon, furniture, camp, world icons) |
| 06-packs.js | theme pack objects (Japan, caverns, jungle, ships, steampunk), great tree, fireplaces |
| 07-sprites-roofs-labels.js | object sprites and seasons, object drawing, roofs, labels |
| 08-lighting.js | light presets, night and time of day, light blocking |
| 09-render-view-layers.js | renderer, exports, view, layers |
| 10-heights.js | ground height and relief styles |
| 11-stair-tools-editing.js | stair drawing tools, overlay, measuring, structure editing |
| 12-input.js | painting, undo, pointer, touch and pen |
| 13-panels-keyboard.js | side panel, packs, layers panel, palette, keyboard |
| 14-storage-dialogs-boot.js | saving (IndexedDB), project files, dialogs, start-up |

## v1.0 (November 2026)

The tool as it ships in v1. Changes after v1 are bug fixes unless a new version is planned.

- **Maps:** square or hex grids, map size and square/hex size set at creation; saved in the browser, exported as images for the combat tracker, and as project files.
- **Terrain:** 60+ painterly, tileable terrains with a wide palette and recolouring; seasons; fill, brush and soft edges.
- **Structure:** walls in many materials (stone, wood, cave, fortress wall-walk, balustrade, hull, bamboo, brass, iron), rectangular, polygon and round rooms; doors, double doors, windows, portcullises, archways, shoji and secret doors, on straight or diagonal walls; roofs.
- **Stairs:** straight, curved, spiral in a narrow pillar, grand (imperial) and half-turn (U or L), all with heights and up arrows.
- **Objects:** 140+ objects in core tabs and theme packs (Japan, caverns, jungle and coast, ships and docks, steampunk), scatter brushes; select, move, rotate with the knob, resize, recolour.
- **Light and time:** time of day, night with walls and closed doors blocking light, D&D 3.5 / 5e light presets with bright and shadowy rings, cone lights, glowing terrain.
- **Height:** ground height in 5 ft steps with natural cliffs or map contours; shadows that follow the sun; tall objects cast longer shadows.
- **Layers:** overlay layers with opacity and visibility; roofs and tree canopies switch.
- **Floors:** the base is the lowest floor and a layer marked 🏛 starts the next one up (layers named like *floor*, *level* or *basement* count as floors until you say otherwise); other layers go with the floor below them. Export → *Floors for the tracker* writes one `.floors.json` with an image per floor, lowest first (`kind: map-floors`, `gct: 1`, `grid {cols, rows, px, ft}`, `floors [{id, name, src, walls, doors}]`). `walls` are the pieces that block sight, as `[x1, y1, x2, y2]` in squares (windows, archways, portcullises and shoji let sight through); `doors` are the doors, double doors and secret doors as `{x1, y1, x2, y2, type}`, which the tracker can open and close. The tracker's 🏛 Load floors reads it with no cropping; loading it again after a redraw replaces only the images and walls, and keeps fog, rooms, tokens and door states.
- **Input:** mouse, keyboard shortcuts, touch and pen (Android tablets).

## Full moon (December 2026)

- **Full moon** time of day: a low moon just risen in the east. Shadows run long to the west; outdoors takes a silver light, edges facing the moon catch a pale rim, fires and lamps still glow warm.
- **Indoors** stays plain night: under a roof, or, on maps with no roofs, anywhere closed in by walls (cave walls and balustrades never close a room). East-facing windows and archways throw moonlight onto the floor inside, window bars and all.
- **Open sky** (☾ on each floor in Layers): off means underground or closed in, plain night. Floors named basement, cellar, sewer, cave, crypt, dungeon… start off; the base floor also goes by the map's name.
- **Water** under the moon is darker than the land, with silver glints in wind-ruffled patches that stop where a moon shadow falls, and a silver surf line along the shore. At every lit time of day, fires and lamps near water leave warm flecks on the ripples.
- **Flames** object (Camp): open fire with no stones round it, for burning decks, fires on water, blazing brush. It gives campfire light and casts no shadow.
- Not yet: the tracker's dim-light rule for moonlit floors.
