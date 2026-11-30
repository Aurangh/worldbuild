from _env import TOOL_URL, LAUNCH
import asyncio, json, pathlib
from playwright.async_api import async_playwright
# the floors file from the drawing tool loads straight into the tracker as one map with several floors;
# walls and closed doors block sight there, doors open with a click, and loading the file again after a redraw
# only replaces images and walls (fog, rooms, tokens and door states stay)
TRACKER_URL = (pathlib.Path(__file__).resolve().parents[2] / 'dm' / 'mapmakerdnd.html').as_uri()
BUILD = """(lower) => { const T = __md.TERRAINS, id = k => T.findIndex(t => t.key === k), M = __md.map;
  M.layers.splice(1); __md.setActiveLayer('base'); M.layers[0].name = 'Cistern';
  M.struct.objects = []; M.struct.stairs = []; M.struct.labels = []; M.hgt = null; M.name = 'Sewer cistern';
  M.struct.walls = [{ x1: 15, y1: 0, x2: 15, y2: 10, mat: 'stone', th: .3 }, { x1: 15, y1: 11, x2: 15, y2: 20, mat: 'stone', th: .3 }];
  M.struct.doors = [{ x: 15, y: 10, o: 'v', type: 'door' }, { x: 20, y: 5, o: 'h', type: 'window' }];
  __md.paintCells(0, 0, M.cols, M.rows, id(lower)); __md.paintCircle(10, 10, 4, id('water'));
  const up = newLayer('Upper shaft', { floor: true }); M.layers.push(up); __md.setActiveLayer(up.id);
  M.struct.walls = []; M.struct.doors = [];
  __md.paintCells(0, 0, M.cols, M.rows, id('wood')); __md.paintCircle(10, 10, 5, 255);
  __md.setActiveLayer('base'); syncLayerDOM(); renderAllLayers(); __md.structChanged(); }"""
async def export(pg, lower):
    await pg.evaluate(BUILD, lower)
    await pg.click('#bExport'); await pg.evaluate("() => document.getElementById('eFlBox').open = true")
    async with pg.expect_download() as dl: await pg.click('#eFloors')
    d = await dl.value; out = pathlib.Path.cwd() / d.suggested_filename; await d.save_as(out); await pg.click('#eCancel')
    return str(out)
FAR = "() => { let n = 0; for (let y = 4; y <= 16; y++) for (let x = 16; x <= 21; x++) if (!st.fog[y * st.cols + x]) n++; return n }"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**LAUNCH); errs = []
        dpg = await b.new_page(viewport={'width': 1400, 'height': 950}, accept_downloads=True)
        dpg.on('pageerror', lambda e: errs.append('draw: ' + str(e)))
        await dpg.goto(TOOL_URL); await dpg.wait_for_timeout(1200)
        f1 = await export(dpg, 'flag')
        j = json.load(open(f1)); print('file walls/doors', [(f['name'], len(f['walls']), f['doors']) for f in j['floors']])
        assert len(j['floors'][0]['doors']) == 1 and j['floors'][0]['doors'][0]['x1'] == 15 and j['floors'][1]['walls'] == []
        t = await b.new_page(viewport={'width': 1500, 'height': 950})
        t.on('pageerror', lambda e: errs.append('tracker: ' + str(e))); t.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        t.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await t.goto(TRACKER_URL); await t.wait_for_timeout(1200)
        await t.set_input_files('#floorfile', f1); await t.wait_for_timeout(1500)
        s = await t.evaluate("() => ({ title: st.title, grid: [st.cols, st.rows], fl: st.fl, floors: (st.floors||[]).map(f => [f.name, f.did]), bg: !!st.bgImg, walls: st.walls.length, doors: st.doors.length })")
        print('loaded', s); assert s['grid'] == [30, 20] and [f[0] for f in s['floors']] == ['Cistern', 'Upper shaft'] and s['bg'] and s['doors'] == 1, s
        # sight: a PC west of the wall sees nothing east of it until the door opens
        await t.evaluate("""() => { st.fog = st.fog.map(() => 1); st.autoFog = true;
          st.tokens.push({id: 3, name: 'Bree', letter: 'B', color: '#27ae60', size: 1, pc: true, vision: 60, x: 11, y: 10, fl: st.floors[0].id, conds: [], saves: {}, atks: [], hp: 9, maxHp: 9});
          revealAll(); touch(); }""")
        closed = await t.evaluate(FAR); near = await t.evaluate("() => st.fog.filter(v => !v).length"); print('closed door: seen beyond', closed, 'seen total', near)
        assert closed == 0 and near > 50
        await t.evaluate("() => { const r = document.getElementById('cv').getBoundingClientRect(); }")
        await t.evaluate("() => setTool('select')")
        # click the door on the canvas
        pt = await t.evaluate("() => { const r = cv.getBoundingClientRect(), V = viewBox(); return [r.left + M + (15 - V.x0) * st.cs, r.top + M + (10.5 - V.y0) * st.cs] }")
        await t.mouse.click(*pt); await t.wait_for_timeout(200)
        opened = await t.evaluate(FAR); print('door open:', await t.evaluate("() => st.doors[0].open"), 'seen beyond', opened); assert opened > 0
        await t.screenshot(path='tracker_door.png')
        # a PC on the upper floor, an enemy below
        await t.evaluate("""() => { swapFloor(1); st.tokens.unshift({id: 1, name: 'Aria', letter: 'A', color: '#2980b9', size: 1, pc: true, vision: 30, x: 3, y: 3, fl: st.floors[1].id, conds: [], saves: {}, atks: [], hp: 10, maxHp: 10});
          swapFloor(0); st.tokens.push({id: 2, name: 'Otyugh', letter: 'O', color: '#c0392b', size: 2, pc: false, x: 7, y: 7, fl: st.floors[0].id, conds: [], saves: {}, atks: [], hp: 30, maxHp: 30});
          swapFloor(1); touch(); }""")
        before = await t.evaluate("() => st.floors[0].bgImg.length")
        f2 = await export(dpg, 'cobble')
        await t.set_input_files('#floorfile', f2); await t.wait_for_timeout(1500)
        s2 = await t.evaluate("""() => ({ fl: st.fl, floors: st.floors.map(f => f.name), lowerFog: st.floors[0].fog.filter(v => v).length, doorOpen: st.floors[0].doors[0].open,
          tokens: st.tokens.map(k => [k.name, st.floors.findIndex(f => f.id === k.fl)]), img: st.floors[0].bgImg.length, msg: document.getElementById('msg').textContent })""")
        print('reloaded', s2)
        assert s2['floors'] == ['Cistern', 'Upper shaft'] and s2['fl'] == 1 and s2['doorOpen'] is True and s2['img'] != before, s2
        assert s2['tokens'] == [['Aria', 1], ['Bree', 0], ['Otyugh', 0]], s2
        snap = await t.evaluate("() => { const r = renderBase(900); return snapshotData(r.V, r.cs).tokens.map(k => k.name); }")
        print('player tokens', snap); assert snap == ['Aria'], snap
        # polygon room on the upper floor: a triangle with corners on grid intersections
        await t.evaluate("() => { const r = newRoom(); renderRoomOpts(); document.getElementById('roomSel').value = String(r.n); setTool('roompoly'); polyClick(2, 2); polyClick(12, 2); polyClick(2, 12); polyClick(2, 2); }")
        pr = await t.evaluate("() => [st.rooms.length, st.roomMap.filter(v => v).length, document.querySelectorAll('#roomSel option').length]"); print('polygon room', pr)
        assert pr[1] > 40 and pr[1] < 60 and pr[2] == 1, pr
        # the fog brush works again (it was shadowed by the world map's helper)
        fb = await t.evaluate("() => { setTool('fog'); document.getElementById('brush').value = '3'; const a = st.fog.filter(v => v).length; applyTool(20, 10, true); return st.fog.filter(v => v).length - a }")
        print('fog brush painted', fb); assert fb == 9, fb
        await t.screenshot(path='tracker_panel.png')
        # the top bar menus: File holds Load map; a click on an item closes the menu
        await t.click('.menu:nth-of-type(2) .mbtn'); await t.wait_for_timeout(100)
        assert await t.is_visible('#floorBtn'); await t.screenshot(path='tracker_menu.png')
        await t.keyboard.press('Escape'); assert not await t.is_visible('#floorBtn')
        # an old map with painted terrain: painted into the image, sight squares become walls
        old = await t.evaluate("""async () => { const pal = [{c:'#7d6608',n:'rock',los:true},{c:'#aed6f1',n:'water'},{c:'#cacfd2',n:'deck'}], cols = 10, rows = 8, terr = Array(cols*rows).fill(2);
          for (let y = 0; y < rows; y++) terr[y*cols+5] = 0;
          loadState({ v: 7, title: 'Old', cols, rows, palette: pal, terrain: terr, fog: Array(cols*rows).fill(0), roomMap: Array(cols*rows).fill(0), rooms: [], tokens: [], labels: [] });
          await new Promise(r => setTimeout(r, 800)); return { bg: !!st.bgImg, walls: st.walls.length, terrain: 'terrain' in st, palette: 'palette' in st, clear: losClear(2, 3, 8, 3) }; }""")
        print('old map', old); assert old['bg'] and old['walls'] == 16 and not old['terrain'] and not old['palette'] and old['clear'] is False, old
        print('errors', errs); await b.close()
asyncio.run(main())
