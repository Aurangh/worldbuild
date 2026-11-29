from _env import TOOL_URL, LAUNCH
import asyncio, base64, math
from playwright.async_api import async_playwright
# v1: rotation knob on selected objects; doors and windows on diagonal walls
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**LAUNCH)
        pg = await b.new_page(viewport={'width': 1400, 'height': 950}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        await pg.goto(TOOL_URL); await pg.wait_for_timeout(1200)
        await pg.evaluate("""() => { const T = __md.TERRAINS, id = k => T.findIndex(t => t.key === k), M = __md.map, st = M.struct;
          st.objects = []; st.walls = []; st.stairs = []; st.doors = []; st.labels = []; M.hgt = null;
          __md.paintCells(0, 0, M.cols, M.rows, id('grass')); __md.paintCircle(10, 10, 6, id('flag'));
          const pts = [[7, 4], [13, 4], [16, 7], [16, 13], [13, 16], [7, 16], [4, 13], [4, 7], [7, 4]];   // octagon: four diagonal walls
          for (let i = 0; i < 8; i++) st.walls.push({ x1: pts[i][0], y1: pts[i][1], x2: pts[i + 1][0], y2: pts[i + 1][1], mat: 'stone', th: .25 });
          st.objects.push({ t: 'table', x: 10, y: 10, r: 0, s: 1, v: 1, f: 0 }, { t: 'torch', x: 10, y: 13, r: 0, s: 1, v: 2, f: 0 });
          __md.structChanged(); }""")
        async def at(x, y): return await pg.evaluate(f"() => {{ const [sx, sy] = __md.toScr({x}, {y}), b = document.getElementById('view').getBoundingClientRect(); return [b.left + sx, b.top + sy]; }}")
        # rotation: select the table, drag its knob a quarter turn clockwise
        await pg.keyboard.press('v'); await pg.mouse.click(*(await at(10, 10))); await pg.wait_for_timeout(100)
        knob = await pg.evaluate("() => { const [kx, ky] = rotKnob(__md.map.struct.objects[selObj]), b = document.getElementById('view').getBoundingClientRect(); return [b.left + kx, b.top + ky]; }")
        c = await at(10, 10); R = math.hypot(knob[0] - c[0], knob[1] - c[1])
        await pg.mouse.move(*knob); await pg.mouse.down()
        for k in range(1, 11): a = -math.pi / 2 + (math.pi / 2) * k / 10; await pg.mouse.move(c[0] + math.cos(a) * R, c[1] + math.sin(a) * R)
        await pg.mouse.up(); await pg.wait_for_timeout(80)
        r1 = await pg.evaluate("() => __md.map.struct.objects[0].r"); print('rotated', round(math.degrees(r1)), 'moved?', await pg.evaluate("() => [__md.map.struct.objects[0].x, __md.map.struct.objects[0].y]"))
        assert abs(math.degrees(r1) - 90) < 0.5, r1
        await pg.keyboard.press('Control+z'); print('undo ->', await pg.evaluate("() => __md.map.struct.objects[0].r"))
        # free rotation with Shift: 20 degrees, not snapped to 15
        await pg.mouse.click(*(await at(10, 10)))
        knob = await pg.evaluate("() => { const [kx, ky] = rotKnob(__md.map.struct.objects[selObj]), b = document.getElementById('view').getBoundingClientRect(); return [b.left + kx, b.top + ky]; }")
        await pg.keyboard.down('Shift'); await pg.mouse.move(*knob); await pg.mouse.down(); a = -math.pi / 2 + math.radians(20)
        await pg.mouse.move(c[0] + math.cos(a) * R, c[1] + math.sin(a) * R, steps=5); await pg.mouse.up(); await pg.keyboard.up('Shift')
        print('free', round(math.degrees(await pg.evaluate("() => __md.map.struct.objects[0].r")), 1))
        # doors: a door on the north-east diagonal, a window on the south-west one, a door on a straight wall
        await pg.keyboard.press('d'); await pg.select_option('#doorType', 'door'); await pg.mouse.click(*(await at(14.4, 5.6)))
        await pg.select_option('#doorType', 'window'); await pg.mouse.click(*(await at(5.6, 14.4)))
        await pg.select_option('#doorType', 'double'); await pg.mouse.click(*(await at(10.2, 16)))
        doors = await pg.evaluate("() => __md.map.struct.doors.map(d => [d.type, d.o, +(+d.x).toFixed(2), +(+d.y).toFixed(2), d.a == null ? null : Math.round(d.a * 180 / Math.PI)])")
        print('doors', doors); assert [d[1] for d in doors] == ['a', 'a', 'h'], doors
        print('light pieces', await pg.evaluate("() => lightBlockers(__md.map).length"))
        for name, opt in [('day', '{}'), ('night', "{tod:'night'}")]:
            d = await pg.evaluate(f"() => __md.renderFull(__md.map, 48, false, {opt}).toDataURL()"); open(f'v1_{name}.png', 'wb').write(base64.b64decode(d.split(',')[1]))
        j = await pg.evaluate("() => { const m = parseProject(JSON.parse(JSON.stringify(projectJSON(__md.map)))); return m.struct.doors.map(d => d.o + (d.a == null ? '' : ':' + Math.round(d.a * 180 / Math.PI))); }")
        print('project round trip', j)
        await pg.keyboard.press('Control+s'); await pg.wait_for_timeout(800); await pg.reload(); await pg.wait_for_timeout(1500)
        print('after reload', await pg.evaluate("() => __md.map.struct.doors.map(d => d.o)"))
        print('errors', errs); await b.close()
asyncio.run(main())
