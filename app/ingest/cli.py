import argparse
from typing import List

from app.ingest.processor import ingest_urls


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser("ingest")
    p.add_argument("--urls", "-u", nargs("+"), help="One or more URLs to ingest")
    return p.parse_args()


def cli_main(urls: List[str]):
    res = ingest_urls(urls)
    print("Ingest summary:")
    print(res)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest URLs into local ingestion store")
    parser.add_argument("--url", "-u", action="append", required=True, help="URL to ingest (repeatable)")
    args = parser.parse_args()
    cli_main(args.url)
