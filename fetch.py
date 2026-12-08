#!/usr/bin/env python3
"""Download CBC rate-card source data into raw/."""

import argparse
import copy
import json
import logging
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Comment

BASE_URL = "https://cbcindia.gov.in"
RAW = Path("raw")
TIMEOUT = 120
RETRIES = 3
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/138.0.0.0 Safari/537.36"
    )
}
MEDIA_PAGES = {
    "television": f"{BASE_URL}/tv-channels-current-rate-card/",
    "fm_radio": f"{BASE_URL}/radio-channels-current-rate-card/",
    "community_radio": f"{BASE_URL}/crs-stations-rate-card/",
    "digital_cinema": f"{BASE_URL}/digital-cinema-rate-card/",
    "internet_website": f"{BASE_URL}/rate-card-internet-websites/",
    "bulk_sms": f"{BASE_URL}/bulk-sms-rate-card/",
    "outdoor": f"{BASE_URL}/media-wise-rate/",
}
TABLE_VISUALS = {"table", "tableEx", "matrix", "pivotTable"}
SORT_DIRECTIONS = {"Ascending": 1, "Descending": 2}
MAX_QUERY_PAGES = 50
logger = logging.getLogger(__name__)


class Client:
    """Thread-local HTTP sessions with bounded retries."""

    def __init__(self) -> None:
        self.local = threading.local()

    def _session(self) -> requests.Session:
        if not hasattr(self.local, "session"):
            session = requests.Session()
            session.headers.update(HEADERS)
            self.local.session = session
        return self.local.session

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        for attempt in range(1, RETRIES + 1):
            try:
                response = self._session().request(
                    method, url, timeout=TIMEOUT, **kwargs
                )
                response.raise_for_status()
                if not response.content:
                    raise requests.RequestException("empty response")
                return response
            except requests.RequestException as exc:
                if attempt == RETRIES:
                    raise
                logger.warning("%s (%s/%s): %s", url, attempt, RETRIES, exc)
                time.sleep(2**attempt)
        raise RuntimeError("unreachable")


def save(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def fetch_file(
    client: Client, url: str, path: Path, refresh: bool = True
) -> bytes:
    if path.exists() and not refresh:
        return path.read_bytes()
    content = client.request("GET", url).content
    save(path, content)
    logger.info("Saved %s", path)
    return content


def newspaper_states(seed_html: bytes) -> dict[str, str]:
    soup = BeautifulSoup(seed_html, "html.parser")
    states = {}
    for option in soup.select('option[value*="/partners_types/"]'):
        url = option.get("value", "").strip()
        if url.startswith(BASE_URL):
            states[url.rstrip("/").split("/")[-1]] = url
    if not states:
        raise ValueError("No newspaper state links found")
    return dict(sorted(states.items()))


def fetch_newspapers(
    client: Client, refresh: bool, workers: int
) -> None:
    seed_url = f"{BASE_URL}/partners_types/delhi/"
    seed_path = RAW / "newspapers" / "delhi.html"
    seed = fetch_file(client, seed_url, seed_path, refresh)
    states = newspaper_states(seed)

    def fetch_state(item: tuple[str, str]) -> None:
        slug, url = item
        fetch_file(client, url, RAW / "newspapers" / f"{slug}.html", refresh)

    pending = [(slug, url) for slug, url in states.items() if slug != "delhi"]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fetch_state, item) for item in pending]
        for future in as_completed(futures):
            future.result()
    logger.info("Fetched %s newspaper state tables", len(states))


def active_iframes(html: bytes) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    for comment in soup.find_all(string=lambda node: isinstance(node, Comment)):
        comment.extract()
    return [
        frame["src"]
        for frame in soup.find_all("iframe", src=True)
        if "app.powerbi.com/view" in frame["src"]
    ]


def powerbi_bootstrap(html: str) -> tuple[str, str]:
    cluster_match = re.search(r"resolvedClusterUri\s*=\s*'([^']+)'", html)
    descriptor_match = re.search(
        r"resourceDescriptor\s*=\s*JSON\.parse\('([^']+)'\)", html
    )
    if not cluster_match or not descriptor_match:
        raise ValueError("Power BI bootstrap metadata not found")
    descriptor_text = json.loads(f'"{descriptor_match.group(1)}"')
    resource_key = json.loads(descriptor_text)["k"]

    parsed = urlparse(cluster_match.group(1))
    labels = parsed.hostname.split(".")
    labels[0] = labels[0].replace("-redirect", "").replace("global-", "") + "-api"
    return f"{parsed.scheme}://{'.'.join(labels)}", resource_key


def query_headers(resource_key: str) -> dict[str, str]:
    return {
        "Accept": "application/json, text/plain, */*",
        "ActivityId": str(uuid.uuid4()),
        "RequestId": str(uuid.uuid4()),
        "X-PowerBI-ResourceKey": resource_key,
        "Origin": "https://app.powerbi.com",
    }


def with_source_aliases(expression: Any, aliases: dict[str, str]) -> Any:
    if isinstance(expression, list):
        return [with_source_aliases(item, aliases) for item in expression]
    if not isinstance(expression, dict):
        return expression
    entity = expression.get("SourceRef", {}).get("Entity")
    if entity is not None:
        alias = aliases.setdefault(entity, f"t{len(aliases)}")
        return {**expression, "SourceRef": {"Source": alias}}
    return {key: with_source_aliases(value, aliases) for key, value in expression.items()}


def pbir_semantic_query(visual: dict) -> dict:
    """Compile a PBIR visual's queryState into a legacy semantic query."""
    aliases: dict[str, str] = {}
    selects = {}
    for role in visual["query"]["queryState"].values():
        for projection in role.get("projections", []):
            select = {
                **with_source_aliases(projection["field"], aliases),
                "Name": projection["queryRef"],
            }
            if projection.get("nativeQueryRef"):
                select["NativeReferenceName"] = projection["nativeQueryRef"]
            selects.setdefault(projection["queryRef"], select)
    order_by = [
        {
            "Direction": SORT_DIRECTIONS[sort.get("direction", "Ascending")],
            "Expression": with_source_aliases(sort["field"], aliases),
        }
        for sort in visual["query"].get("sortDefinition", {}).get("sort", [])
    ]
    query = {
        "Version": 2,
        "From": [
            {"Name": alias, "Entity": entity, "Type": 0}
            for entity, alias in aliases.items()
        ],
        "Select": list(selects.values()),
    }
    if order_by:
        query["OrderBy"] = order_by
    return {"Commands": [{"SemanticQueryDataShapeCommand": {"Query": query}}]}


def table_visual_queries(model: dict) -> Iterator[dict]:
    """Yield queries for table visuals in legacy and PBIR report layouts."""
    for section in model["exploration"]["sections"]:
        for visual in section.get("visualContainers", []):
            if not visual.get("query") or not visual.get("config"):
                continue
            config = json.loads(visual["config"])
            if config.get("singleVisual", {}).get("visualType") in TABLE_VISUALS:
                yield json.loads(visual["query"])

    content = model["exploration"].get("explorationContent") or {}
    if not content.get("explorationDocument"):
        return
    document = json.loads(content["explorationDocument"])
    for page in document.get("pages", {}).get("pages", []):
        for container in page.get("visualContainers", []):
            visual = container.get("content", {}).get("visual", {})
            if visual.get("visualType") in TABLE_VISUALS and visual.get("query"):
                yield pbir_semantic_query(visual)


def main_table_query(model: dict) -> dict:
    candidates = []
    for query in table_visual_queries(model):
        command = query.get("Commands", [{}])[0].get(
            "SemanticQueryDataShapeCommand", {}
        )
        selects = command.get("Query", {}).get("Select", [])
        if selects:
            candidates.append((len(selects), query))
    if not candidates:
        raise ValueError("No data table found in Power BI report")

    query = copy.deepcopy(max(candidates, key=lambda item: item[0])[1])
    command = query["Commands"][0]["SemanticQueryDataShapeCommand"]
    count = len(command["Query"]["Select"])
    command["Binding"] = {
        "Primary": {"Groupings": [{"Projections": list(range(count))}]},
        "DataReduction": {
            "DataVolume": 6,
            "Primary": {"Window": {"Count": 30_000}},
        },
        "Version": 1,
    }
    return query


def fetch_powerbi_report(
    client: Client, medium: str, page_url: str, refresh: bool
) -> None:
    directory = RAW / "powerbi" / medium
    page = fetch_file(client, page_url, directory / "page.html", refresh)
    embeds = active_iframes(page)
    if len(embeds) != 1:
        raise ValueError(f"{medium}: expected one active Power BI report, got {len(embeds)}")

    embed = fetch_file(client, embeds[0], directory / "embed.html", refresh)
    api_url, resource_key = powerbi_bootstrap(embed.decode("utf-8", "replace"))
    model_url = (
        f"{api_url}/public/reports/{resource_key}/modelsAndExploration"
        "?preferReadOnlySession=true"
    )
    headers = query_headers(resource_key)
    if (directory / "model.json").exists() and not refresh:
        model = json.loads((directory / "model.json").read_text())
    else:
        model = client.request("GET", model_url, headers=headers).json()
        if "error" in model:
            raise RuntimeError(f"{medium}: {model['error']}")
        save(directory / "model.json", json.dumps(model).encode())

    if (directory / "query.json").exists() and not refresh:
        logger.info("Using cached %s Power BI query", medium)
        return
    query = main_table_query(model)
    payload = {
        "version": "1.0.0",
        "queries": [
            {
                "Query": query,
                "ApplicationContext": {"DatasetId": model["models"][0]["dbName"]},
            }
        ],
        "cancelQueries": [],
        "modelId": model["models"][0]["id"],
    }
    window = query["Commands"][0]["SemanticQueryDataShapeCommand"]["Binding"][
        "DataReduction"
    ]["Primary"]["Window"]
    merged = None
    for page in range(1, MAX_QUERY_PAGES + 1):
        response = client.request(
            "POST",
            f"{api_url}/public/reports/querydata?synchronous=true",
            headers={**headers, "Content-Type": "application/json"},
            json=payload,
        ).json()
        if "error" in response or not response.get("results"):
            raise RuntimeError(f"{medium}: invalid Power BI query response")
        datasets = response["results"][0]["result"]["data"]["dsr"]["DS"]
        if merged is None:
            merged = response
        else:
            merged["results"][0]["result"]["data"]["dsr"]["DS"].extend(datasets)
        restart_tokens = next(
            (dataset.pop("RT") for dataset in datasets if dataset.get("RT")), None
        )
        if not restart_tokens:
            break
        logger.info("Fetching %s Power BI page %s", medium, page + 1)
        window["RestartTokens"] = restart_tokens
    else:
        raise RuntimeError(f"{medium}: exceeded {MAX_QUERY_PAGES} Power BI pages")
    save(directory / "query.json", json.dumps(merged).encode())
    logger.info("Saved %s Power BI data", medium)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-refresh", action="store_true", help="Reuse every existing raw file"
    )
    parser.add_argument(
        "--workers", type=int, default=4, help="Concurrent CBC downloads (default: 4)"
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    if args.workers < 1:
        raise ValueError("--workers must be at least 1")
    client = Client()
    refresh = not args.no_refresh
    fetch_newspapers(client, refresh, args.workers)
    with ThreadPoolExecutor(max_workers=min(args.workers, len(MEDIA_PAGES))) as pool:
        futures = {
            pool.submit(fetch_powerbi_report, client, medium, url, refresh): medium
            for medium, url in MEDIA_PAGES.items()
        }
        for future in as_completed(futures):
            future.result()
    logger.info("Fetch complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
