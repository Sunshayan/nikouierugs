# nikouierugs.com

Hand-coded site for Nikouie Fine Rugs, served by GitHub Pages from `main`. No build step: what is in the repo is what is live (about a minute after a push).

## Files
- `index.html`: the whole public site in one file. CSS in `<style>`, then the carpet data, then the page code.
  - `const C=/*DATA*/[...]`: premium carpets. `const N=/*NDATA*/[...]`: kilims and rugs.
  - Routes are `#hash` pages handled by `route()`: `#home`, `#carpets`, `#carpet-<id>`, `#collection`, `#kilims`, `#item-<id>`, `#anatomy`, `#heritage`, `#trade`, `#contact`, `#request`.
  - `img(c,k)` builds photo paths: `img/<id>-list.webp` (760 px high), `-view.webp` (1800 px), `-full.jpg`. A carpet with `lo:1` only has the list photo.
  - Studio galleries: a carpet with `gal` shows 4 images (hero + 3 details) with arrows: `img/<id>-hero-{list,view}.webp`, `img/<id>-d{1,2,3}-{list,view}.webp`. Premium carpets carry `gal` in `C`; carpets published from the staff area get theirs from `const GAL={id:{gal,details}}` in `index.html`, merged in `applyOverrides()`.
  - `ageLabel()` turns ages into periods ("80" → "c. 1940s", 100+ years → "Antique · c. 1900s", "New" → "Contemporary").
- `nk-admin.js`: the staff area (`#login`, `#admin`) and the Farsi mode for signed-in staff. Loaded as `nk-admin.js?v=N`: **bump N in `index.html` on every change**, or phones keep the old copy.
- `data/overrides.json`: public changes made from the staff area (`edit` per id, `add` for published carpets, `remove` for hidden ones). Applied on page load.
- `data/admin.enc`: encrypted staff data (Needs check / Needs spec carpets). Only readable after signing in.
- `data/dad.enc`: Dad's words about each carpet, from his voice notes (`{id: text}`, encrypted with the same key as `admin.enc`). Shown under every premium carpet in the staff area, one line per voice note ("ویس ۱: …", "ویس ۲: …", "ویس ۳: …"), then anything typed by hand. It is a separate file so an old open tab saving `admin.enc` cannot wipe it, and saving merges with the latest copy on GitHub (only the carpets changed in that session are written).
- `data/dad-words.json` (only exists between a push and the next staff sign-in with a key): new voice-note lines waiting to be merged, `{"v":2,"items":{id:[[label,text],…]}}`. The staff area merges it into `dad.enc` and deletes it. Only put public carpets in it: it is readable by anyone until then.
- **Light photos for weak connections (7 Dec 2026):** `img/s/` holds small copies of every card photo (600 px, made by `tools/make_small.py`; run it after adding carpets, it needs Pillow). They are served only when `LITE` in `index.html` is true: the visitor picked it (footer link, `?photos=light` / `?photos=full`), the browser reports data-saver or a slow link, the device time zone is Asia/Tehran, or the page took over 1.5 s to start arriving. In that mode cards use `img/s/…`, the piece page uses the normal `-list` photo instead of `-view`, and the background video is skipped. Everyone else gets the normal files; nothing in `img/` was changed. A carpet with no light copy falls back to the normal photo.
- `404.html`: sends any unknown path (including old Squarespace links like `/luxury-carpets`, `/about`) to the right `#` page.
- `img/`: site photos and frieze cut-outs. `brand/`: logo colour variants not used on the site.

## Site search and editing on the site (22 Dec 2026)
- `#search-<words>` is the results page (`searchPage()`, `renderSearch()`, `runSearch()` in `index.html`). The index is built from live data; set `IDXOLD=true` after changing `C` or `N`.
- Signed-in staff get an edit button on every card and piece page (`edBtn()` in `index.html`, `edButton()` / `edOpen()` in `nk-admin.js`). It opens the same form as the panel, with an Available / Sold choice on every piece (kilims and rugs too).

## Search pages (SEO, added 2 Dec 2026)
Search engines and AI assistants cannot read `#hash` routes as pages, so `tools/build_pages.py` writes plain HTML copies with real addresses from the same data (`C`, `N`, `data/overrides.json`):
- `isfahan-carpets/` (all premium pieces) and `isfahan-carpets/<name>-<id>/` (one page per carpet), `luxury-persian-carpets/`, `persian-kilims-rugs/` (+ one page per piece), `isfahan-carpet-guide/` (guide + questions and answers), `heritage/`, `trade/`.
- `seirafian-carpets/` (index) and `seirafian-carpets/<first-name>-seirafian/` (one page per Seirafian master, built from the `weaver` field). Short facts and the family's own words for each master live in `data/masters.json` (`bio`, `note`).
- Names in `weaver` and `designer` are written one way only, without titles ("Bagher Seirafian", "Ahmad Archang", "Haj Mosavar-ol-Molk"). A different spelling makes a second master page. A piece by two Seirafians ("Mahmoud and Mohammadreza Seirafian", with "and" or "&") shows on both masters' pages.
- `site.css` (copy of the styles in `index.html`), `sitemap.xml`, `robots.txt`, `llms.txt` (summary for AI assistants).
- In `index.html`: the blocks between `<!--SEO:HEAD-->` and `<!--SEO:START-->` markers (structured data, and plain content inside `<main>` that the page code replaces on load).
- **All of these are generated. Do not edit them by hand**: change the script (or the data) and run `python3 tools/build_pages.py`. `.github/workflows/seo-pages.yml` runs it after every push to `main`, so staff-area edits reach the search pages on their own.
- The home page title and description are in the `<head>` of `index.html`; per-route titles are set in `route()`.

## Prices, sold pieces and order (3 Dec 2026)
- A carpet can carry `price` (a number, US dollars) and `sold` (true). No price shows "Price on request"; a sold piece shows "Sold" with no price and always sits at the end of the list. Both can be typed in the staff area (Price, Sold fields in the edit form).
- `const ORDER=[ids]` in `index.html` is the curated order behind the Featured sort (available pieces with colours and workshops mixed). A carpet missing from it lands after the listed ones and before the sold ones. The collection also sorts by price.
- `tools/build_pages.py` follows the same order and writes the price into each carpet page and its structured data.

## Rules
- Sizes in centimetres ("230 × 340 cm").
- Ages shown as periods, never "N years old". Do not label anything 19th century unless it really is (126+ years).
- Pile, Warp and Origin are filled in by hand; never prefill them.
- "Warp" (چله), not "wrap". Pile = پرز.
- Before pushing, compare screenshots of the main pages before/after and test the staff area against a throwaway `admin.enc` (never the real password).
