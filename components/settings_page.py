"""Settings page: gross rate, group assignments, chart short names.

Everything is saved in the Sheet's Settings tab (so it survives reboots and
deploys). If Sheets isn't connected, changes last for the current session only.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from services.group_config import (
    CITY_GROUP_LABELS, CITY_LABELS, CLIENT_LABELS, PROPER, apply_config, city_group_names, client_group_names,
    dump_config, empty_config, parse_config, solo_city_label, ungrouped,
)
from services.money_view import NET_SHARE_DEFAULT, clean_net_share, net_share, set_net_share
from services.sheets_store import SheetsUnavailable, read_setting, write_setting

_STANDALONE = "— Keep standalone —"
_NEW = "＋ New group…"
_TXT = "color:#f1f5f9;font-size:14.5px;line-height:1.5;"


def load_group_config() -> dict:
    local = st.session_state.get("group_cfg_local")
    return parse_config(local if local else read_setting("group_config", ""))


def _save_group_config(cfg: dict) -> None:
    raw = dump_config(cfg)
    try:
        write_setting("group_config", raw)
        st.session_state.pop("group_cfg_local", None)
    except SheetsUnavailable:
        st.session_state["group_cfg_local"] = raw
    apply_config(cfg)


def _note(text: str) -> None:
    st.markdown(f'<div style="{_TXT}margin-bottom:8px;">{text}</div>', unsafe_allow_html=True)


def _h(text: str) -> None:
    st.markdown(
        '<div style="font-family:Barlow Condensed,Inter,sans-serif;font-weight:800;font-size:22px;'
        f'letter-spacing:.06em;text-transform:uppercase;color:#ffffff;margin:26px 0 6px;">{text}</div>',
        unsafe_allow_html=True,
    )


def _gross_rate() -> None:
    _h("Gross rate")
    _note(
        "Net share of gross. GROSS shows every net figure ÷ this number "
        f"(now <b>{net_share():.2f}</b>: ＄65 net shows as ＄{65 / net_share():,.0f}). "
        "ANNUALIZED then multiplies per-day figures ×260, per-week ×52, per-month ×12."
    )
    if st.session_state.get("net_share_local"):
        _note('<b style="color:#fde68a;">Sheets isn’t connected, so this value only lasts for this session.</b>')
    value = st.number_input("Net share (0.30 – 1.00)", min_value=0.30, max_value=1.00,
                            value=float(net_share()), step=0.01, format="%.2f", key="net_share_input")
    if st.button("Save gross rate", key="net_share_save"):
        v = clean_net_share(value)
        if v is None:
            st.error("Enter a number between 0.30 and 1.00.")
            return
        try:
            write_setting("net_share", v)
            st.session_state.pop("net_share_local", None)
        except SheetsUnavailable:
            st.session_state["net_share_local"] = v
        set_net_share(v)
        st.rerun()


def _item_options(timeline: pd.DataFrame, cfg: dict, include_grouped: bool) -> list[tuple[str, str]]:
    if include_grouped:
        clients = sorted({str(c).strip() for c in timeline["Client"].dropna() if str(c).strip()})
        cities = sorted({str(c).strip() for c in timeline["Location Detail"].dropna() if str(c).strip()})
        return [("client", c) for c in clients] + [("city", c) for c in cities]
    u = ungrouped(timeline, cfg)
    return [("client", c) for c in u["client"]] + [("city", c) for c in u["city"]]


def _add_to_group(timeline: pd.DataFrame, cfg: dict) -> None:
    _h("Add to a group")
    u = ungrouped(timeline, cfg)
    n_c, n_l = len(u["client"]), len(u["city"])
    _note(
        f"<b>{n_l}</b> cities and <b>{n_c}</b> clients aren’t in a group yet. Pick one, then the group it belongs in. "
        "Anything that should stay on its own can be marked standalone, and it won’t show up here again."
    )
    include = st.checkbox("Also show items that are already in a group (to move them)", key="grp_include_grouped")
    options = _item_options(timeline, cfg, include)
    if not options:
        _note("Nothing waiting. New cities and clients will appear here when they show up in your data.")
    else:
        item = st.selectbox("City or client", options, format_func=lambda o: f"{o[1]}  \u00B7  {o[0]}", key="grp_item")
        kind = item[0] if item else "city"
        groups = client_group_names() if kind == "client" else city_group_names()
        with st.form("grp_add_form", clear_on_submit=True):
            choice = st.selectbox("Group", [_STANDALONE] + groups + [_NEW], key="grp_choice")
            new_name = st.text_input("New group name (only if you chose “＋ New group”)", key="grp_new_name",
                                     placeholder="e.g. Pepsi Group" if kind == "client" else "e.g. Frederick")
            new_short = st.text_input("Short chart name for a new city group (optional; a space starts a new line)",
                                      key="grp_new_short", placeholder="e.g. FRED")
            go = st.form_submit_button("Add")
        if go and item:
            kind, name = item
            if choice == _NEW:
                target = new_name.strip()
                if not target:
                    st.error("Type a name for the new group.")
                    return
            elif choice == _STANDALONE:
                target = ""
            else:
                target = choice
            if kind == "city" and target.endswith(PROPER):
                target = target[: -len(PROPER)]
            cfg["assign"][kind][name] = target
            if not target and name not in cfg["standalone"][kind]:
                cfg["standalone"][kind].append(name)
            if target and name in cfg["standalone"][kind]:
                cfg["standalone"][kind].remove(name)
            if choice == _NEW and kind == "city" and new_short.strip():
                cfg["labels"]["cityGroup"][target] = new_short.strip().upper()
            _save_group_config(cfg)
            st.rerun()
    if (n_c + n_l) and st.button(f"Keep all {n_c + n_l} of these standalone", key="grp_all_standalone"):
        cfg["standalone"]["client"] = sorted(set(cfg["standalone"]["client"]) | set(u["client"]))
        cfg["standalone"]["city"] = sorted(set(cfg["standalone"]["city"]) | set(u["city"]))
        _save_group_config(cfg)
        st.rerun()


def _short_names(timeline: pd.DataFrame, cfg: dict) -> None:
    _h("Short chart names")
    _note("What shows under each bar on the charts. A space starts a new line, so <b>WEST MNSTR</b> shows as two lines. "
          "City groups get “GRP” added automatically.")
    what = st.radio("Type", ["City group", "City", "Client"], horizontal=True, key="lbl_kind")
    if what == "City group":
        names = city_group_names()
        current = lambda n: CITY_GROUP_LABELS.get(n, "")
    elif what == "City":
        names = sorted({str(c).strip() for c in timeline["Location Detail"].dropna() if str(c).strip()})
        current = lambda n: solo_city_label(n) or ""
    else:
        names = sorted({str(c).strip() for c in timeline["Client"].dropna() if str(c).strip()})
        current = lambda n: CLIENT_LABELS.get(n, "")
    name = st.selectbox("Name", names, key=f"lbl_name_{what}")
    shown = current(name) if name else ""
    _note(f"Now: <b>{(shown + (' GRP' if what == 'City group' and shown else '')).replace(' ', ' / ') or 'automatic'}</b>")
    short = st.text_input("Short name", value=shown, key=f"lbl_short_{what}_{name}", max_chars=24)
    if st.button("Save short name", key="lbl_save") and name:
        key = {"City group": "cityGroup", "City": "city", "Client": "client"}[what]
        if short.strip():
            cfg["labels"][key][name] = short.strip().upper()
        else:
            cfg["labels"][key].pop(name, None)
        _save_group_config(cfg)
        st.rerun()


def _changes(cfg: dict) -> None:
    rows: list[tuple[str, str]] = []
    for kind in ("client", "city"):
        for item, grp in cfg["assign"][kind].items():
            rows.append((f"assign|{kind}|{item}", f"{item} → {grp or 'standalone'}  ({kind})"))
    for kind in ("client", "city", "cityGroup"):
        for item, short in cfg["labels"][kind].items():
            rows.append((f"label|{kind}|{item}", f"{item}: short name {short}"))
    if not rows:
        return
    _h("Your changes")
    _note("Everything you’ve changed here, on top of the built-in groups. Pick one to undo it.")
    pick = st.selectbox("Change", rows, format_func=lambda r: r[1], key="chg_pick")
    if st.button("Undo this change", key="chg_undo") and pick:
        what, kind, item = pick[0].split("|", 2)
        if what == "assign":
            cfg["assign"][kind].pop(item, None)
            if item in cfg["standalone"][kind]:
                cfg["standalone"][kind].remove(item)
        else:
            cfg["labels"][kind].pop(item, None)
        _save_group_config(cfg)
        st.rerun()


def _data_check(timeline: pd.DataFrame) -> None:
    if "State/Region" not in timeline.columns:
        return
    _h("Data check")
    counts = timeline["State/Region"].fillna("").astype(str).str.strip().replace("", "(blank)").value_counts()
    _note("Jurisdictions found in your events (this is what the Jurisdictions count on Main is built from): "
          + ", ".join(f"<b>{k}</b> ({v})" for k, v in counts.items()))


def render_settings_page(timeline: pd.DataFrame) -> None:
    st.markdown(
        '<div style="font-family:Barlow Condensed,Inter,sans-serif;font-weight:800;font-size:34px;'
        'letter-spacing:.06em;color:#ffffff;margin:6px 0 0;">⚙️ SETTINGS</div>',
        unsafe_allow_html=True,
    )
    if st.session_state.get("group_cfg_local"):
        _note('<b style="color:#fde68a;">Sheets isn’t connected, so group changes only last for this session.</b>')
    cfg = load_group_config()
    _gross_rate()
    _add_to_group(timeline, cfg)
    _short_names(timeline, cfg)
    _changes(cfg)
    _data_check(timeline)
