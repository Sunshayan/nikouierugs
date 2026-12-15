#!/usr/bin/env python3
"""Collects the site's visitor numbers once a day and stores them, encrypted, in data/stats.enc.

Sources
- Cloudflare Web Analytics (visits, page views, countries, pages, where visitors came from, devices)
- Google Search Console (searches that showed the site, clicks, impressions, position)

The file is encrypted with the staff-area key (same as data/admin.enc), so only signed-in staff
can read it: the staff area shows it in the "آمار بازدید" tab.

Environment (GitHub Actions secrets):
  STAFF_PASSWORD         the staff-area password (the key is derived from it, as in nk-admin.js)
  CLOUDFLARE_API_TOKEN   Cloudflare API token with "Account Analytics: Read"
  GSC_SERVICE_ACCOUNT    the JSON key of a Google service account that was added as a user
                         of the Search Console property
Either source may be missing: the other one is still collected and the tab says what is missing.
Run by .github/workflows/stats.yml. Needs: requests, cryptography, google-auth, pycountry.
"""
import base64, datetime as dt, hashlib, json, os, sys

import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "stats.enc")
ADMIN = os.path.join(ROOT, "data", "admin.enc")
STAFF_USER = "sunshayan"
CF_ACCOUNT = "df8b3be5f0cad5cf3aecd7c74f47cf4a"
HOST = "nikouierugs.com"
GSC_SITE = "https://nikouierugs.com/"
START = dt.date(2026, 12, 3)          # the day counting began
TODAY = dt.datetime.now(dt.timezone.utc).date()


# ---------- encryption: must match deriveKey / encrypt / decrypt in nk-admin.js ----------
def derive_key(password):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), ("nikouie:" + STAFF_USER).encode(), 150000, 32)


def decrypt(key, text):
    raw = base64.b64decode("".join(text.split()))
    return json.loads(AESGCM(key).decrypt(raw[:12], raw[12:], None).decode())


def encrypt(key, obj):
    iv = os.urandom(12)
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
    return base64.b64encode(iv + AESGCM(key).encrypt(iv, data, None)).decode()


# ---------- Cloudflare Web Analytics ----------
CF_QUERY = """query($acc:String!){
 viewer{accounts(filter:{accountTag:$acc}){
  rows:rumPageloadEventsAdaptiveGroups(filter:{%s},limit:10000){count sum{visits} dimensions{date %s}}
 }}}"""
# name in the stored file -> Cloudflare dimension
CF_DIMS = {"c": "countryName", "p": "requestPath", "r": "refererHost", "d": "deviceType"}


def cf_try(token, query, base):
    """Tries the strictest filter first; if the API refuses it, a simpler one."""
    err = None
    for extra in (',requestHost:"%s",bot:0' % HOST, ',requestHost:"%s"' % HOST, ""):
        try:
            r = requests.post("https://api.cloudflare.com/client/v4/graphql", timeout=60,
                              headers={"Authorization": "Bearer " + token},
                              json={"query": query % (base + extra), "variables": {"acc": CF_ACCOUNT}})
            j = r.json() if r.content else {}
            if r.status_code != 200 or j.get("errors"):
                raise RuntimeError("Cloudflare %s: %s" % (r.status_code, json.dumps(j.get("errors") or j)[:300]))
            acc = j["data"]["viewer"]["accounts"]
            return acc[0]["rows"] if acc else []
        except RuntimeError as e:
            err = e
            if " 401" in str(e) or " 403" in str(e):
                break
    raise err


def cf_rows(token, dim, d0, d1):
    """One week of rows, per day."""
    return cf_try(token, CF_QUERY.replace("%s", "%%s", 1) % dim,
                  'date_geq:"%s",date_leq:"%s"' % (d0.isoformat(), d1.isoformat()))


CF_QUERY_24 = """query($acc:String!){
 viewer{accounts(filter:{accountTag:$acc}){
  rows:rumPageloadEventsAdaptiveGroups(filter:{%%s},limit:10000){count sum{visits} dimensions{%s}}
 }}}"""


def fetch_cloudflare_24h(token):
    """The 24 full hours before this run: one row per hour, plus the same four splits as the days."""
    end = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    start = end - dt.timedelta(hours=24)
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
    base = 'datetime_geq:"%s",datetime_lt:"%s"' % (iso(start), iso(end))
    cell = lambda row: [int((row.get("sum") or {}).get("visits") or 0), int(row.get("count") or 0)]
    out = {"from": iso(start), "to": iso(end), "h": {}, "c": {}, "p": {}, "r": {}, "d": {}}
    for row in cf_try(token, CF_QUERY_24 % "datetimeHour", base):
        hour = str(row["dimensions"]["datetimeHour"])[:13]          # 2026-12-14T18
        cur = out["h"].get(hour, [0, 0])
        v, n = cell(row)
        out["h"][hour] = [cur[0] + v, cur[1] + n]
    for key, dim in CF_DIMS.items():
        for row in cf_try(token, CF_QUERY_24 % dim, base):
            name = row["dimensions"].get(dim) or ""
            cur = out[key].get(name, [0, 0])
            v, n = cell(row)
            out[key][name] = [cur[0] + v, cur[1] + n]
    out["v"] = sum(x[0] for x in out["c"].values())
    out["n"] = sum(x[1] for x in out["c"].values())
    out["p"] = dict(sorted(out["p"].items(), key=lambda kv: -kv[1][1])[:60])
    out["r"] = dict(sorted(out["r"].items(), key=lambda kv: -kv[1][1])[:40])
    return out


def fetch_cloudflare(token, old):
    cf = {"days": dict(old.get("days") or {})}
    # first run: everything since counting began; afterwards the last 8 days (covers a missed run)
    back = (TODAY - START).days if not cf["days"] else 8
    first = max(START, TODAY - dt.timedelta(days=min(back, 90)))
    fresh = {}
    d0 = first
    while d0 <= TODAY:
        d1 = min(d0 + dt.timedelta(days=6), TODAY)
        for key, dim in CF_DIMS.items():
            for row in cf_rows(token, dim, d0, d1):
                day = fresh.setdefault(row["dimensions"]["date"], {"v": 0, "n": 0, "c": {}, "p": {}, "r": {}, "d": {}})
                name = row["dimensions"].get(dim) or ""
                v, n = int((row.get("sum") or {}).get("visits") or 0), int(row.get("count") or 0)
                cur = day[key].get(name, [0, 0])
                day[key][name] = [cur[0] + v, cur[1] + n]
        d0 = d1 + dt.timedelta(days=1)
    for date, day in fresh.items():
        # totals from the country split (every page load has exactly one country row)
        day["v"] = sum(x[0] for x in day["c"].values())
        day["n"] = sum(x[1] for x in day["c"].values())
        day["p"] = dict(sorted(day["p"].items(), key=lambda kv: -kv[1][1])[:60])
        day["r"] = dict(sorted(day["r"].items(), key=lambda kv: -kv[1][1])[:40])
        cf["days"][date] = day
    # days in the fetched range that came back empty really had no visits
    d = first
    while d < TODAY:
        cf["days"].setdefault(d.isoformat(), {"v": 0, "n": 0, "c": {}, "p": {}, "r": {}, "d": {}})
        d += dt.timedelta(days=1)
    try:                                   # the daily numbers are still saved if this part is refused
        cf["h24"] = fetch_cloudflare_24h(token)
        print("last 24 hours: %d visits, %d page views" % (cf["h24"]["v"], cf["h24"]["n"]))
    except Exception as e:
        print("last 24 hours failed: %s" % e, file=sys.stderr)
        cf["h24"] = {"err": str(e)[:300]}
    return cf


# ---------- Google Search Console ----------
def gsc_token(key_json):
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    cred = service_account.Credentials.from_service_account_info(
        json.loads(key_json), scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    cred.refresh(Request())
    return cred.token


def gsc_query(token, d0, d1, dims, limit):
    url = "https://www.googleapis.com/webmasters/v3/sites/%s/searchAnalytics/query" % requests.utils.quote(GSC_SITE, safe="")
    r = requests.post(url, timeout=60, headers={"Authorization": "Bearer " + token},
                      json={"startDate": d0.isoformat(), "endDate": d1.isoformat(), "dimensions": dims, "rowLimit": limit})
    if r.status_code != 200:
        raise RuntimeError("Search Console %s: %s" % (r.status_code, r.text[:300]))
    return r.json().get("rows") or []


def alpha2(code):
    try:
        import pycountry
        c = pycountry.countries.get(alpha_3=str(code).upper())
        return c.alpha_2 if c else str(code).upper()
    except Exception:
        return str(code).upper()


def fetch_gsc(key_json):
    token = gsc_token(key_json)
    far = TODAY - dt.timedelta(days=480)          # Search Console keeps 16 months
    cell = lambda r: [r["keys"][0], int(r["clicks"]), int(r["impressions"]), round(r["position"], 1)]
    g = {"days": {r["keys"][0]: [int(r["clicks"]), int(r["impressions"]), round(r["position"], 1)]
                  for r in gsc_query(token, far, TODAY, ["date"], 1000)}, "win": {}}
    for name, d0 in (("7", TODAY - dt.timedelta(days=9)), ("28", TODAY - dt.timedelta(days=30)), ("all", far)):
        w = {}
        for key, dim, limit in (("q", "query", 200), ("p", "page", 100), ("c", "country", 60), ("d", "device", 5)):
            rows = [cell(r) for r in gsc_query(token, d0, TODAY, [dim], limit)]
            if key == "c":
                rows = [[alpha2(r[0])] + r[1:] for r in rows]
            if key == "p":
                rows = [[r[0].replace(GSC_SITE.rstrip("/"), "") or "/"] + r[1:] for r in rows]
            w[key] = rows
        g["win"][name] = w
    return g


def main():
    password = (os.environ.get("STAFF_PASSWORD") or "").strip()   # a stray Enter or space around the pasted password is not part of it
    if not password:
        sys.exit("STAFF_PASSWORD is not set: nothing can be encrypted, so nothing was written.")
    key = derive_key(password)
    try:
        decrypt(key, open(ADMIN).read())
    except Exception:
        sys.exit("STAFF_PASSWORD does not open data/admin.enc: wrong password. Nothing was written.")
    old = {}
    if os.path.exists(OUT):
        try:
            old = decrypt(key, open(OUT).read())
        except Exception:
            sys.exit("data/stats.enc exists but does not open with this password. Nothing was written.")
    new = {"v": 1, "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "start": START.isoformat()}
    failed = 0
    for name, env, fn in (("cf", "CLOUDFLARE_API_TOKEN", lambda s: fetch_cloudflare(s, old.get("cf") or {})),
                          ("gsc", "GSC_SERVICE_ACCOUNT", fetch_gsc)):
        secret = (os.environ.get(env) or "").strip()
        keep = {k: v for k, v in (old.get(name) or {}).items() if k not in ("err", "at")}
        if not secret:
            new[name] = dict(keep, err="not connected")
            continue
        try:
            new[name] = dict(fn(secret), at=new["updated"])
        except Exception as e:                     # keep yesterday's numbers and say what went wrong
            failed += 1
            print("%s failed: %s" % (name, e), file=sys.stderr)
            new[name] = dict(keep, err=str(e)[:300], at=(old.get(name) or {}).get("at", ""))
    with open(OUT, "w") as f:
        f.write(encrypt(key, new) + "\n")
    print("stats.enc written: cloudflare days=%d, search days=%d" % (
        len((new["cf"].get("days") or {})), len((new["gsc"].get("days") or {}))))
    if failed:
        sys.exit(1)        # the file is still written and committed by the workflow; the run shows red


if __name__ == "__main__":
    main()
