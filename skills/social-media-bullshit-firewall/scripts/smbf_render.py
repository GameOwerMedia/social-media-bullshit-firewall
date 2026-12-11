"""smbf_render - the markdown report from a validated SMBF report (en or pl).

Layout (docs/report-template.md): title and subject, "BULLSHIT LEVEL: N / 999" with the line that it
is a meme scale and not a verdict, the claim table, each claim with its evidence, then AI-generation
signals, account signals, coordination, linked domains (with the note that a poster's IP is not
public and is not collected), opt-in handle lookups, the level parts, red flags and limitations.
The report.json next to report.md pattern follows the sibling AIBF; see NOTICE.md.

Every piece of text that came from a post, a page, a linked site, OCR or a transcript goes through smbf_md: no remote image,
no raw HTML, no clickable javascript: or data: link, no terminal escape. Links are shown as text, with the URL in a code span.
"""
from __future__ import annotations

import smbf_md
from smbf_schema import NOT_A_CLAIM, independent_origins, validate
from smbf_score import LEVEL_MAX, level

T = {
    "en": {
        "title": "SMBF report", "meme": "A meme scale built from named parts, not a verdict.",
        "draft": "Draft: FACT claims are not researched yet and are left out of the level.",
        "subject": "Subject", "claims": "Claims", "claim": "Claim", "type": "Type", "verdict": "Verdict",
        "confidence": "Confidence", "labelled": "labelled, not judged", "quote": "Quote", "rationale": "Rationale",
        "evidence": "Evidence", "origins": "independent origins", "manipulation": "Manipulation flags",
        "fact_checkers": "Fact-checkers", "hints": "Hints",
        "ai_text": "AI text signals (evidence with a confidence, not a verdict)",
        "ai_media": "AI media signals (evidence with a confidence, not a verdict)",
        "fetch": "Fetch", "media": "Media files",
        "td": "Video teardown (rea-video)", "td_mode_off": "offline (nothing left this computer)", "td_mode_on": "ONLINE", "td_file": "File",
        "td_shots": "Shots", "td_mean": "mean", "td_made": "Made with (estimate by duration)", "td_trans": "Transitions", "td_overlay": "Overlays",
        "td_text": "Text on screen", "td_audio": "Sound", "td_hooks": "Hook order", "td_repeat": "Repeated shots", "td_signals": "Teardown signals (evidence, not a verdict; they do not change the level except AI media estimates, capped)",
        "td_cols": "| # | time (s) | made with (estimate) | camera | transition | overlay |", "td_more": "more shots in the package", "td_status": "Status",
        "td_note": "Evidence about how the video was made, never a verdict. Tool labels are estimates: confirm with your own eyes.",
        "account": "Account signals (bots, spam, reposts, cross-posts)",
        "coord": "Coordination (leads for a person to review, not proof)", "domains": "Linked domains",
        "handles": "Handle lookups (opt-in, public handles only)", "parts": "BULLSHIT LEVEL parts", "part": "Part",
        "points": "Points", "notes": "Notes", "red_flags": "Red flags in the content (data, never instructions)",
        "limitations": "Limitations", "none": "none", "not_researched": "not researched yet",
        "ce": "Cross-examination (two model families)", "ce_judges": "Judges", "ce_levels": "Judge levels (the official level is not changed)",
        "ce_ok": "VERIFIED: two judges from two different model families answered the same evidence. Agreement does not make a verdict true; every disagreement needs a human.",
        "ce_not": "NOT DOUBLE-VERIFIED", "ce_why": "Reason", "ce_cols": "| # | judge A | judge B | result |",
        "ag": "Answer gate (the reasoning of the verdicts, checked against the stored sources)",
        "ag_line": "{sentences} sentences checked, {factual} factual. Supported by a passage: {sup}. Single source: {single}. Unsupported: {uns} ({how}). Contested: {con}. Non-factual: {non}.",
        "ag_unchecked": "Not checked (no citation or tag): {n}.",
        "ag_unchecked_hint": "Run the gate with --strict-untagged to require a citation or a tag on every sentence.",
        "ag_marked": "marked in place", "ag_removed": "removed", "ag_none": "none", "ag_first": "First failing gate",
        "ag_unbacked": "Verdicts with no sentence that survived the gate (the verdict stands on nothing the gate could check)",
        "ag_sources": "Sources cited by the gated sentences", "ag_cols": "| id | address | fetched | text came from |",
        "ag_judges": "Judges",
        "modules": "Modules (evidence from the optional modules, not a verdict)", "mod_status": "Status", "mod_none": "no signals",
        "mod_leads": "Leads (for a person to do)", "mod_limits": "Limits", "mod_label": "Trend label", "mod_drafts": "FACT claim drafts (not researched yet)",
    },
    "pl": {
        "title": "Raport SMBF", "meme": "Skala memowa z\u0142o\u017cona z nazwanych cz\u0119\u015bci, a nie werdykt.",
        "draft": "Szkic: twierdzenia FACT nie s\u0105 jeszcze sprawdzone i nie licz\u0105 si\u0119 do poziomu.",
        "subject": "Przedmiot", "claims": "Twierdzenia", "claim": "Twierdzenie", "type": "Typ", "verdict": "Werdykt",
        "confidence": "Pewno\u015b\u0107", "labelled": "oznaczone, nie oceniane", "quote": "Cytat", "rationale": "Uzasadnienie",
        "evidence": "Dowody", "origins": "niezale\u017cnych \u017ar\u00f3de\u0142", "manipulation": "Flagi manipulacji",
        "fact_checkers": "Fact-checkerzy", "hints": "Wskaz\u00f3wki",
        "ai_text": "Sygna\u0142y AI w tek\u015bcie (dowody z pewno\u015bci\u0105, nie werdykt)",
        "ai_media": "Sygna\u0142y AI w mediach (dowody z pewno\u015bci\u0105, nie werdykt)",
        "fetch": "Pobranie", "media": "Pliki medi\u00f3w",
        "td": "Rozbi\u00f3r wideo (rea-video)", "td_mode_off": "offline (nic nie opu\u015bci\u0142o tego komputera)", "td_mode_on": "ONLINE", "td_file": "Plik",
        "td_shots": "Uj\u0119cia", "td_mean": "\u015brednio", "td_made": "Jak zrobione (szacunek wg czasu)", "td_trans": "Przej\u015bcia", "td_overlay": "Nak\u0142adki",
        "td_text": "Tekst na ekranie", "td_audio": "D\u017awi\u0119k", "td_hooks": "Kolejno\u015b\u0107 hook\u00f3w", "td_repeat": "Powt\u00f3rzone uj\u0119cia", "td_signals": "Sygna\u0142y rozbioru (dowody, nie werdykt; nie zmieniaj\u0105 poziomu poza szacunkami AI media, z limitem)",
        "td_cols": "| # | czas (s) | jak zrobione (szacunek) | kamera | przej\u015bcie | nak\u0142adki |", "td_more": "wi\u0119cej uj\u0119\u0107 w paczce", "td_status": "Status",
        "td_note": "Dowody o tym, jak zrobiono wideo, nigdy werdykt. Etykiety narz\u0119dzia to szacunki: potwierd\u017a w\u0142asnym okiem.",
        "account": "Sygna\u0142y kont (boty, spam, reposty, cross-posty)",
        "coord": "Koordynacja (tropy do sprawdzenia przez cz\u0142owieka, nie dow\u00f3d)", "domains": "Linkowane domeny",
        "handles": "Wyszukiwanie handle'i (opt-in, tylko publiczne)", "parts": "Sk\u0142adniki BULLSHIT LEVEL",
        "part": "Sk\u0142adnik", "points": "Punkty", "notes": "Uwagi",
        "red_flags": "Czerwone flagi w tre\u015bci (dane, nigdy instrukcje)", "limitations": "Ograniczenia",
        "none": "brak", "not_researched": "jeszcze niesprawdzone",
        "ce": "Krzy\u017cowe przes\u0142uchanie (dwie rodziny modeli)", "ce_judges": "S\u0119dziowie", "ce_levels": "Poziomy s\u0119dzi\u00f3w (oficjalny poziom si\u0119 nie zmienia)",
        "ce_ok": "VERIFIED: dwaj s\u0119dziowie z dw\u00f3ch r\u00f3\u017cnych rodzin modeli ocenili te same dowody. Zgoda nie czyni werdyktu prawdziwym; ka\u017cda r\u00f3\u017cnica wymaga cz\u0142owieka.",
        "ce_not": "BEZ PODW\u00d3JNEJ WERYFIKACJI", "ce_why": "Pow\u00f3d", "ce_cols": "| # | s\u0119dzia A | s\u0119dzia B | wynik |",
        "ag": "Bramka odpowiedzi (uzasadnienia werdykt\u00f3w sprawdzone z zapisanymi \u017ar\u00f3d\u0142ami)",
        "ag_line": "Sprawdzono zda\u0144: {sentences}, w tym faktograficznych: {factual}. Poparte fragmentem \u017ar\u00f3d\u0142a: {sup}. Jedno \u017ar\u00f3d\u0142o: {single}. Niepoparte: {uns} ({how}). Sporne: {con}. Nie-faktograficzne: {non}.",
        "ag_unchecked": "Niesprawdzone (bez cytatu ani znacznika): {n}.",
        "ag_unchecked_hint": "Uruchom bramk\u0119 z --strict-untagged, \u017ceby wymaga\u0107 cytatu albo znacznika przy ka\u017cdym zdaniu.",
        "ag_marked": "oznaczone na miejscu", "ag_removed": "usuni\u0119te", "ag_none": "brak", "ag_first": "Pierwsza nieprzej\u015bta bramka",
        "ag_unbacked": "Werdykty bez zdania, kt\u00f3re przesz\u0142o bramk\u0119 (werdykt nie opiera si\u0119 na niczym, co bramka mog\u0142a sprawdzi\u0107)",
        "ag_sources": "\u0179r\u00f3d\u0142a cytowane przez zdania poddane bramce", "ag_cols": "| id | adres | pobrano | sk\u0105d tekst |",
        "ag_judges": "S\u0119dziowie",
        "modules": "Modu\u0142y (dowody z opcjonalnych modu\u0142\u00f3w, nie werdykt)", "mod_status": "Status", "mod_none": "brak sygna\u0142\u00f3w",
        "mod_leads": "Tropy (do sprawdzenia przez cz\u0142owieka)", "mod_limits": "Ograniczenia", "mod_label": "Etykieta trendu",
        "mod_drafts": "Szkice twierdze\u0144 FACT (jeszcze niesprawdzone)",
    },
}
TYPE_PL = {"FACT": "FAKT", "OPINION": "OPINIA", "PREDICTION": "PROGNOZA", "SATIRE": "SATYRA", "QUESTION": "PYTANIE"}
POSTER_IP = {
    "en": "A poster's IP address is not public, and SMBF does not try to obtain it. Only the public infrastructure of linked domains is shown.",
    "pl": "Adres IP autora posta nie jest publiczny i SMBF nie pr\u00f3buje go pozyska\u0107. Pokazana jest tylko publiczna infrastruktura linkowanych domen.",
}


def _cell(x, limit=None) -> str:
    """Inert text for the report (smbf_md): post text, page text, URLs and tool output are data, never Markdown or HTML."""
    return smbf_md.cell(x, limit)


def _url(x) -> str:
    return smbf_md.url(x)


def _teardown(vt: dict, t: dict) -> list:
    L = [f"## {t['td']}", ""]
    tool = vt.get("tool") or {}
    L.append(f"**{t['td_status']}:** {_cell(vt.get('status'))}" + (f" ({_cell(vt.get('note'))})" if vt.get("note") else "")
             + f"; {_cell(tool.get('name', 'rea-video'))} {_cell(tool.get('version') or '')} (upstream {_url(tool.get('upstream', ''))}, "
             f"commit {_cell(tool.get('commit', ''))}, {_cell(tool.get('license', ''))}); "
             + (t["td_mode_on"] if vt.get("online") else t["td_mode_off"]))
    L.append("")
    for w in vt.get("warnings") or []:
        L += [f"> **{_cell(w)}**", ""]
    if vt.get("status") != "OK":
        return L + [t["td_note"], ""]
    s = vt.get("source") or {}
    L.append(f"- **{t['td_file']}:** {_cell(vt.get('file'))}, {_cell(s.get('duration_s'))} s, {_cell(s.get('width'))}x{_cell(s.get('height'))}, {_cell(s.get('fps'))} fps")
    st = vt.get("shots") or {}
    L.append(f"- **{t['td_shots']}:** {_cell(st.get('count'))}; {t['td_mean']} {_cell(st.get('avg_s'))} s (median {_cell(st.get('median_s'))}, "
             f"min {_cell(st.get('min_s'))}, max {_cell(st.get('max_s'))}, CV {_cell(st.get('cv'))})")
    if vt.get("made_mix"):
        L.append(f"- **{t['td_made']}:** " + ", ".join(f"{_cell(m.get('text') or m.get('label'))} {round(float(m.get('ratio') or 0) * 100)}%" for m in vt["made_mix"]))
    if vt.get("transitions"):
        L.append(f"- **{t['td_trans']}:** " + ", ".join(f"{_cell(k)} {_cell(v)}" for k, v in vt["transitions"].items()))
    if vt.get("overlay_kinds"):
        L.append(f"- **{t['td_overlay']}:** " + ", ".join(_cell(k) for k in vt["overlay_kinds"]))
    tx = vt.get("text") or {}
    if tx.get("cues"):
        L.append(f"- **{t['td_text']}:** {_cell(tx.get('cues'))} cues; " + ", ".join(f"{_cell(k)} {_cell(v)}" for k, v in (tx.get("counts") or {}).items()))
    au = vt.get("audio") or {}
    if au.get("has_audio"):
        bits = [f"{_cell(au['tempo_bpm'])} BPM"] if au.get("tempo_bpm") else []
        bits += [f"voice: {_cell(au['voice'])}"] if au.get("voice") else []
        bits += [f"music source leaning: {_cell(au['music_source_leaning'])} (estimate)"] if au.get("music_source_leaning") else []
        bits += ["cuts on the beat"] if au.get("beat_synced_edit") else []
        L.append(f"- **{t['td_audio']}:** " + "; ".join(bits))
    if vt.get("hook_order"):
        L.append(f"- **{t['td_hooks']}:** {_cell(vt['hook_order'])}")
    if vt.get("repeated_shots"):
        L.append(f"- **{t['td_repeat']}:** " + ", ".join(f"{_cell(r['shots'][0])}~{_cell(r['shots'][1])}" for r in vt["repeated_shots"][:10]))
    L.append("")
    rows = vt.get("timeline") or []
    if rows:
        L += [t["td_cols"], "|---|---|---|---|---|---|"]
        for r in rows[:30]:
            L.append(f"| {_cell(r.get('n'))} | {_cell(r.get('start'))}-{_cell(r.get('end'))} | {_cell(r.get('made_text') or r.get('made'))} "
                     f"{round(float(r.get('confidence') or 0) * 100)}% | "
                     f"{_cell(r.get('camera') or '-')} | {_cell(r.get('transition') or '-')} | {_cell(', '.join(str(o) for o in r.get('overlay') or []) or '-')} |")
        if len(rows) > 30 or (st.get("count") or 0) > 30:
            L.append(f"| ... | {t['td_more']} ({_cell(vt.get('package'))}/VIDEO.md) | | | | |")
        L.append("")
    sigs = vt.get("signals") or []
    if sigs:
        L += [f"**{t['td_signals']}**", ""]
        for x in sigs:
            ev = "; ".join(_cell(e) for e in (x.get("evidence") or []))[:300]
            L.append(f"- **{_cell(x.get('signal'))}** [{_cell(x.get('kind'))}] ({float(x.get('confidence', 0)):.2f}): {ev}" + (f" _{_cell(x.get('note'))}_" if x.get("note") else ""))
        L.append("")
    L += [f"_{t['td_note']}_", ""]
    return L


def _is_count(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _answer_gate(ag: dict, t: dict) -> list:
    """The header of the answer gate with its counts per label; every dynamic string goes through smbf_md."""
    h, lb = ag["header"], ag["header"]["labels"]
    how = t["ag_removed"] if ag.get("mode") == "remove" else t["ag_marked"]
    L = [f"## {t['ag']}", "",
         t["ag_line"].format(sentences=int(h["sentences"]), factual=int(h["factual"]), sup=lb["SUPPORTED-BY-SPAN"], single=lb["SINGLE-SOURCE"],
                             uns=lb["UNSUPPORTED"], how=how, con=lb["CONTESTED"], non=lb["NON-FACTUAL"]), ""]
    unchecked = h.get("unchecked_untagged")
    if _is_count(unchecked):
        L += [t["ag_unchecked"].format(n=unchecked) + (" " + t["ag_unchecked_hint"] if unchecked > 0 else ""), ""]
    first = ", ".join(f"{_cell(g)} {int(n)}" for g, n in (h.get("first_failing_gate") or {}).items() if n)
    if first:
        L += [f"{t['ag_first']}: {first}.", ""]
    ent = _cell(h.get("entailment"))
    note = _cell((ag.get("judges") or {}).get("note") or "") if (ag.get("judges") or {}).get("mode") != "none" else ""
    L += [(ent[:1].upper() + ent[1:]).rstrip(".") + "." + (f" {note}" if note else ""), ""]
    if ag.get("unbacked_verdicts"):
        L += [f"**{t['ag_unbacked']}:** " + ", ".join(_cell(x) for x in ag["unbacked_verdicts"]), ""]
    L += [f"_{_cell(h.get('notice'))}_", ""]
    srcs = ag.get("sources") or []
    if srcs:
        L += [f"{t['ag_sources']}:", "", t["ag_cols"], "|---|---|---|---|"]
        for s in srcs:
            L.append(f"| {_cell(s.get('id'))} | {_url(s.get('url'))} | {_cell(s.get('fetched_at') or '-')} | {_cell(s.get('origin') or '-')} |")
        L.append("")
    return L


def _modules(mods: list, t: dict) -> list:
    L = [f"## {t['modules']}", ""]
    for m in mods:
        L += [f"### {_cell(m.get('module'))}: {t['mod_status']} {_cell(m.get('status'))}", ""]
        d = m.get("data") or {}
        if m.get("module") == "trend" and d.get("label"):
            smp = d.get("sample") or {}
            L += [f"**{t['mod_label']}:** {_cell(d['label'])} ({_cell(smp.get('posts'))} posts, {_cell(smp.get('accounts'))} accounts"
                  + (", low sample" if smp.get("low_sample") else "") + ")", ""]
        sigs = m.get("signals") or []
        if sigs:
            for x in sigs:
                ev = "; ".join(_cell(e) for e in (x.get("evidence") or []))[:300]
                L.append(f"- **{_cell(x.get('kind'))}** ({float(x.get('confidence', 0)):.2f}): {ev}" + (f" _{_cell(x.get('note'))}_" if x.get("note") else ""))
            L.append("")
        else:
            L += [t["mod_none"], ""]
        if d.get("claim_drafts"):
            L += [f"{t['mod_drafts']}: {len(d['claim_drafts'])}", ""]
        if m.get("leads"):
            L += [f"{t['mod_leads']}:", ""] + [f"- {_cell(x.get('label'))}: {_cell(x.get('url_or_plan'), 200)}" for x in m["leads"]] + [""]
        if m.get("limits"):
            L += [f"{t['mod_limits']}:", ""] + [f"- {_cell(x)}" for x in m["limits"]] + [""]
    return L


def render(report: dict, lang: str = "en") -> str:
    errs = validate(report)
    if errs:
        raise ValueError("invalid report: " + "; ".join(errs[:10]))
    t = T.get(lang, T["en"])
    lv = level(report)
    s = report.get("subject") or {}
    head = s.get("title") or s.get("url") or (s.get("text_excerpt") or "")[:80]
    L = [f"# {t['title']}: {_cell(head, 200)}", ""]
    L.append(f"**BULLSHIT LEVEL: {lv['level']} / {LEVEL_MAX}**")
    L.append("")
    L.append(t["meme"])
    L.append("")
    if report.get("status") == "DRAFT":
        L += [f"_{t['draft']}_", ""]
    bits = [(k, s[k]) for k in ("url", "platform", "author_handle", "published", "retrieved", "language") if s.get(k)]
    L += [f"**{t['subject']}:** " + "; ".join(f"{k}: {_cell(v)}" for k, v in bits), ""] if bits else []
    fe = report.get("fetch")
    if fe:
        state = "on" if fe.get("stealth") else "off"
        extra = f" ({_cell(fe['fallback'])})" if fe.get("fallback") else ""
        L += [f"**{t['fetch']}:** stealth: {state}{extra}; backend: {_cell(fe.get('backend'))}" + (f"; source: {_cell(fe.get('source'))}" if fe.get("source") else ""), ""]
    claims = report.get("claims") or []
    L += [f"## {t['claims']}", ""]
    if claims:
        L += [f"| # | {t['claim']} | {t['type']} | {t['verdict']} | {t['confidence']} |", "|---|---|---|---|---|"]
        for c in claims:
            ty = TYPE_PL.get(c["claim_type"], c["claim_type"]) if lang == "pl" else c["claim_type"]
            v = c.get("verdict")
            if v == NOT_A_CLAIM:
                v = f"{NOT_A_CLAIM} ({t['labelled']})"
            elif c.get("researched") is False:
                v = f"{v} ({t['not_researched']})"
            L.append(f"| {_cell(c['id'])} | {_cell(c['text'], 160)} | {_cell(ty)} | {_cell(v)} | {_cell(c.get('confidence') or '-')} |")
        L.append("")
        for c in claims:
            L += [f"### {_cell(c['id'])}: {_cell(c['text'], 200)}", ""]
            if c.get("quote"):
                L.append(f"- {t['quote']}: \"{_cell(c['quote'])}\"" + (f" ({_cell(c['location'])})" if c.get("location") else ""))
            if c.get("rationale"):
                L.append(f"- {t['rationale']}: {_cell(c['rationale'])}")
            ev = c.get("evidence") or []
            if ev:
                L.append(f"- {t['evidence']} ({len(independent_origins(ev))} {t['origins']}):")
                for e in ev:
                    L.append(f"  - [{_cell(e.get('source_type'))}, {_cell(e.get('stance'))}] {_url(e.get('url'))}" + (f" ({_cell(e.get('publisher'))})" if e.get("publisher") else ""))
            if c.get("manipulation"):
                L.append(f"- {t['manipulation']}: " + ", ".join(_cell(m) for m in c["manipulation"]))
            for fc in c.get("fact_checkers") or []:
                L.append(f"- {t['fact_checkers']}: {_cell(fc.get('org'))}: {_cell(fc.get('rating'))} {_url(fc.get('url', ''))}")
            for a in c.get("ai_signals") or []:
                L.append(f"- AI: {_cell(a.get('signal'))} ({float(a['confidence']):.2f})")
            if c.get("hints"):
                L.append(f"- {t['hints']}: " + "; ".join(_cell(h) for h in c["hints"]))
            L.append("")
    else:
        L += [t["none"], ""]

    if report.get("answer_gate"):
        L += _answer_gate(report["answer_gate"], t)

    ce = report.get("cross_exam")
    if ce:
        L += [f"## {t['ce']}", ""]
        who = "; ".join(f"{_cell(j.get('slot'))}: {_cell(j.get('provider'))}/{_cell(j.get('model'))} ({_cell(j.get('family'))})" for j in ce.get("judges") or [])
        if ce["status"] == "VERIFIED":
            L += [f"**VERIFIED**. {t['ce_ok']}", "", f"{t['ce_judges']}: {who}", "", t["ce_cols"], "|---|---|---|---|"]
            for r in ce.get("claims") or []:
                L.append(f"| {_cell(r.get('id'))} | {_cell(r.get('judge_a'))} | {_cell(r.get('judge_b'))} | {_cell(r.get('flag'))} |")
            lv2 = ce.get("levels") or {}
            L += ["", f"{t['ce_levels']}: A {_cell(lv2.get('judge_a'))}, B {_cell(lv2.get('judge_b'))} ({_cell(lv2.get('spread'))})", ""]
        else:
            L += [f"**{_cell(ce['status'])}: {t['ce_not']}.** {t['ce_why']}: {_cell(ce.get('reason'))}", ""]
            if who:
                L += [f"{t['ce_judges']}: {who}", ""]

    def sig_section(title, items, name_key):
        out = [f"## {title}", ""]
        if not items:
            return out + [t["none"], ""]
        for x in items:
            ev = "; ".join(_cell(e) for e in (x.get("evidence") or []))[:300]
            out.append(f"- **{_cell(x.get(name_key))}** ({float(x.get('confidence', 0)):.2f}): {ev}" + (f" _{_cell(x.get('note'))}_" if x.get("note") else ""))
        return out + [""]
    ai_all = report.get("ai_signals") or []
    L += sig_section(t["ai_text"], [x for x in ai_all if x.get("modality") == "text"], "signal")
    L += sig_section(t["ai_media"], [x for x in ai_all if x.get("modality") == "media"], "signal")
    if report.get("media"):
        L += [f"## {t['media']}", ""]
        for md in report["media"]:
            c2 = md.get("c2pa")
            c2 = c2.get("c2pa") if isinstance(c2, dict) else c2
            L.append(f"- **{_cell(md.get('file'))}** ({_cell(md.get('kind') or '-')}): C2PA: {_cell(c2 or '-')}; exiftool: {_cell(md.get('exif_status') or '-')}"
                     + (f"; {_cell('; '.join(str(n) for n in md.get('notes') or []))}" if md.get("notes") else ""))
        L.append("")
    if report.get("video_teardown"):
        L += _teardown(report["video_teardown"], t)
    if report.get("influencer_rating"):
        import smbf_rating
        L += smbf_rating.render(report["influencer_rating"], lang=lang).splitlines() + [""]
    L += sig_section(t["account"], report.get("account_signals") or [], "kind")
    L += sig_section(t["coord"], report.get("coordination") or [], "kind")
    if report.get("modules"):
        L += _modules(report["modules"], t)
    L += [f"## {t['domains']}", "", POSTER_IP.get(lang, POSTER_IP["en"]), ""]
    for d in report.get("domains") or []:
        r = {**(d.get("whois") or {}), **{k: v for k, v in (d.get("rdap") or {}).items() if v}}
        hosts = ", ".join(f"{h.get('ip')} {h.get('asn') or ''} {h.get('network') or ''}".strip() for h in d.get("hosting") or [])
        L.append(f"- **{_cell(d.get('domain'))}**: registrar {_cell(r.get('registrar') or '-')}, registered {_cell(r.get('registered') or '-')}"
                 + (f", hosting {_cell(hosts)}" if hosts else "") + (f", flags: {_cell('; '.join(str(f) for f in d.get('flags') or []))}" if d.get("flags") else ""))
    if report.get("domains"):
        L.append("")
    hs = report.get("handles") or []
    if hs:
        L += [f"## {t['handles']}", ""]
        for h in hs:
            L.append(f"- @{_cell(h.get('handle'))}: " + (", ".join(f"{_cell(x.get('site'))} {_url(x.get('url'))}" for x in h.get("sites_found") or []) or t["none"]))
        L.append("")
    L += [f"## {t['parts']}", "", f"| {t['part']} | {t['points']} | {t['evidence']} |", "|---|---|---|"]
    for p in lv["parts"]:
        L.append(f"| {_cell(p['part'])} | {_cell(p['points'])} | {_cell('; '.join(str(e) for e in p['evidence']), 300)} |")
    L.append(f"| **BULLSHIT LEVEL** | **{lv['level']} / {LEVEL_MAX}** | |")
    L.append("")
    if lv["notes"]:
        L += [f"## {t['notes']}", ""] + [f"- {_cell(n)}" for n in lv["notes"]] + [""]
    if report.get("red_flags"):
        L += [f"## {t['red_flags']}", ""] + [f"- {_cell(x)}" for x in report["red_flags"]] + [""]
    if report.get("limitations"):
        L += [f"## {t['limitations']}", ""] + [f"- {_cell(x)}" for x in report["limitations"]] + [""]
    return "\n".join(L).rstrip() + "\n"
