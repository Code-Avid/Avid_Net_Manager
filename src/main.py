from __future__ import annotations

import os
from pathlib import Path

import webview

from analyzer import resource_path
from api import Api
from settings import load_settings

APP_TITLE = "آوید منیجر | Avid Manager"


def main():
    api = Api()
    dark = load_settings().get("theme") == "dark"
    window = webview.create_window(
        APP_TITLE,
        url=str(resource_path("ui/index.html")),
        js_api=api,
        width=1180,
        height=800,
        min_size=(820, 600),
        background_color="#141926" if dark else "#f3f6fb",
    )
    api.bind(window)

    storage = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "NetUsageAnalyzer" / "webview"
    storage.mkdir(parents=True, exist_ok=True)
    webview.start(storage_path=str(storage))


if __name__ == "__main__":
    main()
