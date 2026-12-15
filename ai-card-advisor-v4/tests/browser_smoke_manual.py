from playwright.sync_api import sync_playwright
import os, shutil
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=["--no-sandbox"],executable_path=os.getenv("CHROMIUM_PATH") or (shutil.which("chromium") if os.path.isfile("/usr/lib/chromium/chromium") else None))
    page=browser.new_page(viewport={"width":1440,"height":1000})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
    page.goto("http://localhost:8000/",wait_until="networkidle")
    page.screenshot(path="/tmp/aster-initial.png",full_page=True)
    page.locator('[data-persona="digital"]').click()
    page.locator("#recommendation").get_by_role("heading",name="CASHBACK SBI Card").wait_for()
    page.screenshot(path="/tmp/aster-demo.png",full_page=True)
    page.locator('[data-persona="premium"]').click()
    page.locator("#matchBadge").get_by_text("No verified match",exact=True).wait_for()
    page.locator('[data-tab="products"]').click()
    assert page.locator(".product-card").count()==11
    assert page.locator("#faqList details").count()==70
    page.locator("#faqSearch").fill("lost")
    assert page.locator("#faqList details").count()>=1
    assert page.locator("#faqList details").count()<70
    page.locator("#faqSearch").clear()
    page.locator("#calcCard").select_option("sbi_cashback")
    page.locator('[name="online"]').fill("60000")
    page.locator('[name="offline"]').fill("20000")
    page.locator("#calcInputs button").click()
    page.locator("#calculatorOutput").get_by_text("Illustrative annual reward: 26,400",exact=False).wait_for()
    page.locator("#faqList summary").first.click()
    assert page.locator("#faqList details[open]").count()==1
    page.locator('[data-tab="evaluator"]').click()
    assert page.locator("#toolLog details").count()==2
    with page.expect_download() as d:page.locator("#downloadBtn").click()
    assert d.value.suggested_filename=="aster-session-summary.json"
    page.screenshot(path="/tmp/aster-eval.png",full_page=True)
    page.locator('[data-tab="conversation"]').click()
    page.locator('[data-persona="budget"]').click()
    page.locator("#recommendation h3").get_by_text("Amazon Pay ICICI Bank Credit Card",exact=True).wait_for()
    page.locator("#startBtn").click()
    assert "acknowledge" in page.locator("#toast").inner_text()
    page.locator("#acknowledge").check()
    page.locator("#startBtn").click()
    assert "not configured" in page.locator("#toast").inner_text()
    page.set_viewport_size({"width":390,"height":844})
    page.screenshot(path="/tmp/aster-mobile.png",full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors,errors
    print("Browser smoke test passed: sample matches including no verified match, catalogue & FAQ, evaluator, download, consent, missing key handling, responsive layout; no console errors.")
    browser.close()
