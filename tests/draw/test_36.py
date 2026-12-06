from _env import TOOL_URL, LAUNCH
import asyncio
from playwright.async_api import async_playwright
# Full moon: a low moon in the east, plain night indoors and on floors closed to the sky,
# moonlight through east windows, dark water with glints, firelight on water; the Flames object
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**LAUNCH)
        pg = await b.new_page(viewport={'width': 1400, 'height': 950}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        await pg.goto(TOOL_URL); await pg.wait_for_timeout(1200)
        await pg.evaluate("""() => { const T = __md.TERRAINS, id = k => T.findIndex(t => t.key === k), M = __md.map;
          M.struct.objects = []; M.struct.walls = []; M.struct.stairs = []; M.struct.doors = []; M.struct.labels = []; M.struct.roofs = []; M.hgt = null; M.name = 'Farm';
          __md.paintCells(0, 0, M.cols, M.rows, id('grass')); __md.paintCircle(4, 14, 3.2, id('water'));
          __md.paintCells(7, 4, 15, 11, id('wood'));
          const W = (x1, y1, x2, y2) => M.struct.walls.push({ x1, y1, x2, y2, mat: 'stone', th: 0.3 });
          W(7, 4, 15, 4); W(15, 4, 15, 11); W(15, 11, 7, 11); W(7, 11, 7, 4);
          M.struct.doors.push({ x: 15, y: 7, o: 'v', type: 'window' }, { x: 9, y: 11, o: 'h', type: 'door' });
          M.struct.objects.push({ t: 'blaze', x: 4.5, y: 12, r: 0, s: 1, v: 5, f: 0 });
          __md.structChanged(); renderAllLayers(); }""")
        # the time of day lists Full moon; the moon sits in the east (shadows point west)
        assert await pg.evaluate("() => [...document.querySelectorAll('#todSel option')].some(o => o.value === 'moon')")
        assert await pg.evaluate("() => [...document.querySelectorAll('#eTod option')].some(o => o.value === 'moon')")
        await pg.select_option('#todSel', 'moon'); await pg.wait_for_timeout(300)
        sun = await pg.evaluate("() => [SUN.dx, SUN.dy, __md.map.tod]"); print('sun', sun)
        assert sun[0] < -0.3 and abs(sun[1]) < 0.1 and sun[2] == 'moon', sun
        P = 40
        px = await pg.evaluate("""(P) => { const c = renderFull(__md.map, P, false, { tod: 'moon' }), x = c.getContext('2d');
          const at = (sx, sy) => [...x.getImageData(Math.round(sx * P), Math.round(sy * P), 1, 1).data];
          const lum = v => v[0] * 0.3 + v[1] * 0.59 + v[2] * 0.11;
          const avg = (x0, y0, x1, y1) => { let s = 0, n = 0; for (let y = y0; y < y1; y += 0.25) for (let xx = x0; xx < x1; xx += 0.25) { s += lum(at(xx, y)); n++; } return s / n; };
          return { patch: avg(13, 7.2, 14.4, 7.8), indoor: avg(8, 9, 10, 10), outside: avg(20, 4, 24, 8), water: avg(2.5, 15.5, 5, 16.5) }; }""", P)
        print('moon', px)
        assert px['patch'] > px['indoor'] * 2, 'moonlight through the east window lights the floor inside'
        assert px['outside'] > px['indoor'] * 1.5, 'outdoors is moonlit, indoors stays night'
        assert px['water'] < px['outside'], 'water reads darker than the land'
        # the floor's Open sky switch: off -> plain night everywhere (no window patch)
        sky = await pg.evaluate("""(P) => { const M = __md.map; M.layers[0].sky = false;
          const c = renderFull(M, P, false, { tod: 'moon' }), x = c.getContext('2d');
          const v = [...x.getImageData(Math.round(13.7 * P), Math.round(7.5 * P), 1, 1).data];
          const j = JSON.parse(JSON.stringify(projectJSON(M))), m2 = parseProject(j), ex = m2._extras; delete m2._extras; ensureLayers(m2, ex);
          M.layers[0].sky = undefined;
          return { lum: v[0] * 0.3 + v[1] * 0.59 + v[2] * 0.11, saved: j.baseSky, back: m2.layers[0].sky,
                   auto: [(B => floorSky({ layers: [B], name: 'Sewer cistern' }, B))({ name: 'Base' }), floorSky(M, { name: 'Wine cellar' }), floorSky(M, { name: 'Upper floor' })] }; }""", P)
        print('closed sky', sky)
        assert sky['lum'] < px['patch'] / 2 and sky['saved'] is False and sky['back'] is False, sky
        assert sky['auto'] == [False, False, True], sky
        # the layers panel shows the switch on floor rows
        assert await pg.evaluate("() => !!document.querySelector('#layers button[data-a=sky]')")
        # Flames: a stamp that gives light and casts no shadow; firelight flecks on the water at night too
        fl = await pg.evaluate("""() => { const st = STAMPS.blaze; const L = lightOf(__md.map.struct.objects[0], __md.map);
          const c = renderFull(__md.map, 40, false, { tod: 'night' }), x = c.getContext('2d'), d = x.getImageData(2 * 40, 12.5 * 40, 4 * 40, 3 * 40).data;
          let warm = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > d[i + 2] + 60 && d[i] > 120) warm++;
          return { noShadow: !!st.noShadow, light: !!L, warm, inList: STAMP_KEYS.includes('blaze') }; }""")
        print('flames', fl)
        assert fl['noShadow'] and fl['light'] and fl['inList'] and fl['warm'] > 20, fl
        await pg.screenshot(path='moon_view.png')
        print('errors', errs); await b.close()
asyncio.run(main())
