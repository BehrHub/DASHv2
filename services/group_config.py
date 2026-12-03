"""Group membership + chart short names, in one place.

Built-in defaults live here and in services/groups.py. Anything the person
changes on the Settings page is stored as one JSON value in the Sheet's
Settings tab (key "group_config") and layered on top of the defaults on every
run by apply_config(), which edits the shared dicts IN PLACE so every page
that imported them sees the change.

Config shape:
{
  "assign":     {"client": {"<client>": "<group or ''>"}, "city": {"<City, ST>": "<group or ''>"}},
  "standalone": {"client": ["<client>", ...], "city": ["<City, ST>", ...]},
  "labels":     {"client": {"<client>": "SHORT"}, "city": {"<City, ST>": "SHORT"},
                 "cityGroup": {"<group>": "SHORT"}}
}
City groups are shown without the "-proper" suffix everywhere in this module.
Chart labels split onto a new line at every space, so "WEST MNSTR" is two lines.
"""
from __future__ import annotations

import copy
import json

from services import groups as _g

PROPER = "-proper"

_DEFAULT_CLIENT_GROUPS = copy.deepcopy(_g.CLIENT_GROUPS)
_DEFAULT_LOCATION_GROUPS = copy.deepcopy(_g.LOCATION_GROUPS)

# ---- short names (chart axis labels) ----------------------------------------
_DEFAULT_CLIENT_LABELS = {
    "Dunkin'": "DNKN'", "Marshalls": "MARSH", "7-Eleven": "7-11", "Giant Food Stores": "GIANT",
    "Food Lion": "FOOD LION", "Senate Sergeant at Arms": "SGT. ARMS", "Hebrew Home GW": "HBRW HOME",
    "TJ Maxx": "TJ MAXX", "HomeGoods": "HOME GOOD", "HomeSense": "HOME SENS", "Sierra": "SRRA",
    "Baskin-Robbins": "BASK ROBN", "Senator A. Alsobrooks": "SEN ALSO", "Senator C. Van Hollen": "SEN VAN",
    "Joint Base Andrews": "JOINT BASE", "Atrium Village": "ATRM VILL", "Autumn Lake Healthcare": "ATMN LAKE",
    "Maryland Baptist Age Home": "MD BAP", "Seaton": "STON", "Lancaster Group Health": "LANC HLTH",
    "Hampton Inn & Suites": "HAMP INN", "Hilton Garden Inn": "HLTN GARD", "Bloomingdale's": "BLMNG",
    "Macy's": "MACY", "Weis Markets": "WEIS", "El Supermarket": "EL SUPR", "Pepsi": "PEPSI",
    "Frito-Lay": "FRTO LAY",
}
# Standalone cities. Keys may be "City, ST" or just the city name.
_DEFAULT_CITY_LABELS = {
    "Frederick, MD": "FRED", "Washington, DC": "D.C.", "College Park, MD": "C.PARK",
    "Westminster": "WEST MNSTR", "Ranson": "RNSN", "Baileys Crossroads": "BAIL CRSS",
    "Solomons": "SLMN", "Haymarket": "HAY MRKT",
}
# City groups: short name WITHOUT the trailing "GRP" (added on display).
_DEFAULT_CITY_GROUP_LABELS = {
    "Rockville": "ROCK", "Owings Mills": "O.MIL", "Elkridge": "ELK", "Arlington Greater": "ARL.G",
    "York": "YORK", "Bel Air": "BEL.A", "Annapolis": "ANNA", "Towson": "TOWS", "Glen Burnie": "GLN.B",
    "Largo": "LRGO", "Landover": "LNDVR", "Laurel": "LAURL", "Ellicott City": "ELC CITY",
    "Silver Spring": "SLVR SPRNG", "Fairfax": "FAIR FAX", "Eastern Shore": "E.SHR",
}

CLIENT_LABELS: dict[str, str] = dict(_DEFAULT_CLIENT_LABELS)
CITY_LABELS: dict[str, str] = dict(_DEFAULT_CITY_LABELS)
CITY_GROUP_LABELS: dict[str, str] = dict(_DEFAULT_CITY_GROUP_LABELS)

_EMPTY = {"assign": {"client": {}, "city": {}}, "standalone": {"client": [], "city": []},
          "labels": {"client": {}, "city": {}, "cityGroup": {}}}


def empty_config() -> dict:
    return copy.deepcopy(_EMPTY)


def parse_config(raw) -> dict:
    """Never raises; bad / empty input gives an empty config."""
    cfg = empty_config()
    try:
        data = json.loads(raw) if isinstance(raw, str) else (raw or {})
    except (TypeError, ValueError):
        return cfg
    if not isinstance(data, dict):
        return cfg
    for kind in ("client", "city"):
        a = (data.get("assign") or {}).get(kind) or {}
        if isinstance(a, dict):
            cfg["assign"][kind] = {str(k): str(v) for k, v in a.items()}
        s = (data.get("standalone") or {}).get(kind) or []
        if isinstance(s, list):
            cfg["standalone"][kind] = [str(x) for x in s]
    for kind in ("client", "city", "cityGroup"):
        l = (data.get("labels") or {}).get(kind) or {}
        if isinstance(l, dict):
            cfg["labels"][kind] = {str(k): str(v).strip().upper() for k, v in l.items() if str(v).strip()}
    return cfg


def dump_config(cfg: dict) -> str:
    return json.dumps(cfg, sort_keys=True, separators=(",", ":"))


def signature(cfg: dict) -> str:
    return dump_config(cfg)


def _place(groups: dict, item: str, group_key: str) -> None:
    for k in list(groups):
        if item in groups[k]:
            groups[k] = [m for m in groups[k] if m != item]
    if group_key:
        groups.setdefault(group_key, [])
        if item not in groups[group_key]:
            groups[group_key].append(item)
    for k in [k for k, v in groups.items() if not v]:
        del groups[k]


def apply_config(cfg: dict) -> None:
    """Reset the shared dicts to the defaults, then layer the saved choices on top (in place)."""
    _g.CLIENT_GROUPS.clear()
    _g.CLIENT_GROUPS.update(copy.deepcopy(_DEFAULT_CLIENT_GROUPS))
    _g.LOCATION_GROUPS.clear()
    _g.LOCATION_GROUPS.update(copy.deepcopy(_DEFAULT_LOCATION_GROUPS))
    for item, grp in cfg["assign"]["client"].items():
        _place(_g.CLIENT_GROUPS, item, grp)
    for item, grp in cfg["assign"]["city"].items():
        _place(_g.LOCATION_GROUPS, item, (grp + PROPER) if grp else "")
    CLIENT_LABELS.clear(); CLIENT_LABELS.update(_DEFAULT_CLIENT_LABELS); CLIENT_LABELS.update(cfg["labels"]["client"])
    CITY_LABELS.clear(); CITY_LABELS.update(_DEFAULT_CITY_LABELS); CITY_LABELS.update(cfg["labels"]["city"])
    CITY_GROUP_LABELS.clear(); CITY_GROUP_LABELS.update(_DEFAULT_CITY_GROUP_LABELS); CITY_GROUP_LABELS.update(cfg["labels"]["cityGroup"])


# ---- lookups used by the charts ----------------------------------------------
def city_group_label(name: str) -> str:
    """'Landover-proper' -> 'LNDVR GRP'. Unknown groups fall back to an auto-truncated name."""
    base = str(name).replace(PROPER, "").strip()
    short = CITY_GROUP_LABELS.get(base)
    if not short:
        short = (base[:8].upper() + "…") if len(base) > 8 else base.upper()
    return f"{short} GRP"


def solo_city_label(name: str) -> str | None:
    if name in CITY_LABELS:
        return CITY_LABELS[name]
    city = name.rsplit(",", 1)[0].strip() if "," in name else name
    return CITY_LABELS.get(city)


# ---- helpers for the Settings page ---------------------------------------------
def client_group_names() -> list[str]:
    return sorted(_g.CLIENT_GROUPS)


def city_group_names() -> list[str]:
    return sorted(k.replace(PROPER, "") for k in _g.LOCATION_GROUPS)


def ungrouped(timeline, cfg: dict) -> dict:
    """Clients and cities in the data that are in no group and not marked standalone."""
    out = {"client": [], "city": []}
    if timeline is None or getattr(timeline, "empty", True):
        return out
    grouped_c = {m for v in _g.CLIENT_GROUPS.values() for m in v}
    grouped_l = {m for v in _g.LOCATION_GROUPS.values() for m in v}
    if "Client" in timeline.columns:
        out["client"] = sorted({str(c).strip() for c in timeline["Client"].dropna() if str(c).strip()}
                               - grouped_c - set(cfg["standalone"]["client"]))
    if "Location Detail" in timeline.columns:
        out["city"] = sorted({str(c).strip() for c in timeline["Location Detail"].dropna() if str(c).strip()}
                             - grouped_l - set(cfg["standalone"]["city"]))
    return out
