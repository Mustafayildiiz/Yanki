"""Yankı demo arayüzü (UI-01, UI-03..06).

Çalıştırma (API açıkken)::

    streamlit run yanki/ui/streamlit_app.py

Sayfadan gelen metin yalnızca ``st.text`` ile yazılır. Markdown yorumlayan
bileşenlere hiç verilmez: kaçışlansa bile çıplak adresler bağlantıya dönüşür.

Sonuç sayfası ``?scan=<kimlik>`` adresiyle yeniden açılır.
"""

from __future__ import annotations

import base64
import html
import re
from typing import Any

import streamlit as st

from yanki.ui.client import ApiClient, ApiError
from yanki.ui.text import (
    MODULES,
    REASONS,
    SEVERITIES,
    TYPES,
    number,
    source,
    stage_fraction,
)

_SCAN_ID = re.compile(r"[0-9a-f]{32}")


def _set_language() -> None:
    """Streamlit sayfayı ``lang="en"`` ile sunar; arayüz Türkçedir (WCAG 3.1.1)."""
    st.html(
        "<script>document.documentElement.lang = 'tr';</script>",
        unsafe_allow_javascript=True,
    )


@st.cache_data(max_entries=64, show_spinner=False)
def _file(base: str, scan_id: str, kind: str, name: str) -> bytes:
    client = ApiClient(base)
    if kind == "report":
        return client.report(scan_id, name)
    return client.evidence(scan_id, name)


@st.fragment(run_every=1.0)
def _progress(client: ApiClient, scan_id: str) -> None:
    """Uzun taramada ilerleme (UI-04)."""
    try:
        scan = client.scan(scan_id)
    except ApiError as exc:
        _error("İlerleme alınamadı.", exc)
        return
    if scan["status"] in ("done", "failed"):
        st.rerun(scope="app")
    fraction, label = stage_fraction(scan["progress"])
    st.progress(fraction, text=f"Tarama sürüyor. {label}")


def _score_panel(scan: dict[str, Any]) -> None:
    st.subheader("Puan", anchor=False)
    score = scan["score"]
    if not score or score["overall"] is None:
        st.write("Genel puan hesaplanamadı.")
        return
    st.metric("Genel puan", f"{number(score['overall'])} / 100")
    if score["capped"]:
        st.write(
            f"Kritik bulgu olduğu için puana {number(score['critical_cap'])} tavanı uygulandı. "
            f"Tavansız değer: {number(score['uncapped'])}."
        )
    st.table(
        [
            {
                "Modül": MODULES[m["module"]],
                "Alt puan": number(m["score"])
                if m["score"] is not None
                else f"puan yok: {REASONS.get(m['reason'], m['reason'])}",
                "Ağırlık": f"%{score['module_weights'][m['module']] * 100:g}",
                "Kesin bulgu": str(m["findings"]),
                "Elle incele": str(m["needs_review"]),
            }
            for m in score["modules"]
        ]
    )


def _downloads(client: ApiClient, scan_id: str) -> None:
    columns = st.columns(3)
    for column, (fmt, mime) in zip(
        columns,
        (("json", "application/json"), ("html", "text/html"), ("pdf", "application/pdf")),
        strict=True,
    ):
        try:
            data = _file(client.base, scan_id, "report", fmt)
        except ApiError as exc:
            column.text(str(exc))
            continue
        column.download_button(
            f"{fmt.upper()} raporunu indir",
            data,
            file_name=f"yanki-{scan_id[:8]}.{fmt}",
            mime=mime,
            on_click="ignore",
        )


def _field(label: str, value: object) -> None:
    st.write(f"**{label}**")
    st.text(str(value))


def _heading(level: int, text: str) -> None:
    """Bağlantı simgesi olmayan başlık.

    ``st.markdown`` başlıklarına yalnızca fareyle görünen bir bağlantı ekler;
    klavyeyle odaklanınca görünmez (WCAG 2.4.7).
    """
    st.html(f"<h{level}>{html.escape(text)}</h{level}>")


def _error(title: str, detail: object = None) -> None:
    """Başlık bizim metnimizdir; ayrıntı düz metin yazılır."""
    st.error(title)
    if detail is not None:
        st.text(str(detail))


def _screenshot(client: ApiClient, scan_id: str, finding: dict[str, Any]) -> None:
    path = finding["evidence"].get("screenshot")
    if not path:
        return
    try:
        data = _file(client.base, scan_id, "evidence", path)
    except ApiError as exc:
        st.text(str(exc))
        return
    # st.image anlamlı bir alt metin vermiyor; görsel kendi alt metniyle yazılır.
    alt = html.escape(f"{finding['id']} bulgusundaki öğenin ekran görüntüsü", quote=True)
    encoded = base64.b64encode(data).decode("ascii")
    st.html(
        f'<img src="data:image/png;base64,{encoded}" alt="{alt}" '
        'style="max-width:100%;height:auto;border:1px solid #767676">'
    )


def _finding(client: ApiClient, scan_id: str, finding: dict[str, Any]) -> None:
    """Bulgu ve kanıtı (UI-03)."""
    with st.container(border=True):
        # Başlıkta yalnızca aracın kendi metni vardır; seçici aşağıda düz metindir.
        _heading(4, f"{SEVERITIES[finding['severity']]}: {finding['rule']} ({finding['id']})")
        st.write(f"Kaynak: {source(finding)}")
        st.write(f"Güven skoru: {number(finding['confidence'], 2)}")
        wcag = ", ".join(finding["wcag"]) or "doğrudan karşılığı yok"
        st.write(f"WCAG ölçütü: {wcag}")
        _field("Öğe seçicisi", finding["selector"])
        _field("Öneri", finding["recommendation"])
        evidence = finding["evidence"]
        for key, label in (
            ("alt", "Alt metin"),
            ("alt_translated", "Çeviri (İngilizce)"),
            ("caption", "Modelin görsel açıklaması"),
            ("html", "Öğenin HTML parçası"),
        ):
            if evidence.get(key) is not None:
                _field(label, evidence[key] or "(boş)")
        scores = [
            f"{label}: {number(evidence[key], 2)}"
            for key, label in (("similarity", "Uyum skoru"), ("e5", "E5"), ("clip", "CLIP"))
            if evidence.get(key) is not None
        ]
        if scores:
            st.write("; ".join(scores))
        if evidence.get("steps"):
            st.write("**Klavye adımları**")
            st.text(
                "\n".join(
                    f"{s['n']}. {s['key']} → {s['selector'] or 'belge dışı'}"
                    + (f" ({s['name']})" if s.get("name") else "")
                    for s in evidence["steps"]
                )
            )
        _screenshot(client, scan_id, finding)


def _findings(client: ApiClient, scan_id: str, findings: list[dict[str, Any]]) -> None:
    st.subheader("Bulgular", anchor=False)
    st.write("**Ciddiyete göre göster**")
    severities = {
        key
        for column, (key, label) in zip(st.columns(4), SEVERITIES.items(), strict=True)
        if column.checkbox(label, value=True, key=f"ciddiyet-{key}")
    }
    st.write("**Türe göre göster**")
    types = {
        key
        for column, (key, label) in zip(st.columns(3), TYPES.items(), strict=True)
        if column.checkbox(label, value=True, key=f"tur-{key}")
    }
    order = list(SEVERITIES)
    shown = sorted(
        (f for f in findings if f["severity"] in severities and f["type"] in types),
        key=lambda f: (order.index(f["severity"]), f["id"]),
    )
    st.write(f"{len(findings)} bulgunun {len(shown)} tanesi gösteriliyor.")
    for review, title in ((False, "Kesin bulgular"), (True, "Elle incelenecek bulgular")):
        group = [f for f in shown if f["needs_review"] is review]
        _heading(3, f"{title} ({len(group)})")
        if review:
            st.write("Aracın emin olmadığı sonuçlar. Puana girmez; bir kişi doğrulamalıdır.")
        for finding in group:
            _finding(client, scan_id, finding)


def main() -> None:
    st.set_page_config(page_title="Yankı erişilebilirlik denetimi")
    _set_language()
    st.title("Yankı erişilebilirlik denetimi", anchor=False)
    try:
        client = ApiClient()
    except ApiError as exc:
        _error("Arayüz yapılandırması geçersiz.", exc)
        return

    with st.form("tara"):
        url = st.text_input("Sayfa adresi (http ya da https)", max_chars=2048)
        submitted = st.form_submit_button("Tara")
    if submitted:
        try:
            st.query_params["scan"] = client.create_scan(url.strip())
        except ApiError as exc:
            _error("Tarama başlatılamadı.", exc)
            return

    scan_id = st.query_params.get("scan", "")
    if not _SCAN_ID.fullmatch(scan_id):
        return
    try:
        scan = client.scan(scan_id)
        if scan["status"] in ("queued", "running"):
            _progress(client, scan_id)
            return
        st.subheader("Sonuç", anchor=False)
        st.text(scan["url"])
        if scan["status"] == "failed":
            _error("Tarama yapılamadı.", scan["error"]["message"])
            return
        _score_panel(scan)
        _downloads(client, scan_id)
        if scan["warnings"]:
            st.warning(f"Tarama {len(scan['warnings'])} uyarı verdi.")
            st.text("\n".join(scan["warnings"]))
        _findings(client, scan_id, client.findings(scan_id))
    except ApiError as exc:
        _error("Sonuç alınamadı.", exc)


main()
