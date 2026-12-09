#!/usr/bin/env python3
"""Build search-engine landing pages from master_catalog.json.

Writes library/ (composer index, one page per composer, one page per engraved score),
sitemap.xml and robots.txt. Run from anywhere after the catalog changes:

    python3 tools/build_pages.py

Score pages never link to a PDF directly. They link back to the library (/?score=ID),
so whatever access rules the main page applies still apply.
"""
import html, json, os, re, shutil, unicodedata
from collections import defaultdict
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://organists.org"
GOATCOUNTER = "organlibrary"   # keep in step with GOATCOUNTER_CODE in index.html; "" turns it off


def esc(v):
    return html.escape(str(v or ""), quote=True)


def slugify(v, limit=80):
    v = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", v).strip("-")[:limit].strip("-") or "item"


def unique(slug, used):
    # Lower-case slugs, so names cannot collide on a case-insensitive Mac disk.
    out, n = slug, 2
    while out in used:
        out, n = "%s-%d" % (slug, n), n + 1
    used.add(out)
    return out


CSS = """
body{font-family:Inter,-apple-system,BlinkMacSystemFont,sans-serif;background:#FAF8F5;color:#1E242B;line-height:1.55;margin:0}
main{max-width:760px;margin:0 auto;padding:1.5rem 1.1rem 3rem}
h1{font-family:'Cormorant Garamond',Georgia,serif;font-size:2rem;line-height:1.2;margin:.8rem 0 .2rem}
h2{font-family:'Cormorant Garamond',Georgia,serif;font-size:1.4rem;margin:1.8rem 0 .4rem}
a{color:#1D4E89} .sub{color:#4E5863;margin:0}
.card{background:#fff;border:1px solid #E2DCD0;border-radius:14px;padding:1.1rem 1.25rem;margin-top:1rem}
dl{display:grid;grid-template-columns:max-content 1fr;gap:.35rem 1rem;margin:0;font-size:.93rem}
dt{color:#76808B} dd{margin:0}
.btn{display:inline-block;background:#1D4E89;color:#fff;text-decoration:none;font-weight:600;padding:.65rem 1.1rem;border-radius:9px;margin-top:1rem}
ul{padding-left:1.2rem} li{margin:.3rem 0;font-size:.95rem} .muted{color:#76808B;font-size:.85rem}
"""


def page(path, title, desc, body):
    gc = ('<script async src="https://gc.zgo.at/count.js" data-goatcounter="https://%s.goatcounter.com/count"></script>\n'
          % GOATCOUNTER) if GOATCOUNTER else ""
    doc = ("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s/%s">
<link rel="stylesheet" href="/library/style.css">
%s</head>
<body><main>
<p class="muted"><a href="/">Public Organ Library</a> &middot; <a href="/library/">Browse by composer</a></p>
%s
</main></body></html>
""" % (esc(title), esc(desc), SITE, path, gc, body))
    full = os.path.join(ROOT, path + "index.html" if path.endswith("/") else path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(doc)


def voicing_text(v):
    v = (v or "").lower()
    if "harmonium" in v:
        return "Harmonium"
    if "manualiter" in v or "2-staff" in v:
        return "Manuals only"
    if "3-staff" in v or "pedal" in v:
        return "Organ with pedal"
    return ""


def main():
    with open(os.path.join(ROOT, "master_catalog.json"), encoding="utf-8") as f:
        raw = json.load(f)
    items = raw if isinstance(raw, list) else raw.get("scores", [])
    out = os.path.join(ROOT, "library")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, "scores"))
    os.makedirs(os.path.join(out, "composers"))
    with open(os.path.join(out, "style.css"), "w") as f:
        f.write(CSS.strip() + "\n")

    by_composer = defaultdict(list)
    for it in items:
        by_composer[it.get("composer") or "Anonymous"].append(it)
    used_c, used_s, cslug, sslug = set(), set(), {}, {}
    for c in sorted(by_composer):
        cslug[c] = unique(slugify(c), used_c)
    engraved = [it for it in items if it.get("ingest_method") != "link-only"]
    for it in sorted(engraved, key=lambda x: str(x["id"])):
        words = "%s %s %s" % (it.get("composer"), it.get("title") or it["id"], it.get("catalog_num") or "")
        sslug[it["id"]] = unique(slugify(words), used_s)

    urls = ["", "library/"]
    for it in engraved:
        title = it.get("title_de") or it.get("title") or it["id"]
        comp = it.get("composer") or "Anonymous"
        english = it.get("title_en") if it.get("title_en") != title else ""
        num = it.get("catalog_num") or ""
        path = "library/scores/%s.html" % sslug[it["id"]]
        voice = voicing_text(it.get("voicing"))
        head = " ".join(x for x in [title, "(%s)" % num if num and num not in title else ""] if x)
        facts = [("Composer", comp), ("Dates", it.get("composer_dates")), ("Catalogue number", num),
                 ("Scoring", voice), ("Key", it.get("key_signature")), ("Time", it.get("time_signature")),
                 ("Season", it.get("season")), ("Service use", ", ".join(it.get("service_use") or [])),
                 ("Source", it.get("source_repository")), ("Licence noted", it.get("license"))]
        dl = "".join("<dt>%s</dt><dd>%s</dd>" % (esc(k), esc(v)) for k, v in facts if v)
        src = it.get("source_url") or ""
        srclink = ('<p class="muted"><a href="%s" rel="noopener">Source of this edition</a></p>' % esc(src)
                   ) if src.startswith("https://") else ""
        others = [o for o in by_composer[comp] if o["id"] != it["id"] and o["id"] in sslug][:8]
        more = ""
        if others:
            more = "<h2>More engraved scores by %s</h2><ul>%s</ul>" % (esc(comp), "".join(
                '<li><a href="/library/scores/%s.html">%s</a></li>' % (sslug[o["id"]], esc(o.get("title") or o["id"]))
                for o in others))
        body = ('<h1>%s</h1>%s<p class="sub"><a href="/library/composers/%s.html">%s</a></p>'
                '<div class="card">%s<p>Engraved organ score in two PDF layouts: <strong>Tablet</strong> (for an iPad and '
                'forScore) and <strong>Print</strong> (with a binding gutter).</p><dl>%s</dl>'
                '<a class="btn" href="/?score=%s">Get this score</a>%s</div>%s') % (
            esc(head), '<p class="sub"><em>%s</em></p>' % esc(english) if english else "", cslug[comp], esc(comp),
            '<p><strong>A new edition for members.</strong></p>' if it.get("tier") == "premium" else "",
            dl, quote(str(it["id"]), safe=""), srclink, more)
        page(path, "%s, %s: organ score PDF for tablet and print | organists.org" % (head, comp),
             "%s by %s%s. Engraved organ score in tablet (forScore) and print PDF layouts at the Public Organ Library."
             % (head, comp, " (%s)" % english if english else ""), body)
        urls.append(path)

    index = []
    for comp in sorted(by_composer, key=lambda c: slugify(c)):
        works = sorted(by_composer[comp], key=lambda x: slugify(x.get("title") or x["id"]))
        path = "library/composers/%s.html" % cslug[comp]
        lis = []
        for it in works:
            title = it.get("title") or it.get("title_de") or it["id"]
            num = it.get("catalog_num") or ""
            if num and num not in title:
                title = "%s (%s)" % (title, num)
            if it["id"] in sslug:
                lis.append('<li><a href="/library/scores/%s.html">%s</a> <span class="muted">engraved PDF</span></li>'
                           % (sslug[it["id"]], esc(title)))
            else:
                lis.append('<li><a href="/?score=%s">%s</a> <span class="muted">free scan%s</span></li>' % (
                    quote(str(it["id"]), safe=""), esc(title),
                    ", " + esc(it["source_repository"]) if it.get("source_repository") else ""))
        n = len(works)
        body = ('<h1>%s</h1><p class="sub">%d organ score%s in the library</p>'
                '<a class="btn" href="/?composer=%s">Search and filter these</a><div class="card"><ul>%s</ul></div>') % (
            esc(comp), n, "" if n == 1 else "s", quote(comp, safe=""), "".join(lis))
        page(path, "%s: organ music | organists.org" % comp,
             "Public-domain organ music by %s: %d score%s at the Public Organ Library." % (comp, n, "" if n == 1 else "s"),
             body)
        urls.append(path)
        index.append('<li><a href="/library/composers/%s.html">%s</a> <span class="muted">%d</span></li>'
                     % (cslug[comp], esc(comp), n))
    page("library/", "Organ music by composer | organists.org",
         "Browse public-domain organ scores by composer at the Public Organ Library.",
         "<h1>Organ music by composer</h1><div class=\"card\"><ul>%s</ul></div>" % "".join(index))

    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.writelines("<url><loc>%s/%s</loc></url>\n" % (SITE, u) for u in urls)
        f.write("</urlset>\n")
    with open(os.path.join(ROOT, "robots.txt"), "w") as f:
        f.write("User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % SITE)
    print("%d score pages, %d composer pages, %d sitemap URLs" % (len(engraved), len(by_composer), len(urls)))


if __name__ == "__main__":
    main()
