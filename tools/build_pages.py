#!/usr/bin/env python3
"""Builds the search-engine pages for nikouierugs.com.

The public site is one page (index.html) with #hash routes, which search engines and
AI crawlers cannot read as separate pages. This script reads the same data the site uses
(the C and N arrays in index.html plus data/overrides.json) and writes plain HTML pages
with real addresses, so every carpet can be found on Google and quoted by AI assistants.

Run from the repo root:  python3 tools/build_pages.py
It is safe to run again and again: it rewrites only what it generated before.

Writes: site.css, isfahan-carpets/, luxury-persian-carpets/, persian-kilims-rugs/,
        isfahan-carpet-guide/, heritage/, trade/, sitemap.xml, robots.txt, llms.txt,
        and the block between <!--SEO:START--> and <!--SEO:END--> in index.html.
Rules kept: sizes in feet first with cm under it (cm is the stored value), ages as periods, no prices, Pile/Warp/Origin shown only when filled in by hand.
"""
import json, re, html, os, shutil, datetime, unicodedata, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://nikouierugs.com"
BRAND = "Nikouie Fine Rugs"
# Short name Google shows above the address in search results (WebSite name + og:site_name). The full brand stays the alternate.
SITE_NAME = "Nikouie Rugs"
WA = "16479759643"
PHONE = "+1 647 975 9643"
PHONE_IR = "+98 912 125 5070"          # Iran, phone (published at Shayan's request, 15 Dec 2026)
TEL_IR = "989121255070"
EMAIL = "info@nikouierugs.com"
IG = ["https://www.instagram.com/houseofisfahancarpet/", "https://www.instagram.com/houseofpersiancarpet/",
      "https://www.instagram.com/houseofmoderncarpet/"]
# Workshops the site itself names as Isfahan's master workshops.
ISF_SHOPS = {"Seirafian", "Dardashti", "Haghighi", "Mahdiee", "Shahabpour", "Moayedi"}
P_CARPETS, P_LUX, P_KILIMS, P_GUIDE = "isfahan-carpets", "luxury-persian-carpets", "persian-kilims-rugs", "isfahan-carpet-guide"
P_SEI = "seirafian-carpets"

e = lambda t: html.escape(str(t if t is not None else ""), quote=True)
src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()


def js_array(tag):
    i = src.index(tag)
    return json.JSONDecoder().raw_decode(src[src.index("[", i):])[0]


def cm_size(t):
    t = str(t or "")
    if re.search(r"\d\s*m\b", t) and "cm" not in t:
        t = re.sub(r"\d+(?:[.,]\d+)?", lambda m: str(round(float(m.group(0).replace(",", ".")) * 100)), t)
        t = re.sub(r"(\d)\s*m\b", r"\1 cm", t)
    return t


def ft_in(cm):
    i = int(cm / 2.54 + 0.5)
    return "%d\u2032%d\u2033" % (i // 12, i % 12)


def ft_of(t):
    t = str(t or "")
    if not re.search(r"\d\s*cm\b", t):
        return ""
    t = re.sub(r"\d+(?:[.,]\d+)?", lambda m: ft_in(float(m.group(0).replace(",", "."))), t)
    return re.sub(r"\s*cm\b", "", t, count=1)


def ft_both(t):
    f = ft_of(t)
    return "%s (%s)" % (f, t) if f else str(t or "")


def size_html(c):
    s = c.get("size")
    if not s:
        return "Size on request"
    f = ft_of(s)
    return '<span class="ft">%s</span><span class="cmx">%s</span>' % (e(f), e(s)) if f else e(s)


def age_label(a):
    t = str(a or "").strip()
    if not t:
        return t
    if re.match(r"(new|contemporary|نو|جدید)", t, re.I):
        return "Contemporary"
    if re.search(r"c\.\s*\d{4}s|century|era\b|antique|\b(1[5-9]\d\d|20\d\d)\b", t, re.I):
        return t
    m = re.search(r"\d+", t)
    if not m:
        return t
    n = int(m.group(0))
    if n <= 5:
        return "Contemporary"
    return ("Antique · " if n >= 100 else "") + "c. %ds" % ((2026 - n) // 10 * 10)


def slugify(t):
    t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


# ---------- data, with the staff-area overrides applied the same way the site does ----------
C = js_array("const C=/*DATA*/")
N = js_array("const N=/*NDATA*/")
try:
    OVR = json.load(open(os.path.join(ROOT, "data", "overrides.json"), encoding="utf-8"))
except Exception:
    OVR = {}
by = {c["id"]: c for c in C}
nby = {n["id"]: n for n in N}
for i, ed in (OVR.get("edit") or {}).items():
    t = by.get(i) or nby.get(i)
    if t:
        t.update(ed)
for c in OVR.get("add") or []:
    if not c or not c.get("id"):
        continue
    if c["id"] in by:
        C[[x["id"] for x in C].index(c["id"])] = c
    else:
        C.append(c)
    by[c["id"]] = c
gone = set(OVR.get("remove") or [])
C = [c for c in C if c["id"] not in gone]
N = [n for n in N if n["id"] not in gone]
try:  # studio galleries for carpets published from the staff area
    gi = src.index("const GAL=")
    GAL = json.JSONDecoder().raw_decode(src[src.index("{", gi):])[0]
except Exception:
    GAL = {}
for c in C:
    g = GAL.get(c["id"])
    if g and not c.get("gal"):
        c.update({k: v for k, v in g.items() if k in ("gal", "details")})
try:
    MASTER_TXT = json.load(open(os.path.join(ROOT, "data", "masters.json"), encoding="utf-8"))
except Exception:
    MASTER_TXT = {}
def is_sold(c):
    v = c.get("sold")
    return bool(v) and str(v).strip().lower() not in ("0", "no", "false")


def price_num(c):
    t = str(c.get("price") if c.get("price") is not None else "").strip()
    m = re.sub(r"[^0-9.]", "", t)
    try:
        n = float(m)
    except ValueError:
        return 0
    n = n * 1000 if t.lower().endswith("k") else n
    return int(n) if n > 0 else 0


def price_txt(c):
    return "Sold" if is_sold(c) else ("USD {:,}".format(price_num(c)) if price_num(c) else "Price on request")


def price_tag(c):
    cls = " pr-sold" if is_sold(c) else ("" if price_num(c) else " pr-req")
    return '<span class="pr%s">%s</span>' % (cls, price_txt(c))


# same order as the site's Featured sort: the curated ORDER list, then anything new, then sold pieces
try:
    oi = src.index("const ORDER=")
    ORDER = json.JSONDecoder().raw_decode(src[src.index("[", oi):])[0]
except Exception:
    ORDER = []
_rank = {i: k for k, i in enumerate(ORDER)}
C.sort(key=lambda c: (1 if is_sold(c) else 0, _rank.get(c["id"], 900000)))
N.sort(key=is_sold)  # sold pieces last, otherwise the order is kept
for c in C:
    c["size"] = cm_size(c.get("size"))
    c["_slug"] = (slugify(c.get("en")) or "carpet") + "-" + slugify(c["id"])
    c["_url"] = "/%s/%s/" % (P_CARPETS, c["_slug"])
for n in N:
    n["_slug"] = (slugify(n.get("en")) or "rug") + "-" + slugify(n["id"])
    n["_url"] = "/%s/%s/" % (P_KILIMS, n["_slug"])


def masters_of(c):
    """The named members of the Seirafian family who wove a piece. A joint piece ("Mahmoud & Mohammadreza Seirafian",
    "Mahmoud and Mohammad Seirafian") counts for each of them; pieces signed only "Seirafian" give an empty list."""
    w = (c.get("weaver") or "").strip()
    if not w.endswith(" Seirafian"):
        return []
    out = []
    for part in re.split(r"\s*(?:&|,|\band\b)\s*", w):
        first = re.sub(r"\s*Seirafian$", "", part).strip()
        if first and first + " Seirafian" not in out:
            out.append(first + " Seirafian")
    return out


def weaver_links(c):
    """The Weaver row: each Seirafian name links to that master's page, the text stays as typed."""
    t = e(c.get("weaver"))
    for m in sorted(masters_of(c), key=len, reverse=True):
        first = e(m[:-len(" Seirafian")])
        t = re.sub(r"(?<![\w>])%s(?: Seirafian)?(?![\w<])" % re.escape(first), lambda x: '<a href="%s">%s</a>' % (m_url(m), x.group(0)), t, count=1)
    return t


def js_obj(mark, op):
    return json.JSONDecoder().raw_decode(src[src.index(op, src.index(mark)):])[0]


WV, WVSKIP = js_obj("const WV=/*WEAVERS*/", "{"), js_obj("const WVSKIP=/*WVSKIP*/", "[")


def weaver_box(c):
    """The small photo and note about the weaver under a carpet; same markup as weaverBox() in index.html."""
    k = (c.get("weaver") or "").strip()
    w = WV.get(k)
    if not w or c["id"] in WVSKIP:
        return ""
    return ('<div class="wv"><img src="/%s" alt="%s" loading="lazy"><div><span class="cap muted">The weaver</span><h2 class="name">%s</h2><p>%s</p><small>Photo: %s</small><a class="link" href="%s">%s</a></div></div>'
            % (w["img"], e(w["cap"]), e(w.get("name") or k), e(w["note"]), e(w["cap"]), w["link"], e(w["lt"])))


MASTERS = {}
for c in C:
    for m in masters_of(c):
        MASTERS.setdefault(m, []).append(c)
MASTERS = dict(sorted(MASTERS.items(), key=lambda kv: (-len(kv[1]), kv[0])))
SEI = [c for c in C if c.get("shop") == "Seirafian"]
m_url = lambda name: "/%s/%s/" % (P_SEI, slugify(name))


def exists(p):
    return os.path.exists(os.path.join(ROOT, p.lstrip("/")))


def pic(x, k):
    if x.get("gal"):
        return "/" + x["gal"][0]["l" if k == "list" else "v"]
    if x.get("lo") or not exists("img/%s-%s.webp" % (x["id"], k)):
        return "/img/%s-list.webp" % x["id"]
    return "/img/%s-%s.webp" % (x["id"], k)


def shop_of(c):
    return "Isfahan" if c.get("shop") in (None, "", "Unrecorded") else c["shop"]


def is_isfahan(c):
    return c.get("shop") in ISF_SHOPS or "isfahan" in (str(c.get("origin")) + str(c.get("type"))).lower()


def kind_word(c):
    return {"Rugs": "rug", "Carpets": "carpet", "Square": "square carpet", "Pictorials": "pictorial carpet"}.get(c.get("cat"), "carpet")


def is_lux(c):
    return bool(re.search("silk", c.get("material") or "", re.I)) or c.get("cat") == "Pictorials" or (c.get("kd") or 0) >= 144


# Modern pieces (design or type says "Modern") are listed under Modern Rugs & Others, not with the Isfahan carpets.
is_mod = lambda c: "modern" in ((c.get("design") or "") + " " + (c.get("type") or "")).lower()
MOD = [c for c in C if is_mod(c)]
CP = [c for c in C if not is_mod(c)]
LUX = [c for c in CP if is_lux(c)]

# ---------- shared page shell, taken from index.html so the pages match the site ----------
i0 = src.index("<style>", src.index("</head>"))
CSS = src[i0 + 7:src.index("</style>", i0)]
EXTRA = """
/* additions for the plain HTML pages */
.seo-top{padding-block:clamp(36px,5vw,64px) 0}
.seo-top .lede{max-width:66ch}
.faq{display:grid;gap:26px;max-width:74ch}
.faq h3{font-family:var(--f-name);letter-spacing:0;font-size:1.3rem;margin-bottom:8px}
.guide{display:grid;gap:clamp(40px,6vw,72px)}
.guide .prose{max-width:70ch}
.guide h2{margin-bottom:18px}
.parts{display:grid;gap:22px;max-width:74ch;padding:0;margin:0;list-style:none}
.parts h3{font-family:var(--f-name);letter-spacing:0;margin-bottom:6px}
.hright .btn{min-height:38px;padding:0 18px}
.textlinks{display:flex;flex-wrap:wrap;gap:10px 26px}
.sz .pr{color:var(--ink);letter-spacing:.02em}.sz .pr-req{color:var(--muted)}.sz .pr-sold{color:var(--muted);letter-spacing:.18em;text-transform:uppercase}
.amount{font:400 clamp(1.7rem,2.6vw,2.2rem)/1.1 var(--f-name);font-variant-numeric:lining-nums tabular-nums;color:var(--ink)}
.fam{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:clamp(28px,5vw,72px);align-items:start}
.fam .prose{display:grid;gap:16px;max-width:60ch}
.fam .pics{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:start}
.famfig{margin:0;display:grid;gap:10px}
.famfig img{width:100%;height:auto;display:block;background:var(--well,#e9e2d6)}
.famfig figcaption{font-size:.84rem;line-height:1.5;color:var(--muted)}
.mhead{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,4fr);gap:clamp(28px,5vw,72px);align-items:start}
.mtop{display:grid;grid-template-columns:minmax(0,6fr) minmax(0,5fr);gap:clamp(28px,5vw,72px);align-items:start}
.mtop .mpics{display:grid;gap:22px;align-items:start}
.mtop .mpics.duo{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px}
.mtop .mpics:not(.duo) .tall{max-width:68%}
@media(max-width:820px){.mtop .mpics:not(.duo) .tall{max-width:none}}
@media(max-width:820px){.fam,.mhead,.mtop{grid-template-columns:minmax(0,1fr)}}
"""
CSS_V = hashlib.sha1((CSS + EXTRA).encode()).hexdigest()[:8]     # changes whenever the styles change, so browsers fetch the new file
open(os.path.join(ROOT, "site.css"), "w", encoding="utf-8").write(
    "/* Generated by tools/build_pages.py from the styles in index.html. Do not edit by hand. */\n" + CSS + EXTRA)

# The top tabs open the main interactive collections (filters, photo galleries); the plain pages stay linked from the footer.
NAV = [("/#carpets", "Premium Carpets", "carpets"), ("/#collection", "Modern Rugs &amp; Others", "kilims"),
       ("/%s/" % "seirafian-carpets", "Seirafian &amp; Other Workshops", "workshops"),
       ("/#anatomy", "The Rug", "guide"), ("/heritage/", "Heritage &amp; History", "heritage"),
       ("/#contact", "Contact &amp; Trade", "contact")]
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500&family=Gilda+Display&family=Cormorant+Garamond:ital,wght@1,400&family=Jost:wght@300;400;500&family=Vazirmatn:wght@300;400&family=Noto+Nastaliq+Urdu:wght@400;500&display=swap">')
ORG = {"@type": "Organization", "@id": SITE + "/#org", "name": BRAND, "alternateName": SITE_NAME, "url": SITE + "/",
       "logo": SITE + "/img/logo-ink.png", "image": SITE + "/img/hero-studio.webp",
       "description": "Family carpet house trading hand-knotted Isfahan carpets since the 1940s, now in its third generation. "
                      "Supplies signed Persian carpets from Isfahan's master workshops to retailers, interior designers and private buyers worldwide.",
       "email": EMAIL, "telephone": ["+" + WA, "+" + TEL_IR], "sameAs": IG,
       "knowsAbout": ["Isfahan carpets", "Persian carpets", "Hand-knotted silk carpets", "Seirafian carpets", "Persian kilims"],
       "areaServed": ["Canada", "Worldwide"],
       "address": [{"@type": "PostalAddress", "addressLocality": "Isfahan", "addressCountry": "IR"},
                   {"@type": "PostalAddress", "addressLocality": "Toronto", "addressRegion": "ON", "addressCountry": "CA"}],
       "contactPoint": [{"@type": "ContactPoint", "contactType": "sales", "telephone": "+" + WA, "email": EMAIL, "areaServed": "CA",
                         "availableLanguage": ["English", "Persian"]},
                        {"@type": "ContactPoint", "contactType": "sales", "telephone": "+" + TEL_IR, "areaServed": "IR",
                         "availableLanguage": ["Persian", "English"]}]}


def ld(*objs):
    return "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(
        dict({"@context": "https://schema.org"}, **o), ensure_ascii=False, separators=(",", ":")) for o in objs)


def crumbs_ld(trail):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": k + 1, "name": n, "item": SITE + u} for k, (n, u) in enumerate(trail)]}


def page(path, title, desc, body, cur="", image="/img/hero-studio.webp", lds=(), og="website"):
    url = SITE + path
    nav = "".join('<a href="%s"%s>%s</a>' % (h, ' aria-current="page"' if k == cur else "", t) for h, t, k in NAV)
    out = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="192x192" href="/img/favicon.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<meta property="og:site_name" content="{SITE_NAME}"><meta property="og:type" content="{og}"><meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}{image}">
<meta name="twitter:card" content="summary_large_image">
{FONTS}
<link rel="stylesheet" href="/site.css?v={CSS_V}">
{ld(*lds)}</head>
<body>
<header class="site" id="hdr">
  <div class="in">
    <div class="hrow">
      <div class="hleft"><button class="menu-btn" id="menuBtn" aria-label="Open menu" aria-expanded="false"><i></i><i></i><i></i></button></div>
      <a class="logo-h" href="/" aria-label="{BRAND}, home"><span class="row"><img class="mk" src="/img/mark-ink.png" alt="" width="197" height="260"><span style="display:grid;gap:5px;justify-items:center"><img class="wd" src="/img/word-ink.png" alt="Nikouie" width="720" height="111"><img class="tg" src="/img/tag-ink.png" alt="Fine Rugs" width="720" height="33"></span></span></a>
      <div class="hright"><a class="btn ghost" href="https://wa.me/{WA}" target="_blank" rel="noopener">WhatsApp</a></div>
    </div>
    <nav class="main" id="nav" aria-label="Main">{nav}</nav>
  </div>
</header>
<main>
{body}
</main>
<footer>
  <div class="in">
    <div class="cols">
      <div><a href="/" aria-label="{BRAND}, home"><img src="/img/logo-ink.png" alt="{BRAND}" width="495" height="520" style="width:132px;height:auto"></a>
        <p class="muted" style="margin-top:16px;max-width:36ch">Hand-knotted Isfahan carpets, supplied to rug retailers and designers. Prices on request.</p></div>
      <div><h4>Collection</h4><ul><li><a href="/{P_CARPETS}/">Isfahan carpets</a></li><li><a href="/{P_SEI}/">Seirafian carpets</a></li><li><a href="/masters/">The masters</a></li><li><a href="/{P_LUX}/">Luxury Persian carpets</a></li><li><a href="/{P_KILIMS}/">Modern rugs &amp; others</a></li><li><a href="/{P_GUIDE}/">Isfahan carpet guide</a></li></ul></div>
      <div><h4>House</h4><ul><li><a href="/heritage/">Heritage &amp; History</a></li><li><a href="/#contact">Contact &amp; Trade</a></li><li><a href="/trade/">Wholesale</a></li><li><a href="/catalogue/nikouie-fine-rugs-catalogue-one.pdf" target="_blank" rel="noopener">Catalogue</a></li></ul></div>
      <div><h4>Reach us</h4><ul>
        <li><a href="tel:+{WA}">Phone, Canada</a></li>
        <li><a href="tel:+{TEL_IR}">Phone, Iran</a></li>
        <li><a href="https://wa.me/{WA}" target="_blank" rel="noopener">WhatsApp</a></li>
        <li><a href="mailto:{EMAIL}">Email</a></li>
        <li><a href="{IG[0]}" target="_blank" rel="noopener">Instagram</a></li></ul></div>
    </div>
    <div class="small"><span>© {BRAND} · Isfahan, Iran · Toronto, Canada</span><span>Every piece hand-knotted. Photographs show the actual carpet.</span></div>
  </div>
</footer>
<script>(function(){{var b=document.getElementById("menuBtn"),n=document.getElementById("nav");b.onclick=function(){{var o=n.classList.toggle("open");b.setAttribute("aria-expanded",o)}}}})();</script>
<script>/* carpet cards: arrows flip through the photos; a click opens the piece in the main site, where the full gallery is */
document.addEventListener("click",function(ev){{
  var b=ev.target.closest(".garr");
  if(b){{ev.preventDefault();ev.stopPropagation();
    var w=b.closest(".well.gal"),g=JSON.parse(w.dataset.gal||"[]"),n=g.length;if(!n)return;
    var i=((+w.dataset.i||0)+(b.classList.contains("r")?1:-1)+n)%n;w.dataset.i=i;
    var im=w.querySelector("img");im.classList.add("swap");
    var nx=new Image();nx.onload=function(){{im.src=nx.src;requestAnimationFrame(function(){{im.classList.remove("swap")}})}};nx.src=g[i];
    [].forEach.call(w.querySelectorAll(".gdots i"),function(d,k){{d.classList.toggle("on",k===i)}});return}}
  var a=ev.target.closest("a[data-go]");
  if(a&&!ev.defaultPrevented&&ev.button===0&&!ev.metaKey&&!ev.ctrlKey&&!ev.shiftKey&&!ev.altKey){{ev.preventDefault();location.href="/"+a.dataset.go}}
}},true);</script>
{ANALYTICS}</body>
</html>
"""
    d = os.path.join(ROOT, path.strip("/"))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(out)
    PAGES.append(path)


# Visitor counting (Cloudflare Web Analytics, no cookies). The same snippet sits at the end of index.html.
ANALYTICS = """<!-- Cloudflare Web Analytics --><script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{"token": "7686f2afd9794b318d61339f5f6f98b7"}'></script><!-- End Cloudflare Web Analytics -->\n"""
PAGES = []


def inquire(msg, subj):
    """One "Inquire" button: opens WhatsApp and email, each already carrying this piece's name and reference. No script needed."""
    from urllib.parse import quote
    return ('<details class="inq"><summary class="btn">Inquire</summary><div class="inqp">'
            '<a href="%s" target="_blank" rel="noopener"><span class="cap">WhatsApp</span><b>%s</b></a>'
            '<a href="mailto:%s?subject=%s&amp;body=%s"><span class="cap">Email</span><b>%s</b></a>'
            '<p>Either one opens with this piece already named in your message.</p></div></details>'
            % (wa(msg), PHONE, EMAIL, quote(subj), quote(msg), EMAIL))


def wa(text):
    from urllib.parse import quote
    return "https://wa.me/%s?text=%s" % (WA, quote(text))


def band():
    return f"""<section class="band"><div class="in">
    <div style="display:grid;gap:14px;justify-items:center"><span class="cap muted">For retailers and designers</span><h2>Stocking Persian carpets?</h2>
      <p class="muted lede">Tell us about your store and we'll send current availability and pricing on WhatsApp or email.</p></div>
    <div class="actions" style="justify-content:center"><a class="btn" href="https://wa.me/{WA}" target="_blank" rel="noopener">WhatsApp us</a><a class="btn ghost" href="/trade/">Trade enquiries</a></div>
  </div></section>"""


def nq(x, big=False):
    if not x.get("nq"):
        return ""
    st = "font-size:1.6rem;text-align:right" if big else "text-align:right;font-size:.95rem;margin-top:-.15em"
    return '<span class="nq" lang="fa" style="%s">%s</span>' % (st, e(x["nq"]))


def card(c, lazy=True):
    alt = "%s, hand-knotted %s%s, reference %s" % (c["en"], "Isfahan " if is_isfahan(c) else "", kind_word(c), c["ref"])
    wh = "" if c.get("gal") else ' width="%s" height="%s"' % (c.get("w"), c.get("h"))
    # href stays the plain page (for search engines); a click opens the piece in the main site, with its photo gallery
    g = c.get("gal") or []
    if len(g) > 1:
        well = f"""<div class="well gal" data-i="0" data-gal="{e(json.dumps(['/' + x['l'] for x in g]))}"><img src="{pic(c, 'list')}" alt="{e(alt)}"{' loading="lazy"' if lazy else ''}>
      <button class="garr l" type="button" aria-label="Previous photo"><svg viewBox="0 0 10 16" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M8 1 2 8l6 7"/></svg></button>
      <button class="garr r" type="button" aria-label="Next photo"><svg viewBox="0 0 10 16" fill="none" stroke="currentColor" stroke-width="1.4"><path d="m2 1 6 7-6 7"/></svg></button>
      <div class="gdots">{''.join('<i%s></i>' % ('' if k else ' class="on"') for k in range(len(g)))}</div></div>"""
    else:
        well = f"""<div class="well"><img src="{pic(c, 'list')}"{wh} alt="{e(alt)}"{' loading="lazy"' if lazy else ''}></div>"""
    return f"""<a class="card" href="{c['_url']}" data-go="#carpet-{c['id']}">
    {well}
    <div class="meta"><span class="cap shop">{e("Modern" if is_mod(c) else shop_of(c))}</span>
      <h3 class="name">{e(c['en'])}</h3>{nq(c)}
      <span class="sz"><span>{size_html(c)}</span>{price_tag(c)}</span></div></a>"""


def ncard(n, lazy=True):
    lab = "Kilim · flatweave" if n["kind"] == "Kilim" else "Rug · hand-knotted"
    alt = "%s, Persian %s, reference %s" % (n["en"], "kilim" if n["kind"] == "Kilim" else "hand-knotted rug", n["ref"])
    return f"""<a class="card" href="{n['_url']}" data-go="#item-{n['id']}">
    <div class="well"><img src="{pic(n, 'list')}" width="{n.get('w')}" height="{n.get('h')}" alt="{e(alt)}"{' loading="lazy"' if lazy else ''}></div>
    <div class="meta"><span class="cap shop">{lab}</span>
      <h3 class="name">{e(n['en'])}</h3>{nq(n)}{'<span class="sz">' + price_tag(n) + '</span>' if is_sold(n) else ''}</div></a>"""


def short(t, n=158):
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= n:
        return t
    return t[:n - 1].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


# ---------- one page per premium carpet ----------
def piece_page(c):
    isf = is_isfahan(c)
    kw = ("Isfahan " if isf else "Persian ") + kind_word(c)
    sub = c.get("desc") or c.get("design") or ""
    wv = (c.get("weaver") or "").strip()
    maker = wv if (wv and not wv.lower().startswith("unknown") and "workshop" not in wv.lower()) else (c["shop"] if shop_of(c) != "Isfahan" else "")
    base = "%s: %s%s" % (c["en"], kw.title(), (" by " + maker) if maker else "")
    title = next((x for x in (base + " | " + BRAND, base + " | Nikouie", base) if len(x) <= 68), short(base, 68))
    bits = [("Hand-knotted %s" % kw) + ((", " + sub) if sub else ""), ft_both(c.get("size")),
            (c.get("knots") or "").split(" · ")[0], ("Woven by " + c["weaver"]) if c.get("weaver") else "",
            c.get("material"), age_label(c.get("age")), "Ref. " + c["ref"], price_txt(c)]
    desc = short(c["en"] + ". " + ". ".join(b for b in bits if b) + ".", 300)
    kn = (c.get("knots") or "").split(" · ")
    rows = [("Size", ft_of(c.get("size")) or c.get("size") or "On request", c.get("size") if ft_of(c.get("size")) else ""), ("Type", c.get("type"), ""), ("Colours", c.get("colors"), ""),
            ("Design", c.get("design"), ""), ("Designer", c.get("designer"), ""), ("Weaver", c.get("weaver"), ""),
            ("Knots", kn[0], " · ".join(kn[1:])), ("Materials", c.get("material"), ""), ("Pile", c.get("pile"), ""),
            ("Warp", c.get("warp"), ""), ("Origin", c.get("origin"), ""), ("Period", age_label(c.get("age")), ""),
            ("Condition", c.get("notes"), ""), ("Reference", c.get("ref"), "")]
    val = lambda l, v: weaver_links(c) if l == "Weaver" else e(v)
    specs = "".join("<dt>%s</dt><dd>%s%s</dd>" % (l, val(l, v), "<small>%s</small>" % e(s2) if s2 else "") for l, v, s2 in rows if v)
    ms = masters_of(c)
    mst = " and ".join([m[:-len(" Seirafian")] for m in ms[:-1]] + ms[-1:])
    same = []
    for m in masters_of(c):
        same += [x for x in MASTERS[m] if x["id"] != c["id"] and x not in same]
    mod = is_mod(c)
    pool = MOD if mod else CP
    rel = (same + [x for x in pool if x["id"] != c["id"] and x not in same and x.get("shop") == c.get("shop") and shop_of(c) != "Isfahan"])[:3]
    more = rel or [x for x in pool if x["id"] != c["id"] and x.get("cat") == c.get("cat")][:3]
    msg = 'Hello, I\'m interested in "%s" (Ref. %s) from the Nikouie premium collection. Could you send availability and pricing?' % (c["en"], c["ref"])
    story = "".join("<p>%s</p>" % e(p) for p in c.get("story") or [])
    gal = [g["v"] for g in (c.get("gal") or [])[1:]] or [d for d in (c.get("details") or []) if d]
    details = ""
    if gal:
        details = '<div class="details"><div class="head" style="margin:0"><span class="cap muted">Up close</span><h2>Details</h2></div><div class="dgrid">%s</div></div>' % "".join(
            '<a class="dslot has" href="/#carpet-%s" title="Open the photo gallery"><img src="/%s" alt="%s, detail %d" loading="lazy"></a>' % (c["id"], g, e(c["en"]), k + 1) for k, g in enumerate(gal[:4]))
    wh = "" if c.get("gal") else ' width="%s" height="%s"' % (c.get("w"), c.get("h"))
    cat = {"Rugs": "Rug", "Carpets": "Carpet", "Square": "Square carpet"}.get(c.get("cat"), "Pictorial")
    props = [{"@type": "PropertyValue", "name": l, "value": v + ((" · " + s2) if s2 else "")} for l, v, s2 in rows
             if v and l in ("Size", "Design", "Designer", "Weaver", "Knots", "Pile", "Warp", "Origin", "Period", "Colours")]
    prod = {"@type": "Product", "@id": SITE + c["_url"] + "#product", "name": c["en"], "url": SITE + c["_url"],
            "image": [SITE + pic(c, "view")], "description": short(" ".join(c.get("story") or []) or desc, 600),
            "sku": c["ref"], "category": "Hand-knotted Persian carpets", "brand": {"@type": "Brand", "name": BRAND},
            "additionalProperty": props}
    if c.get("nq"):
        prod["alternateName"] = c["nq"]
    if c.get("material"):
        prod["material"] = c["material"]
    if c.get("size"):
        prod["size"] = ft_both(c["size"])
    if price_num(c) and not is_sold(c):
        prod["offers"] = {"@type": "Offer", "price": price_num(c), "priceCurrency": "USD", "url": SITE + c["_url"],
                          "availability": "https://schema.org/InStock", "seller": {"@id": SITE + "/#org"}}
    body = f"""<div class="in">
    <div class="crumb"><a href="/">Home</a> / <a href="/{P_KILIMS if mod else P_CARPETS}/">{'Modern Rugs &amp; Others' if mod else 'Isfahan Carpets'}</a> / {e(c['en'])}</div>
    <div class="piece">
      <div class="stage"><a href="/#carpet-{c['id']}" style="display:contents" title="Open the photo gallery"><img src="{pic(c, 'view')}" alt="{e(c['en'])}, hand-knotted {e(kw)}, full view"{wh}></a></div>
      <div class="info">
        <div style="display:grid;gap:10px"><span class="cap muted">{e("Modern" if is_mod(c) else shop_of(c))} · {cat}</span>
          <h1 class="name" style="font-size:clamp(2.2rem,3.6vw,3.2rem)">{e(c['en'])}</h1>{nq(c, True)}
          <div class="ref"><span>{size_html(c)}</span></div></div>
        <div class="price"><span class="cap">{'Sold' if is_sold(c) else 'Price' if price_num(c) else 'Price on request'}</span>{'<div class="amount">' + price_txt(c) + '</div>' if price_num(c) and not is_sold(c) else ''}
          {inquire(msg, 'Inquiry: %s (Ref. %s)' % (c['en'], c['ref']))}
          <div class="row"><a class="btn ghost" href="/#carpet-{c['id']}">Inspect full resolution</a></div></div>
        <dl class="specs">{specs}</dl>
      </div>
    </div>
    {weaver_box(c)}
    {'<div class="story"><div style="display:grid;gap:12px;align-content:start"><span class="cap muted">The story</span><h2 class="name">' + e(c['en']) + '</h2>' + (('<span class="nq" lang="fa" style="font-size:1.4rem;text-align:right">' + e(c['nq']) + '</span>') if c.get('nq') else '') + (('<em style="font:italic 400 1.15rem \'Cormorant Garamond\',Georgia,serif;color:var(--muted)">' + e(c['mean']) + '</em>') if c.get('mean') else '') + '</div><div class="text">' + story + '</div></div>' if story else ''}
    {details}
  </div>
  <section><div class="in"><div class="head split"><div style="display:grid;gap:12px"><span class="cap muted">{('Same master' if same else 'Same workshop') if rel else 'You may also like'}</span><h2>{('More by ' + e(mst) if same else 'More from ' + e(c['shop'])) if rel else 'More pieces'}</h2></div><a class="link" href="{m_url(ms[0]) if len(ms) == 1 else '/%s/' % P_SEI if ms else '/' + (P_KILIMS if mod else P_CARPETS) + '/'}">{'All pieces by ' + e(mst) if len(ms) == 1 else 'All Seirafian carpets' if ms else ('All modern rugs' if mod else 'All Isfahan carpets')}</a></div>
    <div class="grid">{''.join(card(x) for x in more)}</div></div></section>"""
    page(c["_url"], title, short(desc, 160), body, "kilims" if mod else "carpets", pic(c, "view"),
         [prod, crumbs_ld([("Home", "/"), ("Modern Rugs & Others", "/%s/" % P_KILIMS) if mod else ("Isfahan Carpets", "/%s/" % P_CARPETS), (c["en"], c["_url"])])], "product")


def item_page(n):
    kil = n["kind"] == "Kilim"
    word = "kilim" if kil else "hand-knotted rug"
    title = short("%s: Persian %s%s | %s" % (n["en"], "Kilim" if kil else "Rug", (", " + n["desc"]) if n.get("desc") else "", BRAND), 70)
    desc = short("%s. Persian %s%s. Ref. %s. Size and price on request from %s." % (
        n["en"], "flat-woven kilim" if kil else "hand-knotted rug", (": " + n["desc"].lower()) if n.get("desc") else "", n["ref"], BRAND), 160)
    msg = "Hello, I'm interested in the %s Ref. %s from the Nikouie collection. Could you send the size, origin and price?" % ("kilim" if kil else "rug", n["ref"])
    extra = "".join("<dt>%s</dt><dd>%s</dd>" % (l, e(n[k])) for l, k in (("Pile", "pile"), ("Warp", "warp"), ("Origin", "origin")) if n.get(k))
    more = [x for x in N if x["kind"] == n["kind"] and x["id"] != n["id"]][:3]
    story = "".join("<p>%s</p>" % e(p) for p in n.get("story") or [])
    prod = {"@type": "Product", "@id": SITE + n["_url"] + "#product", "name": n["en"], "url": SITE + n["_url"],
            "image": [SITE + pic(n, "view")], "description": short(" ".join(n.get("story") or []) or desc, 600), "sku": n["ref"],
            "category": "Persian kilims" if kil else "Hand-knotted Persian rugs", "brand": {"@type": "Brand", "name": BRAND}}
    if n.get("nq"):
        prod["alternateName"] = n["nq"]
    body = f"""<div class="in">
    <div class="crumb"><a href="/">Home</a> / <a href="/{P_KILIMS}/">Modern Rugs &amp; Others</a> / {e(n['en'])}</div>
    <div class="piece">
      <div class="stage"><img src="{pic(n, 'view')}" alt="{e(n['en'])}, Persian {word}, full view" width="{n.get('w')}" height="{n.get('h')}"></div>
      <div class="info">
        <div style="display:grid;gap:10px"><span class="cap muted">{'Kilim · flatweave' if kil else 'Rug · hand-knotted'}</span>
          <h1 class="name" style="font-size:clamp(2.2rem,3.6vw,3.2rem)">{e(n['en'])}</h1>{nq(n, True)}</div>
        <div class="price"><span class="cap">{'Sold' if is_sold(n) else 'Details and price on request'}</span>
          {inquire(msg, 'Inquiry: %s Ref. %s' % ('Kilim' if kil else 'Rug', n['ref']))}
          <div class="row"><a class="btn ghost" href="/#item-{n['id']}">Inspect full resolution</a></div></div>
        <dl class="specs"><dt>Type</dt><dd>{'Kilim (flat-woven)' if kil else 'Rug (hand-knotted)'}</dd><dt>Size</dt><dd>On request</dd>{extra}<dt>Reference</dt><dd>{e(n['ref'])}</dd></dl>
      </div></div>
    {'<div class="story"><div style="display:grid;gap:12px;align-content:start"><span class="cap muted">About this piece</span><h2 class="name">' + e(n['en']) + '</h2>' + (('<em style="font:italic 400 1.15rem \'Cormorant Garamond\',Georgia,serif;color:var(--muted)">' + e(n['mean']) + '</em>') if n.get('mean') else '') + '</div><div class="text">' + story + '</div></div>' if story else ''}
  </div>
  <section><div class="in"><div class="head split"><div style="display:grid;gap:12px"><span class="cap muted">{'Kilims' if kil else 'Rugs'}</span><h2>More from the collection</h2></div><a class="link" href="/{P_KILIMS}/">All kilims &amp; rugs</a></div>
    <div class="grid">{''.join(ncard(x) for x in more)}</div></div></section>"""
    page(n["_url"], title, desc, body, "kilims", pic(n, "view"),
         [prod, crumbs_ld([("Home", "/"), ("Modern Rugs & Others", "/%s/" % P_KILIMS), (n["en"], n["_url"])])], "product")


def list_ld(name, path, items):
    return {"@type": "CollectionPage", "name": name, "url": SITE + path, "isPartOf": {"@id": SITE + "/#website"},
            "about": {"@id": SITE + "/#org"},
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": [
                {"@type": "ListItem", "position": k + 1, "url": SITE + x["_url"], "name": x["en"]} for k, x in enumerate(items)]}}


# ---------- facts used in the copy, all counted from the data ----------
shops = {}
for c in C:
    if shop_of(c) != "Isfahan":
        shops[c["shop"]] = shops.get(c["shop"], 0) + 1
top_shops = [s for s, _ in sorted(shops.items(), key=lambda kv: -kv[1])]
kd_max = max((c.get("kd") or 0) for c in C)
finest = next(c for c in C if (c.get("kd") or 0) == kd_max)
finest_txt = (finest.get("knots") or "").split(" · ")[0].replace(" knots per cm²", "")
n_kil = sum(1 for n in N if n["kind"] == "Kilim")

# other spellings people search for; shown once per Seirafian page, never as separate pages
SEI_ALT = ["Seyrafian", "Serafian", "Sairafian"]
SEI_FA = "صیرفیان"
SEI_Q = ("Is it Seirafian, Seyrafian or Serafian?",
         "They are the same family. The name is Persian (%s) and has no fixed spelling in Latin letters, so dealers and auction houses write it as Seirafian, %s. "
         "The signature on the carpet itself is woven, usually in Persian script, so the spelling used in a listing says nothing about whether a piece is genuine. Look at the woven signature." % (
             SEI_FA, ", ".join(SEI_ALT[:-1]) + " or " + SEI_ALT[-1]))

FAQ = [
    ("What is an Isfahan carpet?",
     "An Isfahan carpet is a hand-knotted Persian carpet woven in Isfahan, in central Iran. The city is known for some of the finest drawing and highest knot counts in Persian weaving. A classic Isfahan design is a central medallion (toranj) with four matching corner pieces (lachak) on a field of curving vines and palmettes, framed by a wide main border. The pile is usually fine kork wool, often with silk, and the finest pieces are knotted onto a silk warp."),
    ("How can you tell a genuine hand-knotted Isfahan carpet?",
     "Turn it over and look at the back: you can count individual knots, and the design is as clear on the back as on the front. The fringe is not sewn on. It is the warp threads themselves coming out of each end. Many signed pieces carry a small woven cartouche in the border with the name of the workshop and sometimes the designer. The border vine should also turn each corner cleanly, which is one of the hardest things for a weaver to get right."),
    ("What knot density does an Isfahan carpet have?",
     "Knot density is counted on the back of the carpet, along one centimetre and then across. 8 × 8 knots per cm² (about 64 per cm², roughly 410 per square inch) is already fine work. The best Isfahan pieces reach 11 × 11 (about 121 per cm², about 780 per square inch) and beyond. The finest piece in the Nikouie collection is %s knots per cm²." % finest_txt),
    ("Which Isfahan workshops and designers are the most sought after?",
     "Signed pieces from the Seirafian family, the late master Hassan Dardashti, Haghighi, Mahdiee and Shahabpour are among the names collectors look for, along with drawings by designers such as Ahmad Archang, Mosavar-ol-Molk and Mirza Agha Emami. Every premium piece on this site is listed with its weaver, designer and knot count where they are recorded."),
    ("What makes a Persian carpet a luxury piece?",
     "Four things: the fineness of the knotting, the materials (silk pile, silk warp or fine kork wool), the quality of the drawing, and who made it. A signed carpet from a known master workshop, with a high knot count and silk in the pile or the foundation, sits at the top of the range. Age and condition matter too: the Nikouie collection runs from contemporary pieces to antiques from the early 1900s."),
    ("How much does an Isfahan carpet cost?",
     "It depends on size, knot count, materials, the workshop's signature, age and condition, so there is no single price. Where a price is shown on this site it is in US dollars. For the other pieces, send the reference number on WhatsApp (%s) or by email and we reply with availability and a price." % PHONE),
    ("Where is Nikouie Fine Rugs based, and do you ship internationally?",
     "The house is in Isfahan, Iran, with a contact in Toronto, Canada. The family has traded carpets in Isfahan since the 1940s and is now in its third generation. Carpets are supplied to Canada and abroad, with ordering over WhatsApp and shipping worldwide."),
    ("Who can buy from Nikouie Fine Rugs?",
     "Rug retailers, importers and interior designers can ask for trade availability and pricing. Private buyers can enquire about any piece directly on WhatsApp or by email."),
    SEI_Q,
    ("What is the difference between a carpet, a rug and a kilim?",
     "In the Persian trade a ghali is a room-size knotted carpet and a ghalicheh is a smaller knotted rug. Both have a pile made of knots tied onto the warp. A kilim is flat-woven, with no pile at all, which makes it thinner and lighter."),
]


def faq_html():
    return '<div class="faq">%s</div>' % "".join("<div><h3>%s</h3><p>%s</p></div>" % (e(q), e(a)) for q, a in FAQ)


def faq_ld():
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]}


def build():
    # premium listing
    for c in C:
        piece_page(c)
    for n in N:
        item_page(n)
    seirafian_pages()
    people_pages()
    shop_line = ", ".join(top_shops[:5])
    body = f"""<div class="in seo-top"><div class="head" style="margin:0"><span class="cap muted">The premium collection</span><h1>Isfahan carpets</h1>
    <p class="lede">{len(CP)} hand-knotted carpets and rugs from Isfahan's master workshops, each photographed and listed with its weaver, designer, size and knot count. Signed pieces from {e(shop_line)} and others, from contemporary work to antiques from the early 1900s.</p>
    <p class="muted" style="max-width:66ch">Prices are in US dollars; where none is shown, open the piece and send us its reference number on WhatsApp. To filter by workshop, colour or size, use the <a href="/#carpets">interactive collection</a>. New to Isfahan weaving? Read the <a href="/{P_GUIDE}/">Isfahan carpet guide</a>.</p></div></div>
  <section style="padding-top:clamp(28px,4vw,48px)"><div class="in"><div class="grid">{''.join(card(c, k > 5) for k, c in enumerate(CP))}</div></div></section>
  {band()}"""
    page("/%s/" % P_CARPETS, "Isfahan Carpets: %d Signed, Hand-Knotted Pieces | %s" % (len(CP), BRAND),
         short("%d hand-knotted Isfahan carpets from the city's master workshops: %s. Silk, kork wool and pictorial pieces with weaver, size and knot count. Prices on request." % (len(CP), ", ".join(top_shops[:3])), 160),
         body, "carpets", lds=[list_ld("Isfahan carpets", "/%s/" % P_CARPETS, CP), crumbs_ld([("Home", "/"), ("Isfahan Carpets", "/%s/" % P_CARPETS)])])

    body = f"""<div class="in seo-top"><div class="head" style="margin:0"><span class="cap muted">Silk, pictorial and the finest knotting</span><h1>Luxury Persian carpets</h1>
    <p class="lede">The top of the collection: {len(LUX)} Isfahan pieces woven with silk, knotted as finely as {e(finest_txt)} per cm², or made as pictorial tableaux. Each is signed work from a named workshop, photographed as it is.</p>
    <p class="muted" style="max-width:66ch">What puts a Persian carpet in this group is the knotting, the materials, the drawing and the hand that made it. The <a href="/{P_GUIDE}/">guide</a> explains how to read each of them. See <a href="/{P_CARPETS}/">all {len(C)} Isfahan carpets</a>, or ask for a price on WhatsApp with the reference number.</p></div></div>
  <section style="padding-top:clamp(28px,4vw,48px)"><div class="in"><div class="grid">{''.join(card(c, k > 5) for k, c in enumerate(LUX))}</div></div></section>
  {band()}"""
    page("/%s/" % P_LUX, "Luxury Persian Carpets: Silk & Signed Isfahan Pieces | %s" % BRAND,
         short("%d luxury Persian carpets from Isfahan: silk and silk-and-wool pieces, pictorial tableaux and the finest knot counts, signed by master workshops. Prices on request." % len(LUX), 160),
         body, "carpets", lds=[list_ld("Luxury Persian carpets", "/%s/" % P_LUX, LUX), crumbs_ld([("Home", "/"), ("Luxury Persian Carpets", "/%s/" % P_LUX)])])

    body = f"""<div class="in seo-top"><div class="head" style="margin:0"><span class="cap muted">The collection</span><h1>Modern rugs &amp; others</h1>
    <p class="lede">{str(len(MOD)) + ' modern hand-knotted rugs, ' if MOD else ''}{len(N) - n_kil} traditional hand-knotted rugs and {n_kil} flat-woven kilims, kept apart from the premium Isfahan pieces.</p>
    <p class="muted" style="max-width:66ch">Where no size or price is shown, send us the reference number. Looking for signed Isfahan work? See the <a href="/{P_CARPETS}/">Isfahan carpets</a>.</p></div></div>
  <section style="padding-top:clamp(28px,4vw,48px)"><div class="in"><div class="grid">{''.join(card(c, k > 5) for k, c in enumerate(MOD))}{''.join(ncard(n, k + len(MOD) > 5) for k, n in enumerate(N))}</div></div></section>
  {band()}"""
    page("/%s/" % P_KILIMS, "Persian Kilims & Hand-Knotted Rugs | %s" % BRAND,
         short("%d Persian kilims and hand-knotted rugs: flat-woven kilims and knotted rugs for everyday floors. Size and price on request from %s." % (len(N), BRAND), 160),
         body, "kilims", lds=[list_ld("Modern rugs, Persian rugs and kilims", "/%s/" % P_KILIMS, MOD + N), crumbs_ld([("Home", "/"), ("Modern Rugs & Others", "/%s/" % P_KILIMS)])])

    # guide (anatomy text comes from the site's own "The Rug" page)
    parts = re.findall(r'\{id:"\w+",bb:.*?en:"(.*?)",fa:.*?\n\s*txt:"(.*?)",\n', src, re.S)
    eg = [c for c in C if c.get("gal")][:3] or C[:3]
    body = f"""<div class="in seo-top guide">
    <div><div class="head"><span class="cap muted">A short guide</span><h1>Isfahan carpets: how to read one</h1></div>
      <div class="prose"><p class="lede">{e(FAQ[0][1])}</p>
      <p>This guide is written by {BRAND}, a family that has traded carpets in Isfahan since the 1940s. It covers the parts of a Persian carpet, how knot density is counted, the materials, and the workshops whose signatures collectors look for.</p></div></div>
    <div><h2>The anatomy of a Persian carpet</h2>
      <ul class="parts">{''.join('<li><h3>%s</h3><p>%s</p></li>' % (e(a), e(t)) for a, t in parts)}</ul>
      <p style="margin-top:22px"><a class="link" href="/#anatomy">Open the interactive diagram</a></p></div>
    <div><h2>Knots, materials and signatures</h2>
      <div class="anat-note" style="margin-top:0">
        <div><h4>Knots per cm²</h4><p>Count the knots along one centimetre of the back, then across. 8 × 8 is fine work; the best Isfahan pieces reach 11 × 11 and beyond.</p></div>
        <div><h4>Warp &amp; pile</h4><p>The warp is the hidden thread the knots are tied onto, silk in the finest pieces. The pile is what you touch: kork wool, or silk.</p></div>
        <div><h4>The signature</h4><p>Look for a small woven cartouche in the border: the name of the workshop, sometimes the designer. On this site it is listed with every piece.</p></div>
      </div></div>
    <div><h2>Questions people ask about Isfahan carpets</h2>{faq_html()}</div>
  </div>
  <section><div class="in"><div class="head split"><div style="display:grid;gap:12px"><span class="cap muted">Now look closely</span><h2>See it on the real carpets</h2></div><a class="link" href="/{P_CARPETS}/">All Isfahan carpets</a></div>
    <div class="grid">{''.join(card(c) for c in eg)}</div></div></section>
  {band()}"""
    art = {"@type": "Article", "headline": "Isfahan carpets: how to read one", "url": SITE + "/%s/" % P_GUIDE,
           "author": {"@id": SITE + "/#org"}, "publisher": {"@id": SITE + "/#org"}, "image": SITE + "/img/rug-full.webp",
           "about": ["Isfahan carpet", "Persian carpet"], "inLanguage": "en"}
    page("/%s/" % P_GUIDE, "Isfahan Carpet Guide: Knots, Materials, Workshops | %s" % BRAND,
         "What an Isfahan carpet is, how to tell a genuine one, how knot density is counted, and which workshops matter. From a family trading in Isfahan since the 1940s.",
         body, "guide", "/img/rug-full.webp", [art, faq_ld(), crumbs_ld([("Home", "/"), ("Isfahan Carpet Guide", "/%s/" % P_GUIDE)])], "article")

    body = f"""<div class="in pagehead seo-top"><div class="two">
    <div class="head" style="margin:0"><span class="cap muted">Heritage &amp; History</span><h1>Three generations in the Isfahan carpet trade</h1></div>
    <div class="prose"><p class="lede">Our family has traded carpets in Isfahan for 80 years. The business is now in its third generation, and it still works the way it always has: we know the workshops personally, and we know what separates a good carpet from a great one.</p>
    <p>Nearly everything we supply comes from Isfahan, a city known for some of the finest drawing and highest knot counts in Persian weaving. The pieces in this collection carry the names of the weavers and designers who made them: the Seirafian family, the late master Hassan Dardashti, Haghighi, Mahdiee and Shahabpour among them, with drawings by Ahmad Archang, Mosavar-ol-Molk and Mirza Agha Emami.</p>
    <p class="textlinks"><a class="link" href="/{P_GUIDE}/">Isfahan carpet guide</a></p></div></div></div>
  <section style="padding-block:clamp(28px,4vw,56px)"><div class="in"><div class="famrow">
    <figure class="famfig"><img src="/img/family-reza-mohammad.webp" alt="Reza Nikouie and his son Mohammad Nikouie standing among Isfahan carpets at an exhibition stand" width="1800" height="1270" loading="lazy"></figure>
    <figure class="famfig"><img src="/img/family-reza-mohammad-2.webp" alt="Reza Nikouie and Mohammad Nikouie in front of a hanging Isfahan carpet" width="1800" height="1741" loading="lazy"></figure>
    <p class="famcap">The first and second generations: Reza Nikouie (left) with his son Mohammad Nikouie, among the family's Isfahan carpets.</p>
  </div></div></section>
  <section style="padding-block:0 clamp(28px,4vw,56px)"><div class="in"><div class="fam famw">
    <div class="prose"><div class="head" style="margin:0"><span class="cap muted">Today</span><h2>The third generation</h2></div>
      <p>Today Mohammad Nikouie leads the house alongside his sons, Shayan and Nima, the third generation of the family in the trade.</p>
      <p>Mohammad runs the business from Tehran. Shayan and Nima run it from Toronto, Canada.</p>
      <p>Our range runs from entry-level hand-knotted carpets to wool-and-silk and full-silk collector pieces, including pictorial silks. Today we supply rug retailers in Canada and abroad, with ordering over WhatsApp and shipping worldwide.</p></div>
    <div class="pics">
      <figure class="famfig" style="grid-column:1/-1"><img src="/img/family-mohammad-portrait.webp" alt="Mohammad Nikouie seated in front of hanging Persian carpets" width="540" height="360" loading="lazy"><figcaption>Mohammad Nikouie, who leads the house today.</figcaption></figure>
      <figure class="famfig"><img src="/img/family-mohammad-shayan.webp" alt="Mohammad Nikouie and his son Shayan Nikouie seated in front of a hanging Isfahan medallion carpet" width="960" height="1280" loading="lazy"><figcaption>Mohammad Nikouie (right) with his son Shayan.</figcaption></figure>
      <figure class="famfig"><img src="/img/family-mohammad-nima-2.webp" alt="Mohammad Nikouie and his son Nima Nikouie with a cypress-tree Isfahan carpet" width="1000" height="1333" loading="lazy"><figcaption>Mohammad Nikouie (left) with his son Nima.</figcaption></figure>
    </div>
  </div></div></section>
  <section style="padding-block:clamp(28px,4vw,56px)"><div class="in"><div class="famw head" style="margin-bottom:clamp(20px,3vw,32px)"><span class="cap muted">The workshops</span><h2>With the masters</h2>
    <p style="max-width:62ch">The house buys in person, from weavers it has known for decades. These photographs show Mohammad Nikouie with some of them. Each one opens that master's page.</p></div>
  <div class="pgal">
    {pfig({"src": "img/archive-seirafian-exhibition.webp", "alt": "Mohammad Nikouie with members of the Seirafian family at a carpet exhibition", "caption": "With the Seirafian family at a carpet exhibition. From the right: Mojtaba, Mehdi and Hassan Seirafian, Mohammad Nikouie, Haj Mohammad Seirafian, Haj Sadegh Seirafian and his son Mahmoud."}, "/%s/" % P_SEI)}
    {pfig(MASTER_TXT["hassan-seirafian"] | {"src": MASTER_TXT["hassan-seirafian"]["photo"]}, m_url("Hassan Seirafian")) if (MASTER_TXT.get("hassan-seirafian") or {}).get("photo") else ""}
    {pfig(photo2(MASTER_TXT["hassan-seirafian"]), m_url("Hassan Seirafian")) if (MASTER_TXT.get("hassan-seirafian") or {}).get("photo2") else ""}
    {pfig(MASTER_TXT["mohammad-seirafian"] | {"src": MASTER_TXT["mohammad-seirafian"]["photo"]}, m_url("Mohammad Seirafian")) if (MASTER_TXT.get("mohammad-seirafian") or {}).get("photo") else ""}
    {"".join(pfig(PEOPLE[s]["photos"][0], "/%s/%s/" % (P_MAS, s)) for s in ("hekmatnejad", "mahdiee", "shahabpour", "haghighi") if s in PEOPLE)}
    {pfig(PEOPLE["mahdiee"]["photos"][1], "/%s/mahdiee/" % P_MAS) if "mahdiee" in PEOPLE else ""}
  </div></div></section>
  <section style="padding-block:clamp(28px,4vw,56px) clamp(40px,6vw,80px)"><div class="in"><div class="famw head" style="margin-bottom:clamp(20px,3vw,32px)"><span class="cap muted">History</span><h2>From the archive</h2>
    <p style="max-width:62ch">The designers and weavers who shaped the Isfahan carpet in the twentieth century. Their drawings and signatures are on pieces in our collection.</p></div>
  <div class="pgal">
    {pfig({"src": "img/archive-seirafian-family.webp", "alt": "Haj Reza Seirafian seated among his seven sons", "caption": "Haj Reza Seirafian (seated) with his seven sons. From the right: Hassan, Ali, Ahmad, Mohammad Ali, Mohammad, Sadegh and Hossein."}, "/%s/" % P_SEI)}
    {"".join(pfig(ph, "/%s/%s/" % (P_MAS, s)) for s, i in (("mosavar-ol-molk", 0), ("mosavar-ol-molk", 1), ("hekmatnejad", 1), ("mirza-agha-emami", 0)) if s in PEOPLE for ph in [PEOPLE[s]["photos"][i]])}
  </div>
  <p class="textlinks famw" style="margin-top:clamp(24px,3vw,36px)"><a class="link" href="/{P_SEI}/">The Seirafian family</a></p></div></section>"""
    page("/heritage/", "Heritage & History: Three Generations of Isfahan Carpet Traders | %s" % BRAND,
         "Nikouie Fine Rugs is a family carpet house from Isfahan, trading since the 1940s and now in its third generation, working directly with the city's master workshops.",
         body, "heritage", lds=[{"@type": "AboutPage", "name": "Heritage & History", "url": SITE + "/heritage/", "about": {"@id": SITE + "/#org"}},
                                crumbs_ld([("Home", "/"), ("Heritage & History", "/heritage/")])])

    body = f"""<div class="in pagehead seo-top"><div class="two">
    <div style="display:grid;gap:22px"><div class="head" style="margin:0"><span class="cap muted">Trade</span><h1>Wholesale Persian carpets for retailers and designers</h1></div>
      <p class="lede">We supply hand-knotted Persian carpets, nearly all from Isfahan, to rug retailers and interior designers.</p>
      <div style="display:flex;gap:12px;flex-wrap:wrap"><a class="btn" href="{wa('Hello, I run a store / design practice and would like trade availability and pricing.')}" target="_blank" rel="noopener">WhatsApp us</a><a class="btn ghost" href="/#trade">Trade enquiry form</a></div>
      <p class="muted">Canada: <a href="tel:+{WA}">{PHONE}</a> (phone and WhatsApp) · Iran: <a href="tel:+{TEL_IR}">{PHONE_IR}</a> · <a href="mailto:{EMAIL}">{EMAIL}</a></p></div>
    <div class="points" style="grid-template-columns:minmax(0,1fr);border-top:0;padding-top:0">
        <div><h3>Direct from Isfahan</h3><p class="muted">Sourced from the city's master workshops, with weaver, designer and knot count recorded for each piece.</p></div>
        <div><h3>The whole floor</h3><p class="muted">From entry-level hand-knotted to wool-and-silk, full-silk and pictorial pieces, plus a modern line and kilims.</p></div>
        <div><h3>Simple ordering</h3><p class="muted">See available pieces and order over WhatsApp. We ship worldwide.</p></div></div>
  </div></div>
  <section style="border-block:1px solid var(--line);padding-block:clamp(40px,5vw,72px);margin-top:clamp(36px,5vw,64px)"><div class="in"><div class="cat"><a class="catcover" href="/catalogue/nikouie-fine-rugs-catalogue-one.pdf" target="_blank" rel="noopener"><img src="/img/catalogue-one-cover.webp" alt="Cover of the Nikouie Fine Rugs catalogue, Catalogue One" width="640" height="828" loading="lazy"></a><div style="display:grid;gap:18px;justify-items:start"><span class="cap muted">Catalogue One</span><h2>The catalogue</h2><p class="lede muted" style="max-width:46ch">A first selection from the house: 46 Premium Carpets of Isfahan and five Modern pieces, each with its size, design, weaver and knot count.</p><a class="btn" href="/catalogue/nikouie-fine-rugs-catalogue-one.pdf" target="_blank" rel="noopener">View the catalogue</a><span class="muted" style="font-size:.8rem;letter-spacing:.08em">PDF · 46 pages · 17 MB</span></div></div></div></section>
  <section><div class="in"><div class="head split"><div style="display:grid;gap:12px"><span class="cap muted">What we supply</span><h2>From the premium collection</h2></div><a class="link" href="/{P_CARPETS}/">All {len(CP)} Isfahan carpets</a></div>
    <div class="grid">{''.join(card(c) for c in CP[:3])}</div></div></section>"""
    page("/trade/", "Wholesale Persian & Isfahan Carpets for Retailers | %s" % BRAND,
         "Trade supply of hand-knotted Isfahan and Persian carpets for rug retailers, importers and interior designers. Direct from Isfahan's workshops, shipped worldwide.",
         body, "contact", lds=[crumbs_ld([("Home", "/"), ("Trade", "/trade/")])])


def knot_range(cs):
    ks = sorted({(c.get("knots") or "").split(" knots")[0].strip() for c in cs if c.get("knots")}, key=lambda k: float(re.sub(r"[^0-9.].*", "", k) or 0))
    if not ks:
        return ""
    return ks[0] if len(ks) == 1 else "%s to %s" % (ks[0], ks[-1])


def names(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def photo2(txt):
    """Optional second photograph of a Seirafian master (data/masters.json: photo2, caption2, alt2)."""
    return {"src": txt["photo2"], "caption": txt.get("caption2") or "", "alt": txt.get("alt2") or txt.get("caption2") or ""}


def figure(txt):
    try:
        from PIL import Image
        w, h = Image.open(os.path.join(ROOT, txt["photo"])).size
        wh = ' width="%d" height="%d"' % (w, h)
    except Exception:
        wh = ""
    return '<figure class="famfig"><img src="/%s" alt="%s"%s loading="lazy"><figcaption>%s</figcaption></figure>' % (
        txt["photo"], e(txt.get("caption") or ""), wh, e(txt.get("caption") or ""))


try:
    PEOPLE = json.load(open(os.path.join(ROOT, "data", "people.json"), encoding="utf-8"))
except Exception:
    PEOPLE = {}
PEOPLE = {k: v for k, v in PEOPLE.items() if not k.startswith("_")}
P_MAS = "masters"


def pfig(ph, link=""):
    try:
        from PIL import Image
        w, h = Image.open(os.path.join(ROOT, ph["src"])).size
        wh = ' width="%d" height="%d"' % (w, h)
    except Exception:
        wh = ""
    img = '<img src="/%s" alt="%s"%s loading="lazy">' % (ph["src"], e(ph.get("alt") or ph.get("caption") or ""), wh)
    if link:
        img = '<a href="%s">%s</a>' % (link, img)
    return '<figure class="famfig">%s<figcaption>%s</figcaption></figure>' % (img, e(ph.get("caption") or ""))


def pwide(ph):
    """True when a photo is clearly wider than tall. Reads the WebP header itself, so it works without Pillow."""
    try:
        import struct
        b = open(os.path.join(ROOT, ph["src"]), "rb").read(32)
        kind = b[12:16]
        if kind == b"VP8X":
            w, h = 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
        elif kind == b"VP8L":
            n = struct.unpack("<I", b[21:25])[0]
            w, h = 1 + (n & 0x3FFF), 1 + ((n >> 14) & 0x3FFF)
        elif kind == b"VP8 ":
            w, h = struct.unpack("<HH", b[26:30])
            w, h = w & 0x3FFF, h & 0x3FFF
        else:
            return True
        return w > h * 1.15
    except Exception:
        return True


def people_of(v):
    m = v.get("match") or {}
    return [c for c in C if c.get(m.get("field", "shop")) in (m.get("values") or [])]


def people_pages():
    cards = ""
    for slug, v in PEOPLE.items():
        cs = people_of(v)
        name, n = v["name"], len(cs)
        url = "/%s/%s/" % (P_MAS, slug)
        made = "drawn by" if (v.get("match") or {}).get("field") == "designer" else "by"
        lede = ("%d hand-knotted Isfahan %s in the Nikouie collection %s %s." % (n, "piece" if n == 1 else "pieces", made, name)) if n else ""
        others = "".join('<a class="link" href="/%s/%s/">%s</a>' % (P_MAS, s, e(o["name"])) for s, o in PEOPLE.items() if s != slug)
        others += '<a class="link" href="/%s/">Seirafian family</a>' % P_SEI
        phs = v.get("photos") or []
        pics = "".join(pfig(ph) if pwide(ph) else pfig(ph).replace('class="famfig"', 'class="famfig tall"', 1) for ph in phs)
        # photos sit to the right of the text; two upright photos share a row, wide ones stack
        duo = len(phs) == 2 and not any(pwide(ph) for ph in phs)
        text = f"""<div class="head" style="margin:0"><span class="cap muted">{e(v.get('role') or 'Isfahan')}</span><h1>{e(name)}</h1>
    {'<p class="lede">' + e(lede) + '</p>' if lede else ''}
    {'<p style="max-width:66ch">' + e(v['bio']) + '</p>' if v.get('bio') else ''}
    {'<div style="max-width:66ch;display:grid;gap:8px"><span class="cap muted">From the Nikouie family</span><p>' + e(v['note']) + '</p></div>' if v.get('note') else ''}</div>"""
        if pics:
            text = '<div class="mtop">%s<div class="mpics%s">%s</div></div>' % (text, " duo" if duo else "", pics)
        body = f"""<div class="in seo-top"><div class="crumb" style="padding-top:0"><a href="/">Home</a> / <a href="/{P_MAS}/">Masters</a> / {e(name)}</div>
    {text}</div>
  {'<section style="padding-top:clamp(40px,6vw,72px)"><div class="in"><div class="head"><span class="cap muted">In the collection</span><h2>Carpets ' + made + ' ' + e(name) + '</h2></div><div class="grid">' + ''.join(card(c, k > 5) for k, c in enumerate(cs)) + '</div></div></section>' if cs else ''}
  <section><div class="in"><div class="head"><span class="cap muted">Isfahan</span><h2>Other masters</h2></div><p class="textlinks">{others}</p></div></section>
  {band()}"""
        person = {"@type": "Person", "name": name, "jobTitle": (v.get("role") or "").split(" · ")[0], "workLocation": {"@type": "Place", "name": "Isfahan, Iran"}}
        if v.get("bio"):
            person["description"] = v["bio"]
        lds = [crumbs_ld([("Home", "/"), ("Masters", "/%s/" % P_MAS), (name, url)])]
        if cs:
            ll = list_ld("Carpets %s %s" % (made, name), url, cs)
            ll["about"] = person
            lds.insert(0, ll)
        else:
            lds.insert(0, dict(person, **{"@context": "https://schema.org"}))
        page(url, "%s: Isfahan Carpets and Photographs | %s" % (name, BRAND),
             short((v.get("bio") or lede) + (" " + lede if v.get("bio") and lede else ""), 160), body, "workshops",
             ("/" + v["photos"][0]["src"]) if v.get("photos") else "/img/hero-studio.webp", lds)
        th = v["photos"][0] if v.get("photos") else None
        cards += f"""<a class="card" href="{url}">
    <div class="well">{'<img src="/%s" alt="%s" loading="lazy" style="object-fit:cover;width:100%%;height:100%%">' % (th['src'], e(th.get('alt') or name)) if th else ''}</div>
    <div class="meta"><span class="cap shop">{e((v.get('role') or '').split(' · ')[0])}</span><h3 class="name">{e(name)}</h3></div></a>"""
    cards += f"""<a class="card" href="/{P_SEI}/">
    <div class="well"><img src="/img/archive-seirafian-family.webp" alt="Haj Reza Seirafian with his seven sons" loading="lazy" style="object-fit:cover;width:100%;height:100%"></div>
    <div class="meta"><span class="cap shop">Master weavers</span><h3 class="name">The Seirafian family</h3></div></a>"""
    body = f"""<div class="in seo-top"><div class="head" style="margin:0"><span class="cap muted">Isfahan</span><h1>The masters</h1>
    <p class="lede">The weavers and designers behind the carpets in our collection, with photographs from the Nikouie family archive.</p>
    <p class="muted" style="max-width:66ch">Each page gathers what we know about one master, the family's photographs with him, and his pieces in the collection. See also our <a href="/heritage/">heritage and history</a>.</p></div></div>
  <section style="padding-top:clamp(28px,4vw,48px)"><div class="in"><div class="grid">{cards}</div></div></section>
  {band()}"""
    page("/%s/" % P_MAS, "Isfahan Carpet Masters: Weavers and Designers | %s" % BRAND,
         "The Isfahan weavers and designers behind the Nikouie collection: Seirafian, Hekmatnejad, Mahdiee, Shahabpour, Haghighi, Mosavar-ol-Molk and Mirza Agha Emami, with family photographs.",
         body, "workshops", lds=[crumbs_ld([("Home", "/"), ("Masters", "/%s/" % P_MAS)])])


def other_workshops():
    """The other Isfahan workshops in the premium collection, under the Seirafian family on the Seirafian & Other Workshops tab.
    A workshop with a master page links there; the rest open Premium Carpets filtered to that workshop (/#shop-<name>)."""
    page_of = {}
    for slug, v in PEOPLE.items():
        m = v.get("match") or {}
        if m.get("field", "shop") == "shop":
            for val in m.get("values") or []:
                page_of[val] = "/%s/%s/" % (P_MAS, slug)
    groups = {}
    for c in CP:
        sh = shop_of(c)
        if sh not in ("Seirafian", "Isfahan", "Unknown"):
            groups.setdefault(sh, []).append(c)
    rows = sorted(((sh, cs) for sh, cs in groups.items() if len(cs) >= 2), key=lambda kv: -len(kv[1]))
    if not rows:
        return ""
    from urllib.parse import quote
    cards = "".join(f"""<a class="card" href="{page_of.get(sh) or '/#shop-' + quote(sh)}">
    <div class="well"><img src="{pic(cs[0], 'list')}" alt="{e(sh)} workshop: {e(cs[0]['en'])}" loading="lazy"></div>
    <div class="meta"><span class="cap shop">{len(cs)} pieces</span><h3 class="name">{e(sh)}</h3></div></a>""" for sh, cs in rows)
    return f"""<section style="padding-top:clamp(40px,6vw,80px)" id="other-workshops"><div class="in"><div class="head"><span class="cap muted">Isfahan</span><h2>Other workshops</h2>
    <p class="muted" style="max-width:66ch">The other Isfahan workshops in the collection, with the number of pieces from each.</p></div><div class="grid">{cards}</div></div></section>"""


def seirafian_pages():
    for name, cs in MASTERS.items():
        n = len(cs)
        txt = MASTER_TXT.get(slugify(name)) or {}
        kr = knot_range(cs)
        des = {}
        for c in cs:
            d = c.get("designer")
            if d and d != "Unknown":
                des[d] = des.get(d, 0) + 1
        des = [d for d, _ in sorted(des.items(), key=lambda kv: -kv[1])]
        lede = "%d hand-knotted Isfahan %s in the Nikouie collection, woven by %s of the Seirafian family.%s%s" % (
            n, "piece" if n == 1 else "pieces", name + " (also written %s)" % name.replace("Seirafian", SEI_ALT[0]),
            (" Knotting: %s knots per cm²." % kr) if kr else "",
            (" %s by %s." % ("Drawings" if len(des) > 1 else "Drawing", names(des))) if des else "")
        others = "".join('<a class="link" href="%s">%s (%d)</a>' % (m_url(o), e(o), len(oc)) for o, oc in MASTERS.items() if o != name)
        body = f"""<div class="in seo-top"><div class="crumb" style="padding-top:0"><a href="/">Home</a> / <a href="/{P_SEI}/">Seirafian Carpets</a> / {e(name)}</div>
    <div class="{'mhead' if txt.get('photo') else ''}"><div class="head" style="margin:0"><span class="cap muted">Seirafian family · Isfahan</span><h1>{e(name)}</h1>
    <p class="lede">{e(lede)}</p>
    {'<p style="max-width:66ch">' + e(txt['bio']) + '</p>' if txt.get('bio') else ''}
    {'<div style="max-width:66ch;display:grid;gap:8px"><span class="cap muted">From the Nikouie family</span><p>' + e(txt['note']) + '</p></div>' if txt.get('note') else ''}
    <p class="muted" style="max-width:66ch">Each piece is listed with its size, design, knot count and period. Prices are on request: send us the reference number on WhatsApp.</p></div>
    {('<div style="display:grid;gap:22px">' + figure(txt) + pfig(photo2(txt)) + '</div>' if txt.get('photo2') else figure(txt)) if txt.get('photo') else ''}</div></div>
  <section style="padding-top:clamp(28px,4vw,48px)"><div class="in"><div class="grid">{''.join(card(c, k > 5) for k, c in enumerate(cs))}</div></div></section>
  <section><div class="in"><div class="head"><span class="cap muted">The family</span><h2>Other Seirafian masters</h2></div><p class="textlinks">{others}</p></div></section>
  {band()}"""
        person = {"@type": "Person", "name": name, "familyName": "Seirafian", "jobTitle": "Master carpet weaver",
                  "alternateName": [name.replace("Seirafian", a) for a in SEI_ALT],
                  "workLocation": {"@type": "Place", "name": "Isfahan, Iran"}}
        if txt.get("bio"):
            person["description"] = txt["bio"]
        ll = list_ld("Carpets by %s" % name, m_url(name), cs)
        ll["about"] = person
        page(m_url(name), "%s Carpets: %d Signed Isfahan %s | %s" % (name, n, "Piece" if n == 1 else "Pieces", BRAND),
             short("%d hand-knotted Isfahan %s by %s of the Seirafian family%s. Size, design and period for each piece. Prices on request." % (
                 n, "carpet" if n == 1 else "carpets", name, (", %s knots per cm²" % kr) if kr else ""), 160),
             body, "workshops", pic(cs[0], "view"),
             [ll, crumbs_ld([("Home", "/"), ("Seirafian Carpets", "/%s/" % P_SEI), (name, m_url(name))])])
    rest = [c for c in SEI if not masters_of(c)]
    mcards = "".join(f"""<a class="card" href="{m_url(name)}">
    <div class="well"><img src="{pic(cs[0], 'list')}" alt="{e(name)}: {e(cs[0]['en'])}" loading="lazy"></div>
    <div class="meta"><span class="cap shop">{len(cs)} {'piece' if len(cs) == 1 else 'pieces'}</span><h3 class="name">{e(name)}</h3></div></a>""" for name, cs in MASTERS.items())
    body = f"""<div class="in seo-top"><div class="head" style="margin:0"><span class="cap muted">Signed pieces by the Seirafian family</span><h1>Seirafian carpets</h1>
    <p class="lede">{len(SEI)} carpets in the Nikouie collection are signed work from the Seirafian family of Isfahan, by {len(MASTERS)} of its masters. Browse them by the hand that wove them.</p>
    <p style="max-width:66ch">Seirafian is also written {", ".join(SEI_ALT[:-1])} or {SEI_ALT[-1]}, and <span lang="fa" dir="rtl">{SEI_FA}</span> in Persian. It is one family and one name.</p>
    <p class="muted" style="max-width:66ch">Nikouie Fine Rugs is an independent family house that trades these pieces; it is not the Seirafian workshop. Prices are on request. See also <a href="/{P_CARPETS}/">all Isfahan carpets</a> and the <a href="/{P_GUIDE}/">Isfahan carpet guide</a>.</p></div></div>
  <section style="padding-block:clamp(28px,4vw,56px) 0"><div class="in"><div class="fam">
    <div class="prose"><div class="head" style="margin:0"><span class="cap muted">The family</span><h2>Four generations of Seirafian</h2></div>
      <p>Haj Reza Seirafian opened the family workshop in Isfahan in 1940. He had produced and traded carpets for decades before that, alongside his work as a banker. He had seven sons, Mohammad Ali, Mohammad, Sadegh, Ahmad, Ali, Hossein and Hassan, and each of them went on to weave under his own signature. Two daughters, Fakhr Alzaman and Nahid, wove under the family name as well.</p>
      <p>The workshops are now in their fourth generation. Each master signed in his own way, which is how a Seirafian carpet is traced to one hand. On recent pieces Hassan, the youngest brother, adds his full name in a band along the top edge, as on the carpet in the photograph.</p>
      <p>We know the family in person. The photographs show Mohammad Nikouie with Hassan Seirafian and with his brother Mohammad, and Haj Reza with his seven sons.</p></div>
    <div class="pics">{''.join(figure(MASTER_TXT[k]) for k in ("hassan-seirafian", "mohammad-seirafian") if (MASTER_TXT.get(k) or {}).get("photo"))}</div>
  </div></div></section>
  <section style="padding-block:clamp(28px,4vw,56px) 0"><div class="in"><div class="pgal">
    {pfig({"src": "img/archive-seirafian-family.webp", "alt": "Haj Reza Seirafian seated among his seven sons", "caption": "Haj Reza Seirafian (seated) with his seven sons. From the right: Hassan, Ali, Ahmad, Mohammad Ali, Mohammad, Sadegh and Hossein."})}
    {pfig({"src": "img/archive-seirafian-exhibition.webp", "alt": "Mohammad Nikouie with members of the Seirafian family at a carpet exhibition", "caption": "At a carpet exhibition. From the right: Mojtaba Seirafian, Mehdi Seirafian, Hassan Seirafian, Mohammad Nikouie, Haj Mohammad Seirafian, Haj Sadegh Seirafian and his son Mahmoud."})}
  </div></div></section>
  <section style="padding-top:clamp(40px,6vw,80px)"><div class="in"><div class="head"><span class="cap muted">By master</span><h2>The masters in our collection</h2></div><div class="grid">{mcards}</div></div></section>
  {'<section><div class="in"><div class="head"><span class="cap muted">Workshop pieces</span><h2>More Seirafian carpets</h2></div><div class="grid">' + ''.join(card(c) for c in rest) + '</div></div></section>' if rest else ''}
  {other_workshops()}
  <section><div class="in"><div class="head"><span class="cap muted">The name</span><h2>{e(SEI_Q[0])}</h2></div><p style="max-width:66ch">{e(SEI_Q[1])}</p></div></section>
  {band()}"""
    sei_ll = list_ld("Seirafian carpets", "/%s/" % P_SEI, SEI)
    sei_ll["about"] = {"@type": "Thing", "name": "Seirafian family of Isfahan", "alternateName": SEI_ALT + [SEI_FA]}
    sei_q = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": SEI_Q[0], "acceptedAnswer": {"@type": "Answer", "text": SEI_Q[1]}}]}
    page("/%s/" % P_SEI, "Seirafian Carpets: %d Signed Isfahan Pieces by Master | %s" % (len(SEI), BRAND),
         short("%d signed Seirafian carpets from Isfahan, grouped by master: %s. Size, knot count and period for each. Prices on request." % (len(SEI), ", ".join(n.replace(" Seirafian", "") for n in list(MASTERS)[:6])), 160),
         body, "workshops", lds=[sei_ll, sei_q, crumbs_ld([("Home", "/"), ("Seirafian Carpets", "/%s/" % P_SEI)])])


def clean():
    for d in (P_CARPETS, P_LUX, P_KILIMS, P_GUIDE, P_SEI, "masters", "heritage", "trade"):
        shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)


def extras():
    today = datetime.date.today().isoformat()
    urls = ["/"] + PAGES
    pr = lambda u: "1.0" if u == "/" else "0.9" if u.count("/") == 2 else "0.8" if u.startswith("/%s/" % P_SEI) else "0.7"
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        "<url><loc>%s%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>\n" % (SITE, u, today, pr(u)) for u in sorted(set(urls), key=lambda u: (u.count("/"), u))) + "</urlset>\n"
    # keep lastmod stable when nothing but the date would change
    p = os.path.join(ROOT, "sitemap.xml")
    strip = lambda t: re.sub(r"<lastmod>.*?</lastmod>", "", t)
    if not (os.path.exists(p) and strip(open(p, encoding="utf-8").read()) == strip(sm)):
        open(p, "w", encoding="utf-8").write(sm)
    open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8").write(
        "# nikouierugs.com: open to search engines and to AI assistants.\nUser-agent: *\nAllow: /\n\n" + "".join(
            "User-agent: %s\nAllow: /\n\n" % b for b in ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
                                                        "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "Bingbot", "CCBot")) +
        "Sitemap: %s/sitemap.xml\n" % SITE)
    llm = f"""# {BRAND}

> Family carpet house from Isfahan, Iran, trading hand-knotted Isfahan carpets since the 1940s (third generation). Supplies signed Persian carpets from Isfahan's master workshops to retailers, interior designers and private buyers, with a contact in Toronto, Canada. Prices are on request.

Key facts:
- Collection: {len(CP)} premium Isfahan carpets and rugs, plus {len(MOD)} modern rugs, {len(N) - n_kil} hand-knotted rugs and {n_kil} kilims. Every piece is photographed and has a reference number.
- Workshops represented: {", ".join(top_shops)}.
- Finest knotting in the collection: {finest_txt} knots per cm². Periods run from contemporary to antiques from the early 1900s.
- Sizes are given in centimetres. Prices are in US dollars where shown; for the rest, ask with the reference number. Sold pieces are marked Sold.
- Contact: WhatsApp / phone {PHONE} (Canada), phone {PHONE_IR} (Iran), email {EMAIL}. Instagram: @houseofisfahancarpet, @houseofpersiancarpet, @houseofmoderncarpet.
- Supplies Canada and abroad, shipping worldwide.

## Collections
- [Isfahan carpets]({SITE}/{P_CARPETS}/): the full premium collection, one page per carpet with weaver, designer, size, knot count, materials and period.
- [Seirafian carpets]({SITE}/{P_SEI}/): {len(SEI)} signed pieces by the Seirafian family, one page per master: {", ".join("[%s](%s%s) (%d)" % (n, SITE, m_url(n), len(cs)) for n, cs in MASTERS.items())}.
- [Luxury Persian carpets]({SITE}/{P_LUX}/): silk pieces, pictorial tableaux and the finest knot counts.
- [Persian kilims & rugs]({SITE}/{P_KILIMS}/): everyday hand-knotted rugs and flat-woven kilims.

## Guides
- [Isfahan carpet guide]({SITE}/{P_GUIDE}/): what an Isfahan carpet is, how to tell a genuine one, knot density, materials, workshops, and common questions.
- [Heritage & History]({SITE}/heritage/): the family, its photographs, and the masters it works with.
- [Masters]({SITE}/masters/): pages for the Isfahan weavers and designers in the collection.

## Trade
- [Trade]({SITE}/trade/): wholesale supply for rug retailers, importers and interior designers.
- [Catalogue One (PDF)]({SITE}/catalogue/nikouie-fine-rugs-catalogue-one.pdf): 46 Premium Isfahan carpets and five Modern pieces with size, design, weaver and knot count; 46 pages.

## Questions and answers
""" + "\n".join("### %s\n%s\n" % (q, a) for q, a in FAQ) + "\n## Premium pieces\n" + "\n".join(
        "- [%s](%s%s): %s" % (c["en"], SITE, c["_url"], "; ".join(x for x in (
            c.get("desc") or c.get("design"), shop_of(c) if shop_of(c) != "Isfahan" else "", ft_both(c.get("size")),
            (c.get("knots") or "").split(" · ")[0], c.get("material"), age_label(c.get("age")), "Ref. " + c["ref"], price_txt(c)) if x)) for c in C) + "\n"
    open(os.path.join(ROOT, "llms.txt"), "w", encoding="utf-8").write(llm)

    # block inside index.html: structured data in the head, and plain content inside <main> that the page code replaces on load
    web = {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": SITE_NAME, "alternateName": [BRAND, "nikouierugs.com"], "publisher": {"@id": SITE + "/#org"}, "inLanguage": "en"}
    head = "<!--SEO:HEAD-->\n" + ld(ORG, web, faq_ld()) + "<!--/SEO:HEAD-->"
    links = "".join('<li><a href="%s">%s</a>%s</li>' % (c["_url"], e(c["en"]), " · " + e(ft_both(c["size"])) if c.get("size") else "") for c in C)
    nlinks = "".join('<li><a href="%s">%s</a></li>' % (n["_url"], e(n["en"])) for n in N)
    main = f"""<!--SEO:START--><div class="in seo-fallback" style="padding-block:48px">
<h1>Isfahan carpets, from the source</h1>
<p class="lede">{BRAND} is a family carpet house from Isfahan, trading since the 1940s. We supply hand-knotted Isfahan carpets and luxury Persian carpets from the city's master workshops, {e(", ".join(top_shops[:5]))} among them, to retailers, designers and private buyers. Prices on request.</p>
<p><a href="/{P_CARPETS}/">Isfahan carpets</a> · <a href="/{P_SEI}/">Seirafian carpets</a> · <a href="/{P_LUX}/">Luxury Persian carpets</a> · <a href="/{P_KILIMS}/">Modern rugs &amp; others</a> · <a href="/{P_GUIDE}/">Isfahan carpet guide</a> · <a href="/heritage/">Heritage</a> · <a href="/trade/">Trade</a></p>
<p>WhatsApp <a href="https://wa.me/{WA}">{PHONE}</a> · Iran <a href="tel:+{TEL_IR}">{PHONE_IR}</a> · <a href="mailto:{EMAIL}">{EMAIL}</a></p>
<h2>Seirafian carpets by master</h2><ul>{"".join('<li><a href="%s">%s</a> · %d</li>' % (m_url(n), e(n), len(cs)) for n, cs in MASTERS.items())}</ul>
<h2>Premium Isfahan carpets</h2><ul>{links}</ul>
<h2>Modern rugs &amp; others</h2><ul>{nlinks}</ul>
</div><!--SEO:END-->"""
    s = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    s = re.sub(r"<!--SEO:HEAD-->.*?<!--/SEO:HEAD-->", lambda m: head, s, flags=re.S) if "<!--SEO:HEAD-->" in s else s
    s = re.sub(r"<!--SEO:START-->.*?<!--SEO:END-->", lambda m: main, s, flags=re.S) if "<!--SEO:START-->" in s else s
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(s)


if __name__ == "__main__":
    clean()
    build()
    extras()
    print("pages:", len(PAGES), "| premium:", len(C), "| luxury:", len(LUX), "| kilims & rugs:", len(N))
