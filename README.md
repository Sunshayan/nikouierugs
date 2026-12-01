# nikouierugs.com

Hand-coded site for Nikouie Fine Rugs, served by GitHub Pages from `main`. No build step: what is in the repo is what is live (about a minute after a push).

## Files
- `index.html`: the whole public site in one file. CSS in `<style>`, then the carpet data, then the page code.
  - `const C=/*DATA*/[...]`: premium carpets. `const N=/*NDATA*/[...]`: kilims and rugs.
  - Routes are `#hash` pages handled by `route()`: `#home`, `#carpets`, `#carpet-<id>`, `#collection`, `#kilims`, `#item-<id>`, `#anatomy`, `#heritage`, `#trade`, `#contact`, `#request`.
  - `img(c,k)` builds photo paths: `img/<id>-list.webp` (760 px high), `-view.webp` (1800 px), `-full.jpg`. A carpet with `lo:1` only has the list photo.
  - `ageLabel()` turns ages into periods ("80" → "c. 1940s", 100+ years → "Antique · c. 1900s", "New" → "Contemporary").
- `nk-admin.js`: the staff area (`#login`, `#admin`) and the Farsi mode for signed-in staff. Loaded as `nk-admin.js?v=N`: **bump N in `index.html` on every change**, or phones keep the old copy.
- `data/overrides.json`: public changes made from the staff area (`edit` per id, `add` for published carpets, `remove` for hidden ones). Applied on page load.
- `data/admin.enc`: encrypted staff data (Needs check / Needs spec carpets, and `dad`: Dad's voice-note words per carpet id, shown under each carpet in the staff area). Only readable after signing in.
- `data/dad-import.json` (only until the first staff login with a key): Dad's words waiting to be moved into `admin.enc`; the staff area deletes it after saving.
- `404.html`: sends any unknown path (including old Squarespace links like `/luxury-carpets`, `/about`) to the right `#` page.
- `img/`: site photos and frieze cut-outs. `brand/`: logo colour variants not used on the site.

## Rules
- Sizes in centimetres ("230 × 340 cm").
- Ages shown as periods, never "N years old". Do not label anything 19th century unless it really is (126+ years).
- Pile, Warp and Origin are filled in by hand; never prefill them.
- "Warp" (چله), not "wrap". Pile = پرز.
- Before pushing, compare screenshots of the main pages before/after and test the staff area against a throwaway `admin.enc` (never the real password).
