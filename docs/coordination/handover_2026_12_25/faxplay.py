"""Play a managed FAX career only through the real web page. args: port out.jsonl name max_steps [run_url]"""
import json, sys, time, re
from playwright.sync_api import sync_playwright
port, out, name, limit = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
url = sys.argv[5] if len(sys.argv) > 5 else None
base = f"http://127.0.0.1:{port}"
log = open(out, "a", buffering=1)
def rec(**k):
    log.write(json.dumps(k, ensure_ascii=False) + "\n")
with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_page(viewport={"width": 1280, "height": 900}); page.set_default_timeout(900000)
    page.on("pageerror", lambda e: rec(pageerror=str(e)))
    if not url:
        t = time.time(); page.goto(base + "/admin/gen2" if False else base + "/admin/runs/new")
        page.get_by_role("link", name=re.compile("Gen II")).first.click() if page.get_by_role("link", name=re.compile("Kariéry Gen II")).count() else None
        page.get_by_label("Název Runu").fill(name)
        page.get_by_label("Konfigurace kariéry").select_option("fax-reference-v03-season-v1")
        page.get_by_role("button", name="Zkontrolovat vytvoření kariéry").click()
        page.get_by_role("button", name="Potvrdit vytvoření kariéry").click()
        link = page.get_by_role("link", name="Otevřít právě vytvořenou kariéru"); link.wait_for()
        rec(created=round(time.time() - t, 2)); link.click(); page.wait_for_url(re.compile("branch"))
        url = page.url
    else:
        page.goto(url)
    rec(url=url)
    save = page.get_by_role("button", name="Uložit turnajovou kariéru")
    execute = page.get_by_role("button", name="Provést turnajový příkaz")
    reload_ = page.get_by_role("button", name="Načíst stav turnaje")
    def idle():
        page.wait_for_function("""() => { const b=[...document.querySelectorAll('button')].find(x=>x.textContent==='Načíst stav turnaje');
          return b && !b.disabled }""")
    t = time.time(); save.wait_for(); idle(); rec(opened=round(time.time() - t, 2))
    order = ["Zpracovat|Naplánovat|Vyhodnotit|Sestavit|Určit|Rozlosovat", "Potvrdit výsledek", "Odehrát slot", "Převést sezónu", "Posunout týden"]
    for step in range(limit):
        t0 = time.time()
        alerts = page.get_by_role("alert").all_inner_texts()
        if alerts:
            rec(stop="alert", alerts=alerts); page.screenshot(path=out + ".png", full_page=True); break
        where = page.evaluate("()=>[...document.querySelectorAll('h2,h3,h4')].map(x=>x.textContent).find(x=>/^S\\d+ · W/.test(x))")
        done = None
        first = page.get_by_role("button", name=re.compile("^Zkontrolovat: (" + order[0] + ")"))
        if first.count() and not first.first.is_enabled() and save.is_enabled():
            save.click(); idle(); rec(step=step, at=where, do="save", s=round(time.time() - t0, 2)); continue
        for pat in order:
            btn = page.get_by_role("button", name=re.compile("^Zkontrolovat: (" + pat + ")"))
            if btn.count() and btn.first.is_enabled():
                done = btn.first.inner_text(); btn.first.click(); break
        if done is None:
            if save.is_enabled():
                save.click(); idle(); rec(step=step, at=where, do="save", s=round(time.time() - t0, 2)); continue
            rec(stop="nothing available", at=where); page.screenshot(path=out + ".png", full_page=True); break
        page.wait_for_function("""() => [...document.querySelectorAll('button')].some(x=>x.textContent==='Provést turnajový příkaz' && !x.disabled) || document.querySelector('[role=alert]')""")
        t1 = time.time()
        if not execute.count():
            continue
        execute.click(); idle(); t2 = time.time()
        rec(step=step, at=where, do=done, preview=round(t1 - t0, 2), execute=round(t2 - t1, 2))
    rec(end=True, notice=page.get_by_role("status").all_inner_texts()[:3]); b.close()
