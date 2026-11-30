from _env import TOOL_URL, LAUNCH
import asyncio, json, pathlib
from playwright.async_api import async_playwright
# the floors file from the drawing tool loads straight into the tracker as one map with several floors,
# and loading it again after a redraw only replaces the images
TRACKER_URL = (pathlib.Path(__file__).resolve().parents[2] / 'dm' / 'mapmakerdnd.html').as_uri()
BUILD = """(lower) => { const T = __md.TERRAINS, id = k => T.findIndex(t => t.key === k), M = __md.map;
  M.struct.objects = []; M.struct.walls = []; M.struct.stairs = []; M.struct.doors = []; M.struct.labels = []; M.hgt = null; M.name = 'Sewer cistern';
  M.layers.splice(1); __md.setActiveLayer('base'); M.layers[0].name = 'Cistern';
  __md.paintCells(0, 0, M.cols, M.rows, id(lower)); __md.paintCircle(10, 10, 4, id('water'));
  const up = newLayer('Upper shaft', { floor: true }); M.layers.push(up); __md.setActiveLayer(up.id);
  __md.paintCells(0, 0, M.cols, M.rows, id('wood')); __md.paintCircle(10, 10, 5, 255);
  __md.setActiveLayer('base'); syncLayerDOM(); renderAllLayers(); __md.structChanged(); }"""
async def export(pg, lower):
    await pg.evaluate(BUILD, lower)
    await pg.click('#bExport'); await pg.evaluate("() => document.getElementById('eFlBox').open = true")
    async with pg.expect_download() as dl: await pg.click('#eFloors')
    d = await dl.value; out = pathlib.Path.cwd() / d.suggested_filename; await d.save_as(out); await pg.click('#eCancel')
    return str(out)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**LAUNCH); errs = []
        dpg = await b.new_page(viewport={'width': 1400, 'height': 950}, accept_downloads=True)
        dpg.on('pageerror', lambda e: errs.append('draw: ' + str(e)))
        await dpg.goto(TOOL_URL); await dpg.wait_for_timeout(1200)
        f1 = await export(dpg, 'flag')
        t = await b.new_page(viewport={'width': 1500, 'height': 950})
        t.on('pageerror', lambda e: errs.append('tracker: ' + str(e))); t.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        t.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await t.goto(TRACKER_URL); await t.wait_for_timeout(1200)
        await t.set_input_files('#floorfile', f1); await t.wait_for_timeout(1500)
        s = await t.evaluate("() => ({ title: st.title, grid: [st.cols, st.rows], fl: st.fl, floors: (st.floors||[]).map(f => [f.name, f.did, !!f.bgImg]), bg: !!st.bgImg, msg: document.getElementById('msg').textContent })")
        print('loaded', s); assert s['grid'] == [30, 20] and [f[0] for f in s['floors']] == ['Cistern', 'Upper shaft'] and s['bg'], s
        assert s['floors'][1][2] and s['floors'][0][1] == 'base'
        # a PC on the upper floor, fog on the lower floor, an enemy below
        await t.evaluate("""() => { swapFloor(1); st.tokens.push({id: 1, name: 'Aria', letter: 'A', color: '#2980b9', size: 1, pc: true, vision: 30, x: 3, y: 3, fl: st.floors[1].id, conds: [], saves: {}, atks: [], hp: 10, maxHp: 10});
          swapFloor(0); st.fog = st.fog.map(() => 1); st.tokens.push({id: 2, name: 'Otyugh', letter: 'O', color: '#c0392b', size: 2, pc: false, x: 10, y: 10, fl: st.floors[0].id, conds: [], saves: {}, atks: [], hp: 30, maxHp: 30});
          swapFloor(1); touch(); }""")
        before = await t.evaluate("() => [st.floors[0].bgImg.length, st.bgImg.length]")
        # redraw the lower floor in the drawing tool and load the file again
        f2 = await export(dpg, 'cobble')
        await t.set_input_files('#floorfile', f2); await t.wait_for_timeout(1500)
        s2 = await t.evaluate("""() => ({ fl: st.fl, floors: st.floors.map(f => f.name), lowerFog: (st.floors[0].fog || []).filter(v => v).length,
          tokens: st.tokens.map(k => [k.name, k.x, k.y, st.floors.findIndex(f => f.id === k.fl)]), imgs: [st.floors[0].bgImg.length, st.bgImg.length], msg: document.getElementById('msg').textContent })""")
        print('reloaded', s2)
        assert s2['floors'] == ['Cistern', 'Upper shaft'] and s2['fl'] == 1 and s2['lowerFog'] == 600, s2
        assert s2['tokens'] == [['Aria', 3, 3, 1], ['Otyugh', 10, 10, 0]], s2
        assert s2['imgs'][0] != before[0], 'lower floor image replaced'
        # players see the first PC's floor only: the otyugh below is not in the snapshot
        snap = await t.evaluate("() => { const r = renderBase(900); return snapshotData(r.V, r.cs).tokens.map(k => k.name); }")
        print('player tokens', snap); assert snap == ['Aria'], snap
        await t.screenshot(path='tracker_floors.png')
        print('errors', errs); await b.close()
asyncio.run(main())
