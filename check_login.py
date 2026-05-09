import json
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=False,
        channel="chrome"
    )

    context = browser.new_context()

    with open("cookies_playwright.json", "r", encoding="utf-8") as f:
        cookies = json.load(f)

    context.add_cookies(cookies)

    page = context.new_page()
    page.goto("https://x.com/home")

    page.wait_for_timeout(5000)

    print("ログイン状態確認OK")

    input("Enterで終了")