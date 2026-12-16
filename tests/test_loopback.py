"""Exercise the live HTTP path on a throwaway loopback origin, with no public traffic."""

import asyncio
import html
from contextlib import asynccontextmanager, suppress
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.async_api import Error, expect

from skyskill.capture import WebCapture
from skyskill.learn import learn, revise
from skyskill.models import Source
from skyskill.runtime import replay
from skyskill.safety import SkySkillError
from skyskill.web import web_page

pytestmark = pytest.mark.browser


@asynccontextmanager
async def local_site(redirect_to: str = ""):
    seen = []
    replies = set()

    async def handler(reader, writer):
        try:
            first = await reader.readline()
            if not first:
                return
            method, url, _ = first.decode("ascii").split()
            headers = {}
            while line := await reader.readline():
                if line == b"\r\n":
                    break
                key, value = line.decode("latin-1").split(":", 1)
                headers[key.lower()] = value.strip()
            content = await reader.readexactly(int(headers.get("content-length", "0")))
            path = urlsplit(url).path
            seen.append((method, path))
            status = "200 OK"
            extra = ""
            if path == "/start":
                status, extra = "302 Found", "Location: /form\r\n"
                body = ""
            elif path == "/form":
                body = """<!doctype html><meta charset=utf-8><title>Desk</title>
                  <form action="/lookup" method="post">
                  <label for="project">Project</label><input name="project" id="project">
                  <button type="submit">Show card</button></form>"""
            elif path == "/lookup" and method == "POST":
                code = parse_qs(content.decode("ascii"))["project"][0]
                replies.add(code)
                body = "<!doctype html><p role='status'>Card for " + html.escape(code) + "</p>"
            elif path == "/hop":
                status, extra, body = "302 Found", "Location: /leave\r\n", ""
            elif path == "/leave":
                status, extra, body = "302 Found", "Location: " + redirect_to + "\r\n", ""
            else:
                status, body = "404 Not Found", ""
            payload = body.encode("utf-8")
            writer.write(
                (
                    f"HTTP/1.1 {status}\r\nContent-Type: text/html; charset=utf-8\r\n{extra}"
                    f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
                ).encode("ascii")
                + payload
            )
            await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            with suppress(ConnectionError):
                await writer.wait_closed()

    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    async with server:
        base = "http://127.0.0.1:" + str(server.sockets[0].getsockname()[1])
        yield base, seen, replies


async def test_real_http_record_navigate_approve_then_replay(tmp_path):
    async with local_site() as (base, seen, replies):
        source = Source(kind="web", url=base + "/start")
        async with web_page(source) as page:
            cap = WebCapture(page, source, tmp_path / "http", video=False)
            await cap.start()
            await expect(page.locator("#skyskill-recording-bar")).to_be_visible()
            await page.get_by_label("Project").fill("Copper Grove")
            await page.get_by_role("button", name="Show card").click()
            await expect(page.get_by_role("status")).to_have_text("Card for Copper Grove")
            await expect(page.locator("#skyskill-recording-bar")).to_be_visible()
            trace = await cap.finish()
        assert "Copper Grove" not in trace.model_dump_json()
        assert [event.op for event in trace.events] == ["fill", "click", "verify"]
        plan = revise(learn(trace, "lookup-project"), verify={"s03": "project"})
        assert list(plan.approvals) == ["s02"]
        before = list(seen)
        data = {"project": "春天 & Autumn"}
        with pytest.raises(SkySkillError, match="Approval required"):
            await replay(plan, data, set())
        assert seen == before
        report = await replay(plan, data, {"s02"}, include_result=True)
        assert report.status == "verified"
        assert report.result_text == "Card for 春天 & Autumn"
        assert replies == {"Copper Grove", "春天 & Autumn"}
        assert seen.count(("POST", "/lookup")) == 2


async def test_redirect_and_external_request_cannot_leave_origin():
    async with local_site() as (other, cross, _), local_site(other + "/private") as (base, _, _):
        source = Source(kind="web", url=base + "/form")
        async with web_page(source) as page:
            await page.goto(base + "/form")
            result = await page.evaluate(
                """async url => {
                    try { await fetch(url, {mode:"no-cors"}); return "reachable"; }
                    catch { return "blocked"; }
                }""",
                other + "/pixel",
            )
            assert result == "blocked"
            with pytest.raises(Error):
                await page.goto(base + "/hop", timeout=4000)
            assert cross == []
