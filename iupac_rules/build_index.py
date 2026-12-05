"""Rebuild the offline section/figure index from the two IUPAC HTML editions."""

import argparse
import html
import json
import re
from pathlib import Path
from urllib.request import urlopen

BASE = "https://iupac.qmul.ac.uk/drawing/"
SOURCES = {"drawing": 2008, "stereo": 2006}
ANCHOR = re.compile(r'<a\s+name="([^"]+)"', re.I)
SECTION = re.compile(r"^(GR|ST)-\d+(?:\.\d+)*")


def plain(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", markup)).split())


def sections(markup):
    """The legacy HTML has unclosed anchors. Section headings occupy single lines."""
    current = None
    body = []
    for line in markup.splitlines():
        anchor = ANCHOR.search(line)
        if anchor:
            title = plain(line)
            number = SECTION.match(title)
            if number or anchor[1] in {"GRT1", "STref", "GRref"}:
                if current:
                    yield *current, "\n".join(body)
                current = None
                body = []
                if number:
                    label = title[number.end():].lstrip(".: ")
                    label = re.split(r" Polyhedral| Number of ligands:", label)[0]
                    current = number[0], anchor[1], label
                continue
        if current:
            body.append(line)
    if current:
        yield *current, "\n".join(body)


def build(local_dir=None):
    rows = {}
    for name, year in SOURCES.items():
        url = BASE + name + ".html"
        if local_dir:
            data = (local_dir / (name + ".html")).read_bytes()
        else:
            with urlopen(url, timeout=30) as response:
                data = response.read()
        for rule, anchor, title, body in sections(data.decode("utf-8")):
            if rule in rows:
                raise ValueError(f"Duplicate section {rule}")
            figures = re.findall(r'<img\s+[^>]*?src="((?:GR|ST)gif/[^"]+)"', body, re.I)
            refs = re.findall(r'<a href="([^"]+)">', body, re.I)
            rows[rule] = dict(title=title or f"Depiction case {rule.rsplit('.', 1)[1]}",
                              source=url + "#" + anchor, year=year,
                              figures=list(dict.fromkeys(figures)), refs=refs)
    anchors = {v["source"]: k for k, v in rows.items()}
    from urllib.parse import urljoin
    for key, row in rows.items():
        urls = (urljoin(row["source"], ref) for ref in row.pop("refs"))
        row["references"] = sorted({anchors[u] for u in urls if u in anchors and anchors[u] != key})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-dir", type=Path, help="Directory containing drawing.html and stereo.html")
    rows = build(parser.parse_args().local_dir)
    target = Path(__file__).with_name("sections.json")
    target.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
