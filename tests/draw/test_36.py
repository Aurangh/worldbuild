"""Tracker round post: header, MAP link, initiative spoiler; nothing from the log."""
import asyncio, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _env import LAUNCH
from playwright.async_api import async_playwright
TRACKER_URL = (pathlib.Path(__file__).resolve().parents[2] / 'dm' / 'mapmakerdnd.html').as_uri()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**LAUNCH); t = await b.new_page()
        await t.goto(TRACKER_URL); await t.wait_for_timeout(1000)
        await t.evaluate("""() => { window.SENT = []; window.fetch = async (u, o) => { const f = o.body;
          window.SENT.push({payload: f.get('payload_json'), file: !!f.get('files[0]')}); return {ok: true, status: 204} } }""")
        await t.evaluate("""() => { st.title = 'Sewer ambush'; st.round = 4; st.fog = st.fog.map(() => 0); st.fog[st.cols * 2 + 2] = 1;
          st.tokens = [
            {id: 1, name: 'Aria', letter: 'A', color: '#2980b9', size: 1, pc: true, x: 5, y: 5, init: 18, hp: 20, maxHp: 31, conds: [], buffs: []},
            {id: 2, name: 'Ogre', letter: 'O', color: '#c0392b', size: 2, x: 8, y: 5, init: 12, hp: 22, maxHp: 29, conds: [], buffs: []},
            {id: 3, name: 'Lurker', letter: 'L', color: '#c0392b', size: 1, x: 2, y: 2, init: 20, hp: 9, maxHp: 9, conds: [], buffs: []}];
          st.turnId = 2; log('R4: Ogre takes 7 dmg → 22/29'); settings.webhook = 'https://discord.test/hook'; st.campaign = ''; }""")
        head = await t.evaluate("() => roundHead()"); print(head)
        assert head.startswith('[b]Sewer ambush — Round 4[/b]') and 'Lurker' not in head and '18 · Aria' in head and '12 · Ogre ◀' in head and 'dmg' not in head
        md = await t.evaluate("() => bbToMd(roundHead())"); print(md)
        assert 'Initiative: ||' in md
        # with a published link the MAP link is used and no image goes out
        await t.evaluate("() => { st.pubId = 'm1'; st.pubAt = 1; window.playLink = () => 'https://site.test/play.html?t=x&m=m1' }")
        head2 = await t.evaluate("() => roundHead()"); assert '[url=https://site.test/play.html?t=x&m=m1]MAP[/url]' in head2
        await t.evaluate("() => postRound()"); await t.wait_for_timeout(500)
        last = await t.evaluate("() => window.SENT.at(-1)"); print(last)
        body = json.loads(last['payload'])['content']
        assert '[MAP](https://site.test/play.html?t=x&m=m1)' in body and not last['file'] and 'dmg' not in body
        # composer button puts the header on top of the draft
        await t.evaluate("() => openPost()"); await t.fill('#ctext', 'Aria swings.'); await t.click('#cRound')
        txt = await t.input_value('#ctext'); assert txt.startswith('[b]Sewer ambush') and txt.endswith('Aria swings.')
        prev = await t.inner_html('#cprev'); assert 'Initiative' in prev and 'class="sp"' in prev
        print('OK'); await b.close()
asyncio.run(main())
