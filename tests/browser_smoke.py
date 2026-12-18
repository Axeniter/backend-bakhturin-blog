import os
import re
import uuid
from pathlib import Path

from api_client import BASE_URL
from playwright.sync_api import expect, sync_playwright


def main():
    username = "browser-" + uuid.uuid4().hex[:8]
    password = "browser-test-pass"
    title = "Заметки о разработке " + username
    edited_title = "Обновлённая запись " + username
    comment = "Проверка комментариев " + username
    draft_title = "Черновик о блоге " + username
    errors = []
    content = "Публикация создана через интерфейс. <b>Текст без HTML</b>."

    with sync_playwright() as playwright:
        options = {}
        executable = os.getenv("BROWSER_EXECUTABLE")
        if executable:
            options = {
                "executable_path": executable,
                "args": [
                    "--no-sandbox",
                    "--no-zygote",
                    "--single-process",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ],
            }
        browser = playwright.chromium.launch(**options)
        context = browser.new_context(viewport={"width": 1200, "height": 1000})
        first = context.new_page()
        second = context.new_page()
        for page in [first, second]:
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(BASE_URL, wait_until="domcontentloaded")
            expect(
                page.get_by_role("heading", name="Записи", exact=True)
            ).to_be_visible()
            expect(
                page.locator(
                    "[name=method], [name=author_id], [name=post_id], [name=limit], [name=offset], input[type=number]"
                )
            ).to_have_count(0)
            expect(
                page.locator("header").get_by_text(
                    re.compile(r"JSON|Basic|JWT|Swagger|ID", re.I)
                )
            ).to_have_count(0)
            expect(page.locator('a[href="/docs"]')).to_have_count(0)
            expect(
                page.locator(".filters").get_by_text(
                    re.compile(r"ID автора|ID записи|limit|offset", re.I)
                )
            ).to_have_count(0)

        first.locator("[name=username]").fill(username)
        first.locator("[name=password]").fill(password)
        with first.expect_request(
            lambda request: request.url.endswith("/auth/me")
        ) as me_request:
            with first.expect_request(
                lambda request: request.url.endswith("/auth/login")
            ) as login_request:
                first.get_by_role("button", name="Регистрация").click()
        assert login_request.value.post_data_json == {
            "username": username,
            "password": password,
        }
        assert not login_request.value.all_headers().get("authorization")
        assert me_request.value.all_headers()["authorization"].startswith("Bearer ")
        expect(first.locator(".account strong")).to_have_text(username)

        first.locator("#editor [name=title]").fill(title)
        first.locator("#editor [name=content]").fill(content)
        first.locator("#editor [name=is_published]").check()
        first.get_by_role("button", name="Создать", exact=True).click()
        expect(first.get_by_role("link", name=title)).to_be_visible()
        expect(second.get_by_role("link", name=title)).to_be_visible()
        post_href = first.get_by_role("link", name=title).get_attribute("href")

        first.get_by_placeholder("Поиск по заголовку").fill(title)
        first.get_by_role("button", name="Найти").click()
        expect(first.locator("#posts article")).to_have_count(1)
        first.get_by_label("Записи", exact=True).select_option("mine")
        expect(first.get_by_role("link", name=title)).to_be_visible()
        first.get_by_role("button", name="Сбросить").click()

        first.get_by_role("link", name=title).click()
        expect(first.locator("#post-box h1")).to_have_text(title)
        expect(first.locator("#post-box .post-content")).to_have_text(content)
        expect(first.locator("#post-box .post-content b")).to_have_count(0)
        second.get_by_role("link", name=title).click()
        expect(second.locator("#post-box h1")).to_have_text(title)

        first.get_by_role("button", name="Редактировать").click()
        first.locator("[name=title]").fill(edited_title)
        first.get_by_role("button", name="Сохранить").click()
        expect(first.locator("#post-box h1")).to_have_text(edited_title)
        expect(second.locator("#post-box h1")).to_have_text(edited_title)

        first.get_by_role("textbox", name="Комментарий").fill(comment)
        first.get_by_role("button", name="Добавить комментарий").click()
        expect(first.get_by_text(comment, exact=True)).to_be_visible()
        expect(second.get_by_text(comment, exact=True)).to_be_visible()

        first.get_by_role("link", name="Статистика").click()
        expect(first.locator(".metric")).to_have_count(4)
        first.get_by_role("button", name="Обновить", exact=True).click()
        expect(first.get_by_text("Мои черновики", exact=True)).to_be_visible()
        expect(
            first.get_by_text(re.compile(r"X-Cache|Redis|\bHIT\b|\bMISS\b", re.I))
        ).to_have_count(0)

        first.get_by_role("link", name="Записи", exact=True).click()
        first.locator("#editor [name=title]").fill(draft_title)
        first.locator("#editor [name=content]").fill(
            "Идеи для следующей публикации и планы развития проекта."
        )
        first.get_by_role("button", name="Создать", exact=True).click()
        expect(first.get_by_role("link", name=draft_title)).to_be_visible()
        draft_href = first.get_by_role("link", name=draft_title).get_attribute("href")
        first.get_by_label("Записи", exact=True).select_option("drafts")
        expect(first.get_by_role("link", name=draft_title)).to_be_visible()
        expect(first.get_by_role("link", name=edited_title)).to_have_count(0)
        first.get_by_role("button", name="Сбросить").click()
        screenshot = os.getenv("SCREENSHOT_PATH")
        if screenshot:
            first.locator("#alert").wait_for(state="visible")
            first.screenshot(path=str(Path(screenshot)), full_page=True)

        first.get_by_role("button", name="Выйти", exact=True).click()
        expect(first.locator("[name=username]")).to_be_visible()
        expect(first.get_by_role("link", name=draft_title)).to_have_count(0)
        first.goto(BASE_URL + draft_href)
        expect(first.get_by_text("Не удалось открыть запись.")).to_be_visible()
        other_username = "reader-" + uuid.uuid4().hex[:8]
        first.locator("[name=username]").fill(other_username)
        first.locator("[name=password]").fill(password)
        first.get_by_role("button", name="Регистрация").click()
        expect(first.locator(".account strong")).to_have_text(other_username)
        expect(first.get_by_text("Не удалось открыть запись.")).to_be_visible()
        first.get_by_role("link", name="Записи", exact=True).click()
        expect(first.get_by_role("link", name=edited_title)).to_be_visible()
        expect(first.get_by_role("link", name=draft_title)).to_have_count(0)
        first.get_by_role("button", name="Выйти", exact=True).click()
        first.goto(BASE_URL + draft_href)
        first.locator("[name=username]").fill(username)
        first.locator("[name=password]").fill(password)
        first.get_by_role("button", name="Войти", exact=True).click()
        expect(first.locator("#post-box h1")).to_contain_text(draft_title)
        first.get_by_role("link", name="Записи", exact=True).click()
        expect(first.get_by_role("link", name=draft_title)).to_be_visible()

        first.on("dialog", lambda dialog: dialog.accept())
        draft = first.locator("article").filter(
            has=first.get_by_role("link", name=draft_title)
        )
        draft.get_by_role("button", name="Удалить").click()
        expect(first.get_by_role("link", name=draft_title)).to_have_count(0)

        first.get_by_role("link", name=edited_title).click()
        expect(first.locator("#post-box h1")).to_have_text(edited_title)
        first.get_by_role("button", name="Удалить").click()
        expect(first.get_by_role("heading", name="Записи", exact=True)).to_be_visible()
        expect(second.get_by_text("Не удалось открыть запись.")).to_be_visible()

        first.get_by_role("button", name="Выйти", exact=True).click()
        expect(first.locator("[name=username]")).to_be_visible()
        first.locator("[name=username]").fill(username)
        first.locator("[name=password]").fill(password)
        first.get_by_role("button", name="Войти", exact=True).click()
        expect(first.locator(".account strong")).to_have_text(username)

        first.goto(BASE_URL + post_href)
        expect(first.locator("#alert")).to_contain_text("Запись недоступна")
        assert not errors, errors
        print(
            "Browser smoke: registration, login, create, search, filters, editing, comments, stats, draft privacy, SSE in two tabs, delete, logout and 404: OK"
        )
        browser.close()


if __name__ == "__main__":
    main()
