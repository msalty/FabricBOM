# Ordering guide checks

Every product page is built from a Fortinet ordering guide and cites its revision
(for example `FDD-OG-R12-20260323`). `check.py` finds the current guides on
https://docs.fortinet.com/ordering-guides, the source of truth, downloads them, compares
revisions, and lists the part numbers that differ. The page's own text is the only place
its revision is written down.

The **Ordering guides** workflow runs it every Monday and keeps one GitHub issue
(label `ordering-guides`) up to date: opened when a page falls behind, commented on when
another guide is revised, closed when everything is current. The run fails if a guide
couldn't be downloaded or read, or if a page's guide link or sidebar
category is wrong. Run it any time from the Actions tab.

## Updating a page

```bash
pip install -r tools/ordering-guides/requirements.txt
```

```bash
python3 tools/ordering-guides/check.py fortiddos
```

1. Read the listed differences and the guide itself, and update `products/<page>-bomgen.html`.
2. Change the revision everywhere the page cites it. The check reports a page that cites two.
3. Bump `VERSION` in `sw.js` so installed copies pick the page up.
4. Record the guide the page now matches, and commit the file it writes to `baselines/`:

```bash
python3 tools/ordering-guides/check.py --accept fortiddos
```

`--accept` refuses if the page doesn't cite the current revision. It can't tell whether the
content was really updated, so don't change the revision alone.

## Reading the report

`F120G-1329` means model code F120G with service code 1329, as in `FC-10-F120G-1329-02-DD`.

- **Compared with the page itself**: the first time a page is reviewed. A part number counts as
  covered if both its codes appear on the page, because pages build many part numbers in
  code. Expect some misses, and some "not in the new guide" entries that came from the price list.
- **Compared with the guide the page was built from**: once a baseline is recorded. Exact, and
  it also lists new or changed lines, such as limits and notes. Baselines store hashes of
  the lines, not the guide's text.

Table cells that couldn't be read are printed as they are, to check by hand.

## Guide links

`guides.json` maps each page to the guide's title on https://docs.fortinet.com/ordering-guides,
and the PDF link is read from there on every run. If Fortinet renames or drops a guide, the check
fails and says which one. New product pages need an entry; the check fails without one.

Each page also links to its guide in the line under its title (`data-fb-role="ordering-guide"`).
The check compares that link with the one on docs.fortinet.com. Fortinet keeps a guide's address when
it revises it, so the link always opens the newest guide, even when the page is a revision behind.

## Sidebar categories

The sidebar groups products the way https://docs.fortinet.com/ordering-guides does, in the same
order, without Fortinet's numbers. The categories are in `CATALOG` in `index.html`. The check reports
a product Fortinet has moved, or a category it has renamed. Move the product's line to match.

## Exceptions

FortiPresence has no ordering guide, so it links straight to its datasheet. Its category isn't
checked; it sits with FortiAP, whose guide covers it.
FortiNDR's guide has no document id, so its page cites the date stored in the PDF
(`dated 2026-11-03`).
FortiAP's guide is tracked, but its datasheet (`FAP-DAT-…`) is not.

GitHub pauses scheduled workflows in public repositories after 60 days without activity; it
emails first, and the Actions tab has a button to turn them back on.
