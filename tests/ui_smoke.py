#!/usr/bin/env python3
import json, os, re, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / "editions.json").read_text())
EXPECTED_TITLES = {
    "2026-08-21": ["Politischer Klamauk", "Alle Wege führen nach Olten", "Gartenstühle des Grauens", "Trumpscher Coup auf Schweizer Art", "Mit Daten gegen überrissene Mieten", "Schwangerschaftsabbruch schwer gemacht"],
    "2026-08-14": ["Finde deine Grosseltern", "Aus dem Land gewürfelt", "Sie riskieren ihr Leben", "Wenn die Hitze auf die Psyche schlägt", "Dünnsein ist ansteckend"],
    "2026-08-07": ["Zwei Fäuste gegen Femizide", "Stadt, Land, Hölle", "Angriff der Sozialistinnen", "Die Macht des Privatrechts", "Musik hören ist antikapitalistisch", "Ausdauernd wie ein Flamingo"],
    "2026-07-31": ["Kontrolle ist gut, Vertrauen ist besser", "Willkommen in der Medienvielfaltswoche", "Ausgebeutet im Nobelrestaurant", "Meine Meinung!", "Geflüchtete Teenager reisen nach Auschwitz", "Getragen durch die Gruppe"],
    "2026-07-24": ["Reise ins Wunderland", "Ein Medienminister auf Mission", "Gigantische Zukunft", "Wasserknappheit im Wilden Westen", "Was Trumps Zölle bisher bewirkten", "Madre mia!"],
    "2026-07-17": ["Klartext aus der Fussballkabine", "Chinas stille Revolution", "Mensch gegen Maschine", "Schaut auf die Haut!"],
}
EXPECTED_TITLES = json.loads((ROOT / 'tests/expected_titles.json').read_text())
assert manifest['latest'] == '2026-12-25'
by_end = {e['end']: e for e in manifest['editions']}
for end, start in (('2026-12-04', '2026-11-28'), ('2026-11-27', '2026-11-21'), ('2026-11-20', '2026-11-14'), ('2026-11-13', '2026-11-07'),
                   ('2026-11-06', '2026-10-31'), ('2026-10-30', '2026-10-24')):
    assert by_end[end]['start'] == start
    assert by_end[end]['status'] == 'complete'
    assert by_end[end]['sourceCount'] == 6
assert by_end['2026-11-20']['asOf'][:10] >= '2026-11-20'
assert by_end['2026-11-13']['asOf'].startswith('2026-11-13T')
assert by_end['2026-10-30']['asOf'].startswith('2026-10-30T')
assert [e["end"] for e in manifest["editions"]] == list(EXPECTED_TITLES)
assert all(e["count"] == len(EXPECTED_TITLES[e["end"]]) for e in manifest["editions"])
assert sum(e["count"] for e in manifest["editions"]) == 137
assert by_end['2026-12-25']['start'] == '2026-12-19'
assert by_end['2026-12-25']['sourceCount'] == 6
assert by_end['2026-12-25']['status'] == 'complete'
assert by_end['2026-12-25']['asOf'].startswith('2026-12-25T')
DEC25_PERMALINKS = [
    '9f504a50-12e1-4620-ac4d-5a35cf7647bf',
    'b949eed2-7c49-4c0d-9bf5-b5330c94c596',
    'be13465a-c726-4f09-ba7a-3651673ed32b',
    'bce68470-fddf-4fbb-aadc-8b8fa3e5f971',
    'e77031ad-6c90-4e6a-a092-0bb08980ce8b',
    '5bda0d15-a5ad-470b-bea0-b7dab90dfdc1',
]
assert by_end['2026-12-11']['start'] == '2026-12-05'
assert by_end['2026-12-11']['sourceCount'] == 2
assert by_end['2026-12-11']['status'] == 'complete'
assert by_end['2026-12-11']['asOf'].startswith('2026-12-11T')
assert by_end['2026-12-18']['start'] == '2026-12-12'
assert by_end['2026-12-18']['sourceCount'] == 6
assert by_end['2026-12-18']['status'] == 'complete'
DEC18_PERMALINKS = [
    '7dc6ce57-58f9-41b8-806f-8d58a977011e',
    'c9c4f24c-5724-4de4-8220-bf317b03d0a8',
    '5f99afc5-8c41-4315-81cf-08d427ac3b75',
    '8bdf5960-fd00-453e-9f79-4ad5e9204fc0',
    '914a0b95-c2b8-478e-9044-eb1ae99ce4ba',
    '907786c3-9fc3-4903-8bf8-178cd0dd38f4',
]
DEC04_PERMALINKS = [
    'b7fea459-2f57-4447-a38b-d4eb701e5744',
    '4e532658-3861-45b1-9285-966a02d87cdd',
    'e48d1579-d190-42dc-95e1-726af76d2ad5',
    '76432ebb-19d2-4ca1-b26a-8074242128da',
    '65f4b6ed-4884-4a48-9f36-18a64784c904',
    '7fec10ba-830e-407e-98e9-3d65c797f681',
]

paths = [("", manifest['latest'])] + [(e["href"], e["end"]) for e in manifest["editions"]]
# Root and the latest archive intentionally render the same edition.
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

server = None
base_url = os.environ.get('BASE_URL')
if not base_url:
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f'http://127.0.0.1:{server.server_port}/'
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        errors = []
        for path, edition in paths:
            for width, height in ((1440, 950), (390, 844)):
                page = browser.new_page(viewport={"width": width, "height": height})
                page.on("console", lambda msg, path=path: errors.append(f"{path}: {msg.text}") if msg.type == "error" else None)
                page.on("pageerror", lambda exc, path=path: errors.append(f"{path}: {exc}"))
                response = page.goto(base_url.rstrip('/') + '/' + path + '?verify=' + manifest['latest'], wait_until="networkidle")
                assert response is not None and response.status == 200, path
                page.wait_for_function("() => document.documentElement.dataset.ready === 'true'")
                cards = page.locator(".item-card")
                expected = EXPECTED_TITLES[edition]
                assert cards.count() == len(expected), (path, cards.count(), len(expected))
                assert page.locator(".edition-inner a,.edition-inner span").count() == len(EXPECTED_TITLES)
                assert page.locator('.edition-inner [aria-current="page"]').inner_text() == edition
                assert page.locator(".open-link").count() == len(expected)
                assert page.locator(".duration").count() == len(expected)
                assert page.locator("h3").all_text_contents() == expected
                hrefs = page.locator(".open-link").evaluate_all("nodes => nodes.map(n => n.href)")
                for card, href in zip(cards.all(), hrefs):
                    url = urlsplit(href)
                    allowed_hosts = {"www.republik.ch", "www.atmo-magazin.de", "www.dossier.at", "54books.de", "reportagen.com", "krautreporter.de"}
                    assert url.scheme == "https" and url.hostname in allowed_hosts
                    assert not url.query and not url.fragment and not url.username and not url.password
                    text = card.inner_text()
                    display_host = (url.hostname or "").removeprefix("www.")
                    assert display_host in text and (re.search(r"≈ \d+ Min\. Lesezeit", text) or "Lesezeit nicht angegeben" in text)
                body = page.locator("body").inner_text()
                if edition == '2026-10-30':
                    assert 'Zwischenstand' not in page.locator('.hero').inner_text() and 'Redaktionsschluss:' in body
                    assert '6 Newsletter vom 24. bis 30. Oktober' in body
                if edition == '2026-11-06':
                    assert 'Zwischenstand' not in page.locator('.hero').inner_text()
                    assert '6 Newsletter vom 31. Oktober bis 6. November' in body
                    assert 'Abgeschlossene Samstag–Freitag-Ausgabe' in body
                if edition == '2026-11-13':
                    assert 'Zwischenstand' not in page.locator('.hero').inner_text()
                    assert '6 Newsletter vom 7. bis 13. November' in body
                    assert 'Abgeschlossene Samstag–Freitag-Ausgabe' in body
                    assert 'Redaktionsschluss:' in body
                if edition == '2026-11-20':
                    assert 'Zwischenstand' not in page.locator('.hero').inner_text()
                    assert '6 Newsletter vom 14. bis 20. November' in body
                    assert 'Abgeschlossene Samstag–Freitag-Ausgabe' in body
                    assert page.locator('.section-head time').get_attribute('datetime') == by_end[edition]['asOf']
                    assert cards.evaluate_all('nodes => nodes.map(n => n.dataset.type)') == ['daily'] * 5 + ['weekend']
                if edition == '2026-11-27':
                    assert 'Zwischenstand' not in page.locator('.hero').inner_text()
                    assert '6 Newsletter vom 21. bis 27. November' in body
                    assert 'Abgeschlossene Samstag–Freitag-Ausgabe' in body
                    assert page.locator('.section-head time').get_attribute('datetime') == by_end[edition]['asOf']
                    assert cards.evaluate_all('nodes => nodes.map(n => n.dataset.type)') == ['daily'] * 5 + ['weekend']
                if edition == '2026-12-04':
                    assert 'Zwischenstand' not in page.locator('.hero').inner_text()
                    assert '6 Newsletter vom 28. November bis 4. Dezember' in body
                    assert 'Abgeschlossene Samstag–Freitag-Ausgabe' in body
                    assert page.locator('.section-head time').get_attribute('datetime') == by_end[edition]['asOf']
                    assert cards.evaluate_all('nodes => nodes.map(n => n.dataset.type)') == ['daily'] * 5 + ['weekend']
                    assert hrefs == [f'https://www.republik.ch/permalink/{id_}' for id_ in DEC04_PERMALINKS]
                    assert cards.evaluate_all('nodes => nodes.map(n => n.id)') == [f'beitrag-{id_}' for id_ in DEC04_PERMALINKS]
                    assert page.locator('.duration').all_text_contents() == ['Lesezeit nicht angegeben'] * len(expected)
                if edition == '2026-12-11':
                    assert '2 Newsletter vom 5. bis 11. Dezember' in body
                    assert 'Finalisierte Freitag-Ausgabe' in body
                    assert page.locator('.section-head time').get_attribute('datetime') == by_end[edition]['asOf']
                    assert cards.evaluate_all('nodes => nodes.map(n => n.dataset.type)') == ['daily', 'weekend']
                    assert hrefs == ['https://www.republik.ch/permalink/23865ae8-1645-4dac-a6dd-bddc0fb990cd', 'https://www.republik.ch/permalink/7d7b3120-b83f-4672-aade-a1a907635c21']
                    assert page.locator('.duration').all_text_contents() == ['Lesezeit nicht angegeben'] * 2
                if edition == '2026-12-18':
                    assert '6 Newsletter vom 12. bis 18. Dezember' in body
                    assert 'Abgeschlossene Samstag–Freitag-Ausgabe' in body
                    assert page.locator('.section-head time').get_attribute('datetime') == by_end[edition]['asOf']
                    assert cards.evaluate_all('nodes => nodes.map(n => n.dataset.type)') == ['daily'] * 5 + ['weekend']
                    assert hrefs == [f'https://www.republik.ch/permalink/{id_}' for id_ in DEC18_PERMALINKS]
                    assert cards.evaluate_all('nodes => nodes.map(n => n.id)') == [f'beitrag-{id_}' for id_ in DEC18_PERMALINKS]
                    assert page.locator('.duration').all_text_contents() == ['Lesezeit nicht angegeben'] * len(expected)
                if edition == '2026-12-25':
                    assert '6 Newsletter vom 19. bis 25. Dezember' in body
                    assert 'Finalisierte Freitag-Ausgabe' in body
                    assert 'Geschenkabo-Werbung' in body
                    assert page.locator('.section-head time').get_attribute('datetime') == by_end[edition]['asOf']
                    assert cards.evaluate_all('nodes => nodes.map(n => n.dataset.type)') == ['daily'] * 5 + ['weekend']
                    assert hrefs == [f'https://www.republik.ch/permalink/{id_}' for id_ in DEC25_PERMALINKS]
                    assert cards.evaluate_all('nodes => nodes.map(n => n.id)') == [f'beitrag-{id_}' for id_ in DEC25_PERMALINKS]
                    assert page.locator('.duration').all_text_contents() == ['Lesezeit nicht angegeben'] * len(expected)
                if edition in ('2026-10-23', '2026-10-30', '2026-11-06', '2026-11-13', '2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11', '2026-12-18', '2026-12-25'):
                    assert page.locator('.source-note').count() == len(expected)
                    assert all('Auf Grundlage des Newsletters' in s for s in page.locator('.source-note').all_text_contents())
                    assert page.locator('.item-card[id^="beitrag-"]').count() == len(expected)
                    assert 'Lesezeit nicht angegeben' in body
                assert not re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", body)
                assert not any(secret in body for secret in ("/home/", "messageId", "Label_", "icloud.com", "Guten Morgen "))
                assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
                for button in page.locator('[data-filter]').all():
                    kind = button.get_attribute('data-filter')
                    button.click()
                    expected_visible = len(expected) if kind == 'all' else page.locator(f'.item-card[data-type="{kind}"]').count()
                    assert page.locator('.item-card:visible').count() == expected_visible
                    assert button.get_attribute('aria-pressed') == 'true'
                    assert page.locator('#result-count').inner_text().startswith(str(expected_visible) + ' ')
                page.locator('[data-filter="all"]').click()
                for tab in page.locator('.edition-inner a').all():
                    href = tab.get_attribute('href')
                    assert href is not None
                    destination = urlsplit(href).path
                    assert (ROOT / path / destination / 'index.html').resolve().is_file()
                # Exercise real navigation, not just local path existence.
                tab = page.locator('.edition-inner a').first
                target_edition = tab.inner_text().split(' · ')[0]
                tab.click()
                page.wait_for_load_state('networkidle')
                page.wait_for_function("() => document.documentElement.dataset.ready === 'true'")
                assert page.locator('h3').all_text_contents() == EXPECTED_TITLES[target_edition]
                page.go_back(wait_until='networkidle')
                page.wait_for_function("() => document.documentElement.dataset.ready === 'true'")
                assert page.locator('h3').all_text_contents() == expected
                if path == "" and width == 1440:
                    page.evaluate('window.scrollTo(0, 0)')
                    page.screenshot(path=str(ROOT / "test-results-desktop.png"), full_page=True)
                if path == "" and width == 390:
                    page.evaluate('window.scrollTo(0, 0)')
                    page.screenshot(path=str(ROOT / "test-results-mobile.png"), full_page=True)
                page.close()
        browser.close()
        assert not errors, errors
    print(f"Republik UI smoke passed: {len(manifest['editions'])} editions, {sum(e['count'] for e in manifest['editions'])} cards, clean direct links, hostname/duration visibility, editorial cutoff, privacy, console, desktop/mobile overflow and navigation")
finally:
    if server:
        server.shutdown()
        server.server_close()
