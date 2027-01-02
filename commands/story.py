"""
The daily Instagram story: a generated English word and a generated French word, with their
definitions, as a 1080 x 1920 JPEG in the style of the website. Run by
.github/workflows/story.yaml.

render: fetch a random defined word in each language from the API, render frontend/story.html
with Chromium (Playwright, in the dependency group "story") and print a JSON line
{ "date", "file", "en", "fr" }.

publish: publish a public JPEG URL as a story, through the Instagram API with Unified Login.
"""

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import niquests
import typer
from dotenv import load_dotenv

load_dotenv()

app = typer.Typer(no_args_is_help=True)

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "frontend" / "story.html"
DEFAULT_SITE = "https://word-generator.adriencarpentier.com"
# Rendered at 540 x 960 CSS pixels with a device scale factor of 2: 1080 x 1920, 9:16
WIDTH, HEIGHT = 540, 960
SCALE = 2
# Words whose definition can't fit, even with the smallest font, are replaced by others
ATTEMPTS = 5

GRAPH_API = "https://graph.facebook.com/v27.0"
POLL_SECONDS = 5
TIMEOUT_SECONDS = 120


def _fetch_word(site: str, lang: str) -> dict:
    response = niquests.get(f"{site}/api/{lang}/word/get", params={"defined": "true"}, timeout=30)
    response.raise_for_status()
    word = response.json()
    if not word.get("definitions"):
        raise RuntimeError(f"The API returned a {lang} word without definition: {word}")
    return word


@app.command()
def render(
    site: str = typer.Option(DEFAULT_SITE, help="Site whose API gives the words"),
    out: Path | None = typer.Option(None, help="JPEG file, stories/<date>.jpg by default"),
) -> None:
    """Render the story of the day and print a JSON line describing it."""
    from playwright.sync_api import ViewportSize, sync_playwright

    site = site.rstrip("/")
    date = datetime.now(UTC).date().isoformat()
    file = out or ROOT / "stories" / f"{date}.jpg"
    file.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport=ViewportSize(width=WIDTH, height=HEIGHT), device_scale_factor=SCALE
        )
        page.goto(TEMPLATE.as_uri())
        # Load the three styles of the page before any text needs them
        loaded = page.evaluate(
            """Promise.all(['400 16px', 'italic 400 16px', '700 16px'].map(
                style => document.fonts.load(`${style} "EB Garamond"`, 'aàéA')
            )).then(lists => lists.every(fonts => fonts.length > 0))"""
        )
        if not loaded:
            raise RuntimeError("EB Garamond did not load")

        for attempt in range(1, ATTEMPTS + 1):
            data = {"date": date, "en": _fetch_word(site, "en"), "fr": _fetch_word(site, "fr")}
            result = page.evaluate("data => renderStory(data)", data)
            page.evaluate("document.fonts.ready")
            if result["fits"]:
                break
            typer.secho(f"Attempt {attempt}: the definitions don't fit, new words", err=True)
        else:
            raise RuntimeError(f"No words fit the story after {ATTEMPTS} attempts")

        page.screenshot(path=str(file), type="jpeg", quality=92)
        browser.close()

    typer.echo(
        json.dumps(
            {"date": date, "file": str(file), "en": data["en"], "fr": data["fr"]},
            ensure_ascii=False,
        )
    )


def _graph(method: str, endpoint: str, token: str, params: dict[str, str]) -> dict:
    response = niquests.request(
        method,
        f"{GRAPH_API}/{endpoint}",
        params={**params, "access_token": token},
        timeout=60,
    )
    body = response.json() if response.content else {}
    if not response.ok or "error" in body:
        raise RuntimeError(f"{method} {endpoint}: {body.get('error', body)}")
    return body


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        typer.secho(f"{name} is not set", fg="red", err=True)
        raise typer.Exit(2)
    return value


@app.command()
def publish(
    dry_run: bool = typer.Option(
        False, help="Create the media container and wait until it is ready, but don't publish"
    ),
) -> None:
    """
    Publish STORY_IMAGE_URL (a public HTTPS URL of a JPEG: Instagram downloads it) as a story
    on the account IG_USER_ID, with IG_ACCESS_TOKEN (a system user access token). Prints the
    published media id.
    """
    user_id = _required("IG_USER_ID")
    token = _required("IG_ACCESS_TOKEN")
    image_url = _required("STORY_IMAGE_URL")

    container = _graph(
        "POST", f"{user_id}/media", token, {"media_type": "STORIES", "image_url": image_url}
    )
    container_id = str(container["id"])
    typer.echo(f"Container {container_id}", err=True)

    deadline = time.monotonic() + TIMEOUT_SECONDS
    while True:
        status = _graph("GET", container_id, token, {"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Container {container_id}: {status}")
        if time.monotonic() > deadline:
            raise RuntimeError(f"Container {container_id} still {status} after 2 min")
        time.sleep(POLL_SECONDS)

    if dry_run:
        typer.echo("Dry run: container ready, not published", err=True)
        return

    published = _graph("POST", f"{user_id}/media_publish", token, {"creation_id": container_id})
    typer.echo(str(published["id"]))


if __name__ == "__main__":
    app()
