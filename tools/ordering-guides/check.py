#!/usr/bin/env python3
"""Compare each product page with Fortinet's current ordering guide.

  check.py [page ...]             report on all pages, or just the ones named
  check.py --accept page [...]    after updating a page: record the guide it now matches

See README.md in this directory. Needs pdfplumber.
"""
import argparse
import hashlib
import html as htmllib
import io
import json
import re
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCTS = HERE.parent.parent / "products"
BASELINES = HERE / "baselines"
INDEX_HTML = HERE.parent.parent / "index.html"
# The source of truth: Fortinet's own list of its current ordering guides
INDEX = "https://docs.fortinet.com/ordering-guides"

# FDD-OG-R13-20261020, FortiSOC-OG-R25-20261208. FortiAP's guide uses "OS"; FortiPresence
# only has a datasheet.
REVISION = r"[A-Z][A-Za-z]{1,9}-%s-R\d+-\d{7,8}"
# FC-10-F120G-1329-02-DD: only the model code (F120G) and service code (1329) are
# compared. Guides wrap the rest of the part number across lines, and pages often
# build it from the two codes.
SERVICE = re.compile(r"(?<![A-Z0-9])FC[0-9A-Z]?-1\d-([A-Z0-9]{4,7})-+(\d{2,4})(?!\d)")
SERVICE_START = re.compile(r"(?<![A-Z0-9])FC[0-9A-Z]?-1\d(?!\d)")
# Hardware, VMs, transceivers and so on: FG-120G, FDD-VM04, FN-TRAN-SX
OTHER = re.compile(r"(?<![A-Z0-9-])F(?!C[0-9A-Z]?-)[A-Z]{1,4}-[A-Z0-9]*\d[A-Z0-9]*(?:-[A-Z0-9]+)*(?![A-Z0-9-])")


def find_revision(text):
    """The document id. Falls back to the datasheet id only if there is no guide id, then to
    a date: FortiNDR's guide has no id, so its page cites "dated 2026-11-03"."""
    for pattern in (REVISION % "(?:OG|OS)", REVISION % "DAT", r"dated \d{4}-\d{2}-\d{2}"):
        found = sorted(set(re.findall(r"(?<![A-Za-z])" + pattern, text)))
        if found:
            if len(found) > 1:
                raise ValueError("cites more than one revision: " + ", ".join(found))
            return found[0]
    raise ValueError("no ordering guide revision found")


def unwrap(text):
    """Rejoin part numbers that wrap inside a table cell: "FC-10-F120G-\\n1329-02-DD"."""
    return re.sub(r"\s+-(?=\d)", "-", re.sub(r"-\s+", "-", text))


def unreadable(cell):
    """The cell starts more service part numbers than could be read from it."""
    cell = unwrap(cell)
    return len(SERVICE_START.findall(cell)) > len(SERVICE.findall(cell))


def has_code(text, code):
    return re.search(r"(?<![A-Z0-9])%s(?![A-Z0-9])" % re.escape(code), text)


def part_numbers(chunks):
    services, other = set(), set()
    for chunk in map(unwrap, chunks):
        services.update("-".join(m) for m in SERVICE.findall(chunk))
        for sku in OTHER.findall(chunk):
            sku = re.sub(r"-BDL.*", "", sku)
            if not re.fullmatch(REVISION % "[A-Z]+", sku):
                other.add(sku)
    return services, other


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(request, timeout=60).read()


def read_index():
    """Guide title → PDF link, and guide title → category, as listed on docs.fortinet.com."""
    page = fetch(INDEX).decode("utf-8", "replace")
    clean = lambda text: " ".join(htmllib.unescape(text).split())
    index, categories, category = {}, {}, None
    for group, url, title in re.findall(
            r'<tr class="og-group">\s*<td[^>]*>([^<]+)</td>|<a\s[^>]*href="([^"]+\.pdf)"[^>]*>([^<]+)</a>', page):
        if group:
            category = re.sub(r"^\d+ ", "", clean(group))  # "01 Firewall & Platform"
        else:
            index[clean(title)] = htmllib.unescape(url)
            categories[clean(title)] = category
    if not index:
        raise ValueError(f"no guides found on {INDEX}")
    return index, categories


def wrong_categories(guides, categories):
    """Pages whose sidebar category (CATALOG in index.html) isn't the one Fortinet lists the guide in."""
    catalog = dict(re.findall(r"file:'([\w-]+)-bomgen\.html'.*?\bcat:'([^']+)'", INDEX_HTML.read_text(encoding="utf-8")))
    return [(page, catalog.get(page), categories[guide]) for page, guide in guides.items()
            if guide in categories and catalog.get(page) != categories[guide]]


def read_guide(url):
    import pdfplumber

    data = fetch(url)
    if not data.startswith(b"%PDF"):
        raise ValueError("the link no longer returns a PDF")
    cells, lines = [], []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                cells += [cell for row in table for cell in row if cell]
            lines += (page.extract_text() or "").splitlines()
        modified = re.match(r"D:(\d{4})(\d\d)(\d\d)", pdf.metadata.get("ModDate") or "")
    text = "\n".join(lines)
    revision = find_revision(text + "\ndated %s-%s-%s" % modified.groups() if modified else text)
    services, other = part_numbers(cells + lines)
    return {
        "revision": revision,
        "services": sorted(services),
        "other": sorted(other),
        "unreadable": [" ".join(cell.split()) for cell in cells if unreadable(cell)],
        "lines": [" ".join(line.split()) for line in lines if line.strip()],
    }


def line_hash(line):
    return hashlib.sha256(line.encode()).hexdigest()[:10]


def compare_with_page(guide, html):
    """First review of a page: no earlier guide on record, so look in the page itself."""
    def has_service(code):
        # Quoted or inside a part number, so that "100 users" is not service 100
        return re.search(r"""['"`>-]%s['"`<-]|[{,\s]%s\s*:""" % (code, code), html)

    page_services, _ = part_numbers([html])
    added = []
    for pair in guide["services"]:
        model, service = pair.split("-")
        if pair not in page_services and not (has_code(html, model) and has_service(service)):
            added.append(pair)
    text = "\n".join(guide["lines"])
    removed = [pair for pair in sorted(page_services - set(guide["services"]))
               if not all(has_code(text, code) for code in pair.split("-"))]
    return {
        "added": added,
        "removed": removed,
        "added_other": [s for s in guide["other"] 
                        if not has_code(html, s) and not has_code(html, s.split("-", 1)[1])],
        "removed_other": [],
        "text": None,
    }


def compare_with_baseline(guide, base):
    def diff(key):
        return sorted(set(guide[key]) - set(base[key])), sorted(set(base[key]) - set(guide[key]))

    added, removed = diff("services")
    added_other, removed_other = diff("other")
    known = set(base["line_hashes"])
    return {
        "added": added,
        "removed": removed,
        "added_other": added_other,
        "removed_other": removed_other,
        "text": [line for line in guide["lines"] if line_hash(line) not in known
                 and not re.search(REVISION % "[A-Z]+", line)],
    }


def check(name, guide_name, index):
    result = {"page": name, "status": "error"}
    try:
        url = guide_name
        if guide_name and not guide_name.startswith("https://"):
            if guide_name not in index:
                raise ValueError(f'"{guide_name}" is not listed on {INDEX}')
            url = index[guide_name]
        result["url"] = url
        html = (PRODUCTS / f"{name}-bomgen.html").read_text(encoding="utf-8")
        result["on_page"] = find_revision(html)
        if not url:
            result["status"] = "untracked"
            return result
        href = re.search(r'<a\s[^>]*href="([^"]+)"[^>]*data-fb-role="ordering-guide"', html)
        result["page_link"] = htmllib.unescape(href.group(1)) if href else None
        guide = read_guide(url)
        result["current"] = guide["revision"]
        baseline = BASELINES / f"{name}.json"
        base = json.loads(baseline.read_text()) if baseline.exists() else None
        # Only trust a baseline that describes the revision the page says it has
        if base and base["revision"] == result["on_page"]:
            result["basis"] = "guide"
            result["diff"] = compare_with_baseline(guide, base)
        else:
            result["basis"] = "page"
            result["diff"] = compare_with_page(guide, html)
        result["guide"] = guide
        result["status"] = "current" if guide["revision"] == result["on_page"] else "stale"
    except Exception as error:
        result["error"] = f"{type(error).__name__}: {error}"
    return result


def accept(result):
    if result["status"] != "current":
        why = result.get("error") or (
            f"the page cites {result['on_page']} but the guide is {result.get('current', 'not tracked')}")
        print(f"{result['page']}: not recorded, {why}", file=sys.stderr)
        return False
    guide = result["guide"]
    BASELINES.mkdir(exist_ok=True)
    (BASELINES / f"{result['page']}.json").write_text(json.dumps({
        "revision": guide["revision"],
        "services": guide["services"],
        "other": guide["other"],
        # Hashes, not the text: enough to spot changed lines without republishing the guide
        "line_hashes": sorted({line_hash(line) for line in guide["lines"]}),
    }, indent=1) + "\n")
    print(f"{result['page']}: recorded {guide['revision']}")
    return True


def wrong_links(results):
    return [r for r in results if "page_link" in r and r["page_link"] != r["url"]]


def report(results, moved=()):
    groups = {s: [r for r in results if r["status"] == s] for s in ("stale", "error", "untracked", "current")}
    out = [f"**{len(groups['stale'])} out of date, {len(groups['current'])} current, "
           f"{len(groups['error'])} could not be checked, {len(groups['untracked'])} with no guide link.**", ""]
    if groups["stale"]:
        out += ["| Page | Built from | Current guide | New services | Gone services | Other new part numbers |",
                "|---|---|---|--:|--:|--:|"]
        for r in groups["stale"]:
            d = r["diff"]
            out.append(f"| {r['page']} | {r['on_page']} | [{r['current']}]({r['url']}) | {len(d['added'])} "
                       f"| {len(d['removed'])} | {len(d['added_other'])} |")
        out.append("")
    if groups["error"]:
        out += ["**Could not be checked**", ""]
        out += [f"- {r['page']}: {r['error']}" for r in groups["error"]] + [""]
    if wrong_links(results):
        out += ["**Guide link at the top of the page is missing or wrong**", ""]
        out += [f"- {r['page']}: {r['page_link'] or 'no link'}, should be {r['url']}"
                for r in wrong_links(results)] + [""]
    if moved:
        out += ["**Sidebar category differs from docs.fortinet.com**", ""]
        out += [f"- {page}: {ours or 'not in CATALOG'}, should be {theirs or 'checked by hand, no category found'}"
                for page, ours, theirs in moved] + [""]
    if groups["untracked"]:
        out += ["**No guide link in guides.json, check by hand**", ""]
        out += [f"- {r['page']}: built from {r['on_page']}" for r in groups["untracked"]] + [""]
    return "\n".join(out)


def details(results):
    out = []
    for r in results:
        if r["status"] != "stale":
            continue
        d = r["diff"]
        basis = ("compared with the guide the page was built from" if r["basis"] == "guide"
                 else "compared with the page itself, so expect some false positives")
        out += [f"### {r['page']}: {r['on_page']} → {r['current']}", "", f"_{basis}_", ""]
        if not any(d.values()):
            out += ["No part number differences found. Compare limits, notes and packaging by hand.", ""]
        for title, key in (("In the new guide only (model-service)", "added"),
                           ("Not in the new guide (model-service)", "removed"),
                           ("Other part numbers, new", "added_other"),
                           ("Other part numbers, gone", "removed_other")):
            if d[key]:
                out += [f"**{title}:** " + ", ".join(f"`{x}`" for x in d[key]), ""]
        if r["guide"]["unreadable"]:
            out += ["**Table cells that couldn't be read, check these by hand:**", ""]
            out += [f"- `{cell}`" for cell in r["guide"]["unreadable"]] + [""]
        if d["text"]:
            out += ["**New or changed lines:**", "", "```"] + d["text"] + ["```", ""]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pages", nargs="*", metavar="page")
    parser.add_argument("--accept", action="store_true")
    parser.add_argument("--summary", type=Path, help="also write the summary to this file")
    args = parser.parse_args()

    guides = json.loads((HERE / "guides.json").read_text())
    unknown = set(args.pages) - set(guides)
    if unknown:
        parser.error("not in guides.json: " + ", ".join(sorted(unknown)))
    if args.accept and not args.pages:
        parser.error("--accept needs the pages you updated")
    names = args.pages or list(guides)

    index, categories = read_index()
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, names, [guides[n] for n in names], [index] * len(names)))

    if args.accept:
        return 0 if all([accept(r) for r in results]) else 1

    if not args.pages:
        # A page added without an entry would otherwise never be checked
        helpers = {"custom-sku", "placeholder"}
        for path in sorted(PRODUCTS.glob("*-bomgen.html")):
            name = path.name.removesuffix("-bomgen.html")
            if name not in guides and name not in helpers:
                results.append({"page": name, "status": "error", "error": "missing from guides.json"})

    moved = wrong_categories({n: guides[n] for n in names}, categories)
    summary = report(results, moved)
    if args.summary:
        args.summary.write_text(summary)
    print(summary)
    print(details(results))
    # Out-of-date pages are the normal output; a check that didn't run, a wrong link
    # or a wrong category is a failure
    return 2 if any(r["status"] == "error" for r in results) or wrong_links(results) or moved else 0


if __name__ == "__main__":
    sys.exit(main())
