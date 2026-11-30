from _env import TOOL_URL, LAUNCH
import asyncio, base64, json
from playwright.async_api import async_playwright
# v1.1: floors for the tracker — floor flag on layers, grouping, one bundle file with an image per floor
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**LAUNCH)
        pg = await b.new_page(viewport={'width': 1400, 'height': 950}, accept_downloads=True); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        await pg.goto(TOOL_URL); await pg.wait_for_timeout(1200)
        # a cistern: base = lower level (stone floor, water in the middle), a legacy upper layer named "Level 2 ..." (no floor flag),
        # a roof layer above it, and a DM layer
        await pg.evaluate("""() => { const T = __md.TERRAINS, id = k => T.findIndex(t => t.key === k), M = __md.map;
          M.struct.objects = []; M.struct.walls = []; M.struct.stairs = []; M.struct.doors = []; M.struct.labels = []; M.hgt = null; M.name = 'Sewer cistern';
          __md.paintCells(0, 0, M.cols, M.rows, id('flag')); __md.paintCircle(10, 10, 4, id('water'));
          const up = newLayer('Level 2 · upper shaft'); delete up.floor; M.layers.push(up); __md.setActiveLayer(up.id);
          __md.paintCells(0, 0, M.cols, M.rows, id('wood')); __md.paintCircle(10, 10, 5, 255);
          M.struct.objects.push({ t: 'torch', x: 4, y: 4, r: 0, s: 1, v: 1, f: 0 });
          const rf = newLayer('Roofs'); M.layers.push(rf); const dm = newLayer('DM notes', { dm: true }); M.layers.push(dm);
          __md.setActiveLayer('base'); syncLayerDOM(); renderAllLayers(); __md.structChanged(); }""")
        G = await pg.evaluate("() => floorGroups(__md.map).map(g => [g.floor.name, g.extras.map(l => l.name)])")
        print('groups', G); assert G == [['Base', []], ['Level 2 · upper shaft', ['Roofs']]], G
        # the gap in the upper floor shows the lower floor (water) dimmed; without "below" it stays transparent
        px = await pg.evaluate("""() => { const P = __md.map.px, a = renderFloorImage(__md.map, 1, P, { below: true }), b = renderFloorImage(__md.map, 1, P, { below: false });
          const at = (c, x, y) => [...c.getContext('2d').getImageData(x * P, y * P, 1, 1).data];
          return { gapBelow: at(a, 10, 10), gapNone: at(b, 10, 10), edge: at(a, 1, 1), vis: __md.map.layers.map(l => [l.visible, l.opacity]) }; }""")
        print('pixels', px); assert px['gapNone'][3] == 0 and px['gapBelow'][3] == 255 and px['edge'][3] == 255, px
        assert all(v[0] for v in px['vis']), 'layer visibility restored'
        # export dialog: two floors listed, untick the legacy layer -> one floor, tick it again
        await pg.click('#bExport'); await pg.click('#eFlBox summary'); await pg.wait_for_timeout(100)
        print('hint', await pg.text_content('#eFlHint'))
        rows = await pg.evaluate("() => [...document.querySelectorAll('#eFlList .flrow')].map(r => [r.textContent, r.querySelector('input').checked, r.querySelector('input').disabled])")
        print('rows', rows); assert len(rows) == 3, rows
        await pg.evaluate("() => { const i = [...document.querySelectorAll('#eFlList input')].find(x => x.parentNode.textContent.startsWith('Level 2')); i.click(); }")
        assert await pg.evaluate("() => floorGroups(__md.map).length") == 1
        await pg.evaluate("() => { const i = [...document.querySelectorAll('#eFlList input')].find(x => x.parentNode.textContent.startsWith('Level 2')); i.click(); }")
        async with pg.expect_download() as dl: await pg.click('#eFloors')
        d = await dl.value; path = await d.path(); print('file', d.suggested_filename)
        j = json.load(open(path)); print({k: v for k, v in j.items() if k != 'floors'}, [(f['name'], f['id'], len(f['src'])) for f in j['floors']])
        assert j['kind'] == 'map-floors' and j['gct'] == 1 and [f['name'] for f in j['floors']] == ['Base', 'Level 2 · upper shaft']
        assert j['grid']['cols'] == await pg.evaluate("() => __md.map.cols") and j['grid']['px'] == await pg.evaluate("() => __md.map.px")
        open('floors_bundle.json', 'w').write(json.dumps(j))
        for f in j['floors']: open('floor_' + f['id'] + '.jpg', 'wb').write(base64.b64decode(f['src'].split(',')[1]))
        # the floor flag survives the project file and a reload
        fl = await pg.evaluate("() => { const m = parseProject(JSON.parse(JSON.stringify(projectJSON(__md.map)))); return m._extras.map(l => [l.name, l.floor]); }")
        print('project round trip', fl); assert fl[0] == ['Level 2 · upper shaft', True], fl
        await pg.keyboard.press('Escape'); await pg.keyboard.press('Control+s'); await pg.wait_for_timeout(800); await pg.reload(); await pg.wait_for_timeout(1500)
        print('after reload', await pg.evaluate("() => __md.map.layers.map(l => [l.name, l.floor])"))
        print('errors', errs); await b.close()
asyncio.run(main())
