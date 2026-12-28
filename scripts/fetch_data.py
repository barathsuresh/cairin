"""
Download the live AWS documentation corpus into data/raw/<tier>/<guide>.

Every AWS guide publishes a table of contents (toc-contents.json) and serves
each page as Markdown, so no HTML parsing is needed. Pages that already exist
are skipped, which makes an interrupted download resumable and keeps the corpus
unchanged between evaluation runs. Use --refresh to get the latest versions.

Usage: python scripts/fetch_data.py <tier1|tier2|tier3> [guide ...] [--refresh]
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_URL = "https://docs.aws.amazon.com"
# A small number of parallel requests, to avoid straining the AWS servers.
WORKERS = 6

GUIDES = {
    "tier1": {
        "iam": "IAM/latest/UserGuide",
        "ec2": "AWSEC2/latest/UserGuide",
        "ec2-auto-scaling": "autoscaling/ec2/userguide",
        "vpc": "vpc/latest/userguide",
        "s3": "AmazonS3/latest/userguide",
        "rds": "AmazonRDS/latest/UserGuide",
        "aurora": "AmazonRDS/latest/AuroraUserGuide",
        "dynamodb": "amazondynamodb/latest/developerguide",
        "route53": "Route53/latest/DeveloperGuide",
        "cloudfront": "AmazonCloudFront/latest/DeveloperGuide",
        "lambda": "lambda/latest/dg",
        "api-gateway": "apigateway/latest/developerguide",
    },
    "tier2": {
        "kms": "kms/latest/developerguide",
        "waf-shield": "waf/latest/developerguide",
        "organizations": "organizations/latest/userguide",
        "cloudwatch": "AmazonCloudWatch/latest/monitoring",
        "eks": "eks/latest/userguide",
        "ecs": "AmazonECS/latest/developerguide",
        "cloudformation": "AWSCloudFormation/latest/UserGuide",
        "systems-manager": "systems-manager/latest/userguide",
        "elb": "elasticloadbalancing/latest/userguide",
        "elb-application": "elasticloadbalancing/latest/application",
        "elb-network": "elasticloadbalancing/latest/network",
        "elb-gateway": "elasticloadbalancing/latest/gateway",
        "ebs": "ebs/latest/userguide",
        "sqs": "AWSSimpleQueueService/latest/SQSDeveloperGuide",
        "sns": "sns/latest/dg",
        "kinesis-data-streams": "streams/latest/dev",
        "cloudtrail": "awscloudtrail/latest/userguide",
        "config": "config/latest/developerguide",
        "fsx-windows": "fsx/latest/WindowsGuide",
        "snowball-edge": "snowball/latest/developer-guide",
        "redshift": "redshift/latest/mgmt",
    },
    "tier3": {
        "well-architected": "wellarchitected/latest/framework",
    },
}


def download(url: str) -> tuple[str, bytes]:
    """
    Return the content type and body of a URL.

    Temporary failures (network errors, throttling, server errors) are tried
    three times with a growing delay. Other HTTP errors are raised at once.
    """
    request = urllib.request.Request(url, headers={"User-Agent": "docs-corpus-fetcher/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.headers.get("Content-Type", ""), response.read()
        except OSError as error:
            permanent = isinstance(error, urllib.error.HTTPError) and (
                error.code < 500 and error.code != 429
            )
            if permanent or attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
    raise AssertionError("unreachable")


def page_names(toc: object) -> set[str]:
    """
    Collect the page names, without extension, from a table of contents.

    Links to other sites or folders are ignored. The strict name check also
    ensures that a page can never be written outside its guide's folder.
    """
    if isinstance(toc, list):
        return set().union(*(page_names(item) for item in toc))
    if not isinstance(toc, dict):
        return set()
    names = page_names(list(toc.values()))
    match = re.fullmatch(r"(\w[\w.-]*)\.html(#.*)?", str(toc.get("href", "")))
    return names | {match[1]} if match else names


def fetch_page(guide_path: str, name: str, folder: Path) -> str | None:
    """
    Save one page as Markdown. Return an error message, or None on success.

    The page is written to a temporary file and then renamed, so an interrupted
    run cannot leave a partial page that later runs would skip.
    """
    url = f"{BASE_URL}/{guide_path}/{name}.md"
    try:
        content_type, body = download(url)
    except OSError as error:
        return f"{url}: {error}"
    if not content_type.startswith("text/markdown") or not body.strip():
        return f"{url}: expected Markdown, received {content_type or 'no content type'}"
    temporary = folder / f"{name}.part"
    temporary.write_bytes(body)
    os.replace(temporary, folder / f"{name}.md")
    return None


def fetch_guide(guide: str, guide_path: str, folder: Path, refresh: bool) -> list[str]:
    """
    Download one guide and return the errors that occurred.

    With refresh, every page is downloaded again, and pages that AWS has removed
    from the guide are deleted. Deletion is skipped if any download failed.
    """
    try:
        names = page_names(json.loads(download(f"{BASE_URL}/{guide_path}/toc-contents.json")[1]))
    except (OSError, ValueError) as error:
        return [f"{guide}: cannot read the table of contents: {error}"]
    if not names:
        return [f"{guide}: the table of contents lists no pages"]

    folder.mkdir(parents=True, exist_ok=True)
    wanted = sorted(n for n in names if refresh or not (folder / f"{n}.md").exists())
    with ThreadPoolExecutor(WORKERS) as pool:
        results = pool.map(lambda name: fetch_page(guide_path, name, folder), wanted)
        errors = [error for error in results if error]

    if refresh and not errors:
        for page in folder.glob("*.md"):
            if page.stem not in names:
                page.unlink()
    print(
        f"{guide}: {len(names)} pages, {len(wanted) - len(errors)} downloaded, "
        f"{len(names) - len(wanted)} skipped, {len(errors)} failed",
        flush=True,
    )
    return errors


def main() -> int:
    """
    Parse the command line and download the selected guides.

    Returns 1 if anything failed, so that callers can detect an incomplete corpus.
    """
    parser = argparse.ArgumentParser(description="Download the live AWS documentation corpus.")
    parser.add_argument("tier", choices=GUIDES)
    parser.add_argument("guides", nargs="*", help="guides to download (default: whole tier)")
    parser.add_argument("--refresh", action="store_true", help="download the latest versions")
    args = parser.parse_args()

    available = GUIDES[args.tier]
    unknown = set(args.guides) - set(available)
    if unknown:
        parser.error(f"unknown guides in {args.tier}: {', '.join(sorted(unknown))}")

    root = Path(os.environ.get("CAIRIN_DATA_DIR", "./data")) / "raw" / args.tier
    errors = []
    for guide in args.guides or available:
        errors += fetch_guide(guide, available[guide], root / guide, args.refresh)
    for error in errors:
        print(f"Failed: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
