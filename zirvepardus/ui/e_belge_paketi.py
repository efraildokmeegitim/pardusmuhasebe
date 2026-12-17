"""Zirve(M) e-Fatura, e-Arşiv, e-Gider Pusulası, e-Müstahsil ve e-SMM Gönderim Paketi (1:1 Zirve Masaüstü)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from html import escape
from typing import Any

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import HtmlReportDialog, build_report_html, export_table_to_csv
from zirvepardus.ui.zirve_classic_theme import apply_zirve_classic_to_widget, zirve_metal_btn
from zirvepardus.ui.zirve_finansman_dialogs import (
    ZIRVE_FORM_DIALOG_QSS,
    _load_kv_json,
    _save_kv_json,
)

_MOD_INFO = {
    "EFATURA": {"ad": "e-Fatura", "seri": "ZRV"},
    "EARSIV": {"ad": "e-Arşiv Fatura", "seri": "ZEA"},
    "EGIDER": {"ad": "e-Gider Pusulası", "seri": "ZGP"},
    "EMUSTAHSIL": {"ad": "e-Müstahsil Makbuzu", "seri": "ZMM"},
    "ESMM": {"ad": "e-SMM", "seri": "ZSM"},
}


class ZirveEBelgePaketiDialog(QtWidgets.QDialog):
    """Zirve(M) (e-Fatura / e-Arşiv / e-Gider / e-Müstahsil / e-SMM) Paketi V."""

    _COLS = [
        "",
        "Tarih",
        "Durum Kodu",
        "Yerel Evrak No",
        "Gib Evrak No",
        "Cari Unvanı",
        "Şube No",
        "Belge / Senaryo",
        "Fatura Tutarı",
        "Para Birimi",
        "KDV / Stopaj",
        "Genel Toplam",
    ]

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        mod: str = "EFATURA",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = firma_id
        self.mod = mod.upper() if mod.upper() in _MOD_INFO else "EFATURA"
        self.firma = self.repo.get_firma(self.firma_id) or {}
        self._kv_durum = f"zirve_ebelge_durum_{self.firma_id}"
        self._kv_gelen = f"zirve_ebelge_gelen_{self.firma_id}"
        self._kv_ayar = f"zirve_ebelge_ayar_{self.firma_id}"

        mod_ad = _MOD_INFO[self.mod]["ad"]
        self.setWindowTitle(
            f"Zirve(M) ({mod_ad} -) paketi V.  —  {self.firma.get('unvan', '')}  ({date.today().year})"
        )
        self.setMinimumSize(1180, 680)
        self.setStyleSheet(ZIRVE_FORM_DIALOG_QSS)

        self._build_ui()
        self.refresh_all()

    def _load_durumlar(self) -> dict[str, dict[str, Any]]:
        d = _load_kv_json(self.repo, self._kv_durum, {})
        return d if isinstance(d, dict) else {}

    def _save_durumlar(self, data: dict[str, dict[str, Any]]) -> None:
        _save_kv_json(self.repo, self._kv_durum, data)

    def _load_gelen(self) -> list[dict[str, Any]]:
        d = _load_kv_json(self.repo, self._kv_gelen, [])
        return d if isinstance(d, list) else []

    def _save_gelen(self, data: list[dict[str, Any]]) -> None:
        _save_kv_json(self.repo, self._kv_gelen, data)

    def _load_ayar(self) -> dict[str, str]:
        varsayilan = {
            "EFATURA": "ZRV",
            "EARSIV": "ZEA",
            "EGIDER": "ZGP",
            "EMUSTAHSIL": "ZMM",
            "ESMM": "ZSM",
            "senaryo": "TEMELFATURA",
        }
        d = _load_kv_json(self.repo, self._kv_ayar, varsayilan)
        if isinstance(d, dict):
            varsayilan.update({str(k): str(v) for k, v in d.items()})
        return varsayilan

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        mod_ad = _MOD_INFO[self.mod]["ad"]
        self.main_tabs = QtWidgets.QTabWidget()
        root.addWidget(self.main_tabs, 1)

        # ------------------------------------------------------------------
        # SEKME 1: Gönderilen <Belge> İşlemleri
        # ------------------------------------------------------------------
        tab_gond = QtWidgets.QWidget()
        tgl = QtWidgets.QVBoxLayout(tab_gond)
        tgl.setContentsMargins(6, 6, 6, 6)
        tgl.setSpacing(6)

        self.sub_tabs = QtWidgets.QTabWidget()
        tgl.addWidget(self.sub_tabs, 1)

        # Alt Sekme 1.1: Gönderilecek ve İşlenen Faturalar
        p_gon = QtWidgets.QWidget()
        pgl = QtWidgets.QVBoxLayout(p_gon)
        pgl.setContentsMargins(4, 4, 4, 4)
        pgl.setSpacing(4)

        flt = QtWidgets.QHBoxLayout()
        flt.setSpacing(6)
        flt.addWidget(QtWidgets.QLabel("Evrak Tarihi:"))
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(date.today().year, 1, 1))
        self.dt_bas.setCalendarPopup(True)
        self.dt_bas.setDisplayFormat("dd.MM.yyyy")
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate(date.today().year, 12, 31))
        self.dt_bit.setCalendarPopup(True)
        self.dt_bit.setDisplayFormat("dd.MM.yyyy")
        flt.addWidget(self.dt_bas)
        flt.addWidget(self.dt_bit)

        flt.addWidget(QtWidgets.QLabel("Cari Ünvan:"))
        self.ed_cari = QtWidgets.QLineEdit()
        self.ed_cari.setMaximumWidth(150)
        flt.addWidget(self.ed_cari)

        flt.addWidget(QtWidgets.QLabel("Yerel Evrak No:"))
        self.ed_yerel_no = QtWidgets.QLineEdit()
        self.ed_yerel_no.setMaximumWidth(110)
        flt.addWidget(self.ed_yerel_no)

        flt.addWidget(QtWidgets.QLabel("GİB Evrak No:"))
        self.ed_gib_no = QtWidgets.QLineEdit()
        self.ed_gib_no.setMaximumWidth(120)
        flt.addWidget(self.ed_gib_no)

        self.btn_filtrele = zirve_metal_btn("Filtrele", min_h=24)
        self.btn_temizle = zirve_metal_btn("Filtre Temizle", min_h=24)
        self.btn_gonder_gib = zirve_metal_btn("Seçilenleri Gönder (GİB)", min_h=24, primary_blue=True)
        self.btn_excel = zirve_metal_btn("Excel", min_h=24)

        self.btn_filtrele.clicked.connect(self.refresh_all)
        self.btn_temizle.clicked.connect(self._clear_filters)
        self.btn_gonder_gib.clicked.connect(lambda: self.gonder_secilenler())
        self.btn_excel.clicked.connect(
            lambda: export_table_to_csv(self, self.tbl_gonderilecek, "ebelge_gonderilecek.csv")
        )

        flt.addWidget(self.btn_filtrele)
        flt.addWidget(self.btn_temizle)
        flt.addWidget(self.btn_gonder_gib)
        flt.addWidget(self.btn_excel)
        pgl.addLayout(flt)

        self.lbl_sayac = QtWidgets.QLabel("Toplam : 0 / Seçilen : 0")
        self.lbl_sayac.setStyleSheet("font-weight:bold; color:#0F2942;")
        pgl.addWidget(self.lbl_sayac)

        self.tbl_gonderilecek = self._make_belge_table()
        pgl.addWidget(self.tbl_gonderilecek, 1)
        self.sub_tabs.addTab(p_gon, "Gönderilecek ve İşlenen Faturalar")

        # Alt Sekme 1.2: Onay Bekleyenler
        p_onay = QtWidgets.QWidget()
        pol = QtWidgets.QVBoxLayout(p_onay)
        pol.setContentsMargins(4, 4, 4, 4)
        o_bar = QtWidgets.QHBoxLayout()
        self.btn_onay_kabul = zirve_metal_btn("Kabul Et (Simüle)", min_h=24, primary_blue=True)
        self.btn_onay_red = zirve_metal_btn("Reddet", text_color="#8B0000", min_h=24)
        self.btn_onay_kabul.clicked.connect(lambda: self.onayla_secili(True))
        self.btn_onay_red.clicked.connect(lambda: self.onayla_secili(False))
        o_bar.addWidget(self.btn_onay_kabul)
        o_bar.addWidget(self.btn_onay_red)
        o_bar.addStretch(1)
        pol.addLayout(o_bar)
        self.tbl_onay_bekleyen = self._make_belge_table()
        pol.addWidget(self.tbl_onay_bekleyen, 1)
        self.sub_tabs.addTab(p_onay, "Onay Bekleyenler")

        # Alt Sekme 1.3: Gönderilenler
        p_sent = QtWidgets.QWidget()
        psl = QtWidgets.QVBoxLayout(p_sent)
        psl.setContentsMargins(4, 4, 4, 4)
        s_bar = QtWidgets.QHBoxLayout()
        self.btn_eposta = zirve_metal_btn("E-Posta Gönder", min_h=24)
        self.btn_iptal_et = zirve_metal_btn("İptal Et", text_color="#8B0000", min_h=24)
        self.btn_ubl_xml = zirve_metal_btn("UBL XML İndir", min_h=24)
        self.btn_eposta.clicked.connect(self._send_email_info)
        self.btn_iptal_et.clicked.connect(self.iptal_et_secili)
        self.btn_ubl_xml.clicked.connect(self._export_selected_ubl_xml)
        s_bar.addWidget(self.btn_eposta)
        s_bar.addWidget(self.btn_iptal_et)
        s_bar.addWidget(self.btn_ubl_xml)
        s_bar.addStretch(1)
        psl.addLayout(s_bar)
        self.tbl_gonderilenler = self._make_belge_table()
        psl.addWidget(self.tbl_gonderilenler, 1)
        self.sub_tabs.addTab(p_sent, "Gönderilenler")

        self.main_tabs.addTab(tab_gond, f"Gönderilen {mod_ad} İşlemleri")

        # ------------------------------------------------------------------
        # SEKME 2: Gelen e-Fatura İşlemleri
        # ------------------------------------------------------------------
        tab_gel = QtWidgets.QWidget()
        gl = QtWidgets.QVBoxLayout(tab_gel)
        gl.setContentsMargins(6, 6, 6, 6)
        g_bar = QtWidgets.QHBoxLayout()
        self.btn_gelen_sorgula = zirve_metal_btn("Gelen Faturaları Sorgula / Al", min_h=24, primary_blue=True)
        self.btn_gelen_kabul = zirve_metal_btn("Kabul Et", min_h=24)
        self.btn_gelen_red = zirve_metal_btn("Reddet", text_color="#8B0000", min_h=24)
        self.btn_gelen_aktar = zirve_metal_btn("Alış Faturasına Aktar", text_color="#0F5132", min_h=24)
        self.btn_gelen_sorgula.clicked.connect(self.gelen_faturalari_sorgula)
        self.btn_gelen_kabul.clicked.connect(lambda: self._gelen_karar("KABUL"))
        self.btn_gelen_red.clicked.connect(lambda: self._gelen_karar("RED"))
        self.btn_gelen_aktar.clicked.connect(self.gelen_faturayi_alisa_aktar)
        g_bar.addWidget(self.btn_gelen_sorgula)
        g_bar.addWidget(self.btn_gelen_kabul)
        g_bar.addWidget(self.btn_gelen_red)
        g_bar.addWidget(self.btn_gelen_aktar)
        g_bar.addStretch(1)
        gl.addLayout(g_bar)

        self.tbl_gelen = self._make_belge_table()
        gl.addWidget(self.tbl_gelen, 1)
        self.main_tabs.addTab(tab_gel, "Gelen e-Fatura İşlemleri")

        # ------------------------------------------------------------------
        # SEKME 3: e-Fatura Kayıtlı Kullanıcı Listesi
        # ------------------------------------------------------------------
        tab_usr = QtWidgets.QWidget()
        ul = QtWidgets.QVBoxLayout(tab_usr)
        ul.setContentsMargins(6, 6, 6, 6)
        u_bar = QtWidgets.QHBoxLayout()
        u_bar.addWidget(QtWidgets.QLabel("<b>GİB Kayıtlı e-Fatura / e-İrsaliye Mükellef Listesi</b>"))
        u_bar.addStretch(1)
        self.btn_userlist_guncelle = zirve_metal_btn("GİB Listesini Güncelle", min_h=24, primary_blue=True)
        self.btn_userlist_guncelle.clicked.connect(self.refresh_userlist)
        u_bar.addWidget(self.btn_userlist_guncelle)
        ul.addLayout(u_bar)

        self.tbl_userlist = QtWidgets.QTableWidget(0, 5)
        self.tbl_userlist.setHorizontalHeaderLabels([
            "VKN / TCKN", "Ünvan", "e-Fatura Mükellefi", "e-İrsaliye", "PK Etiketi"
        ])
        self.tbl_userlist.verticalHeader().setVisible(False)
        self.tbl_userlist.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_userlist.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_userlist.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tbl_userlist.setStyleSheet(
            "QTableWidget { background:#FFFFFF; gridline-color:#CBD5E1; }"
            "QHeaderView::section { background:#1F4E79; color:#FFFFFF; font-weight:bold; padding:4px; }"
        )
        ul.addWidget(self.tbl_userlist, 1)
        self.main_tabs.addTab(tab_usr, "e-Fatura Kayıtlı Kullanıcı Listesi")

        # ------------------------------------------------------------------
        # SEKME 4: Ayarlar
        # ------------------------------------------------------------------
        tab_ay = QtWidgets.QWidget()
        al = QtWidgets.QVBoxLayout(tab_ay)
        al.setContentsMargins(10, 10, 10, 10)
        grp_ay = QtWidgets.QGroupBox("Belge Seri Önekleri ve GİB Senaryo Ayarları")
        agl = QtWidgets.QGridLayout(grp_ay)
        agl.setSpacing(8)
        ayar = self._load_ayar()
        self.ed_seri_efat = QtWidgets.QLineEdit(ayar["EFATURA"])
        self.ed_seri_earsiv = QtWidgets.QLineEdit(ayar["EARSIV"])
        self.ed_seri_egider = QtWidgets.QLineEdit(ayar["EGIDER"])
        self.ed_seri_emustahsil = QtWidgets.QLineEdit(ayar["EMUSTAHSIL"])
        self.ed_seri_esmm = QtWidgets.QLineEdit(ayar["ESMM"])
        self.cmb_varsayilan_senaryo = QtWidgets.QComboBox()
        self.cmb_varsayilan_senaryo.addItems(["TEMELFATURA", "TICARIFATURA"])
        self.cmb_varsayilan_senaryo.setCurrentText(ayar["senaryo"])

        agl.addWidget(QtWidgets.QLabel("e-Fatura Seri Öneki:"), 0, 0)
        agl.addWidget(self.ed_seri_efat, 0, 1)
        agl.addWidget(QtWidgets.QLabel("e-Arşiv Seri Öneki:"), 1, 0)
        agl.addWidget(self.ed_seri_earsiv, 1, 1)
        agl.addWidget(QtWidgets.QLabel("e-Gider Pusulası Seri:"), 2, 0)
        agl.addWidget(self.ed_seri_egider, 2, 1)
        agl.addWidget(QtWidgets.QLabel("e-Müstahsil Seri:"), 3, 0)
        agl.addWidget(self.ed_seri_emustahsil, 3, 1)
        agl.addWidget(QtWidgets.QLabel("e-SMM Seri Öneki:"), 4, 0)
        agl.addWidget(self.ed_seri_esmm, 4, 1)
        agl.addWidget(QtWidgets.QLabel("Varsayılan Senaryo:"), 5, 0)
        agl.addWidget(self.cmb_varsayilan_senaryo, 5, 1)

        self.btn_ayar_kaydet = zirve_metal_btn("Ayarları Kaydet", min_h=26, primary_blue=True)
        self.btn_ayar_kaydet.clicked.connect(self._save_ayar_form)
        agl.addWidget(self.btn_ayar_kaydet, 6, 1)
        al.addWidget(grp_ay)
        al.addStretch(1)
        self.main_tabs.addTab(tab_ay, "Ayarlar")

        # ------------------------------------------------------------------
        # Alt Şerit: Büyük Fatura Göster & Kapat
        # ------------------------------------------------------------------
        bot = QtWidgets.QHBoxLayout()
        self.lbl_mod_ozet = QtWidgets.QLabel(f"Aktif Modül: {mod_ad}  |  Eğitim / GİB Simülasyon Modu")
        self.lbl_mod_ozet.setStyleSheet("font-weight:bold; color:#475569;")
        bot.addWidget(self.lbl_mod_ozet)
        bot.addStretch(1)
        self.btn_fatura_goster = zirve_metal_btn("Fatura Göster", min_h=30, primary_blue=True)
        self.btn_fatura_goster.setMinimumWidth(140)
        self.btn_fatura_goster.clicked.connect(self.preview_selected_belge)
        self.btn_kapat = zirve_metal_btn("Kapat (Esc)", text_color="#8B0000", min_h=30)
        self.btn_kapat.clicked.connect(self.accept)
        bot.addWidget(self.btn_fatura_goster)
        bot.addWidget(self.btn_kapat)
        root.addLayout(bot)

        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self, activated=self.accept)
        apply_zirve_classic_to_widget(self, primary_table=self.tbl_gonderilecek)

    def _make_belge_table(self) -> QtWidgets.QTableWidget:
        tbl = QtWidgets.QTableWidget(0, len(self._COLS))
        tbl.setHorizontalHeaderLabels(self._COLS)
        tbl.verticalHeader().setVisible(False)
        tbl.verticalHeader().setDefaultSectionSize(22)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setAlternatingRowColors(True)
        tbl.setStyleSheet(
            "QTableWidget { background:#FFFFFF; alternate-background-color:#F8FAFC; gridline-color:#CBD5E1; border:1px solid #94A3B8; }"
            "QHeaderView::section { background:#1F4E79; color:#FFFFFF; font-weight:bold; padding:4px; border:1px solid #163A5A; }"
        )
        tbl.setColumnWidth(0, 32)
        tbl.setColumnWidth(1, 90)
        tbl.setColumnWidth(2, 130)
        tbl.setColumnWidth(3, 120)
        tbl.setColumnWidth(4, 145)
        tbl.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Stretch)
        tbl.setColumnWidth(6, 70)
        tbl.setColumnWidth(7, 120)
        tbl.setColumnWidth(8, 100)
        tbl.setColumnWidth(9, 75)
        tbl.setColumnWidth(10, 95)
        tbl.setColumnWidth(11, 105)
        return tbl

    def _clear_filters(self) -> None:
        self.ed_cari.clear()
        self.ed_yerel_no.clear()
        self.ed_gib_no.clear()
        self.refresh_all()

    def _collect_local_belgeler(self) -> list[dict[str, Any]]:
        durumlar = self._load_durumlar()
        out: list[dict[str, Any]] = []

        if self.mod in ("EFATURA", "EARSIV"):
            faturalar = self.repo.list_faturalar(self.firma_id)
            for f in faturalar:
                fid = int(f.get("id") or 0)
                key = f"FAT_{fid}"
                st = durumlar.get(key, {})
                tur = str(f.get("fatura_turu") or "SATIS")
                if tur.startswith("ALIS"):
                    continue
                out.append({
                    "key": key,
                    "kaynak_id": fid,
                    "tarih": str(f.get("tarih") or ""),
                    "durum_kodu": str(st.get("durum_kodu") or "TASLAK (Gönderilmedi)"),
                    "yerel_no": str(f.get("fatura_no") or f"FAT-{fid}"),
                    "gib_no": str(st.get("gib_no") or ""),
                    "cari": str(f.get("cari_unvan") or ""),
                    "sube": "01",
                    "senaryo": str(st.get("senaryo") or ("EARSIV" if self.mod == "EARSIV" else "TEMELFATURA")),
                    "matrah": float(f.get("ara_toplam") or f.get("net_tutar") or 0.0),
                    "doviz": str(f.get("para_birimi") or "TL"),
                    "kdv": float(f.get("kdv_toplam") or 0.0),
                    "toplam": float(f.get("genel_toplam") or 0.0),
                    "ettn": str(st.get("ettn") or ""),
                    "durum": str(st.get("durum") or "TASLAK"),
                })
        elif self.mod == "EGIDER":
            for g in self.repo.list_gider_pusulalari(self.firma_id):
                gid = int(g.get("id") or 0)
                key = f"GIDER_{gid}"
                st = durumlar.get(key, {})
                out.append({
                    "key": key,
                    "kaynak_id": gid,
                    "tarih": str(g.get("tarih") or ""),
                    "durum_kodu": str(st.get("durum_kodu") or "TASLAK (Gönderilmedi)"),
                    "yerel_no": str(g.get("belge_no") or f"GP-{gid}"),
                    "gib_no": str(st.get("gib_no") or ""),
                    "cari": str(g.get("kisi_unvan") or g.get("cari_unvan") or ""),
                    "sube": "01",
                    "senaryo": "E-GİDER PUSULASI",
                    "matrah": float(g.get("brut_tutar") or 0.0),
                    "doviz": "TL",
                    "kdv": float(g.get("stopaj_tutari") or 0.0),
                    "toplam": float(g.get("net_tutar") or g.get("brut_tutar") or 0.0),
                    "ettn": str(st.get("ettn") or ""),
                    "durum": str(st.get("durum") or "TASLAK"),
                })
        elif self.mod == "EMUSTAHSIL":
            for m in self.repo.list_mustahsil_makbuzlari(self.firma_id):
                mid = int(m.get("id") or 0)
                key = f"MUSTAHSIL_{mid}"
                st = durumlar.get(key, {})
                out.append({
                    "key": key,
                    "kaynak_id": mid,
                    "tarih": str(m.get("tarih") or ""),
                    "durum_kodu": str(st.get("durum_kodu") or "TASLAK (Gönderilmedi)"),
                    "yerel_no": str(m.get("belge_no") or f"MM-{mid}"),
                    "gib_no": str(st.get("gib_no") or ""),
                    "cari": str(m.get("uretici_unvan") or ""),
                    "sube": "01",
                    "senaryo": "E-MÜSTAHSİL",
                    "matrah": float(m.get("brut_tutar") or 0.0),
                    "doviz": "TL",
                    "kdv": float(m.get("stopaj_tutari") or 0.0),
                    "toplam": float(m.get("net_tutar") or m.get("brut_tutar") or 0.0),
                    "ettn": str(st.get("ettn") or ""),
                    "durum": str(st.get("durum") or "TASLAK"),
                })
        return out

    def refresh_all(self) -> None:
        all_rows = self._collect_local_belgeler()
        cari_q = self.ed_cari.text().strip().lower()
        yerel_q = self.ed_yerel_no.text().strip().lower()
        gib_q = self.ed_gib_no.text().strip().lower()

        gonderilecek: list[dict[str, Any]] = []
        onay_bekleyen: list[dict[str, Any]] = []
        gonderilen: list[dict[str, Any]] = []

        for r in all_rows:
            if cari_q and cari_q not in r["cari"].lower():
                continue
            if yerel_q and yerel_q not in r["yerel_no"].lower():
                continue
            if gib_q and gib_q not in r["gib_no"].lower():
                continue
            durum = r["durum"]
            if durum == "TASLAK":
                gonderilecek.append(r)
            elif durum == "ONAY_BEKLIYOR":
                onay_bekleyen.append(r)
            else:
                gonderilen.append(r)

        self._fill_table(self.tbl_gonderilecek, gonderilecek, checkable=True)
        self._fill_table(self.tbl_onay_bekleyen, onay_bekleyen, checkable=False)
        self._fill_table(self.tbl_gonderilenler, gonderilen, checkable=False)
        self.lbl_sayac.setText(f"Toplam : {len(gonderilecek)} / Seçilen : 0")

        self._fill_table(self.tbl_gelen, self._load_gelen(), checkable=False)
        self.refresh_userlist()

    def _fill_table(self, tbl: QtWidgets.QTableWidget, rows: list[dict[str, Any]], checkable: bool) -> None:
        tbl.setRowCount(len(rows))
        for r_i, rec in enumerate(rows):
            it_chk = QtWidgets.QTableWidgetItem("")
            it_chk.setData(QtCore.Qt.UserRole, rec)
            if checkable:
                it_chk.setFlags(it_chk.flags() | QtCore.Qt.ItemIsUserCheckable)
                it_chk.setCheckState(QtCore.Qt.Unchecked)
            tbl.setItem(r_i, 0, it_chk)

            vals = [
                rec.get("tarih", ""),
                rec.get("durum_kodu", ""),
                rec.get("yerel_no", ""),
                rec.get("gib_no", ""),
                rec.get("cari", ""),
                rec.get("sube", "01"),
                rec.get("senaryo", ""),
                fmt_money(float(rec.get("matrah") or 0.0)),
                rec.get("doviz", "TL"),
                fmt_money(float(rec.get("kdv") or 0.0)),
                fmt_money(float(rec.get("toplam") or 0.0)),
            ]
            for c_i, v in enumerate(vals, start=1):
                it = QtWidgets.QTableWidgetItem(str(v))
                if c_i in (1, 6, 9):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                elif c_i in (8, 10, 11):
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                if rec.get("durum") == "GONDERILDI":
                    it.setForeground(QtGui.QColor("#15803D"))
                elif rec.get("durum") in ("IPTAL", "REDDEDILDI"):
                    it.setForeground(QtGui.QColor("#B91C1C"))
                tbl.setItem(r_i, c_i, it)
        if rows:
            tbl.selectRow(0)

    def refresh_userlist(self) -> None:
        cariler = self.repo.list_cariler(self.firma_id)
        self.tbl_userlist.setRowCount(len(cariler))
        for r_i, c in enumerate(cariler):
            vkn = str(c.get("vergi_no") or "")
            efat = "Evet" if len(vkn) == 10 else "Hayır"
            pk = f"urn:mail:defaultpk@{vkn or 'mukellef'}.com.tr" if efat == "Evet" else "-"
            vals = [vkn, str(c.get("unvan") or ""), efat, efat, pk]
            for c_i, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c_i in (0, 2, 3):
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                self.tbl_userlist.setItem(r_i, c_i, it)

    def gonder_secilenler(self, senaryo: str | None = None) -> int:
        ayar = self._load_ayar()
        seri = ayar.get(self.mod, _MOD_INFO[self.mod]["seri"])
        sen = senaryo or ayar.get("senaryo", "TEMELFATURA")

        secilenler: list[dict[str, Any]] = []
        for r_i in range(self.tbl_gonderilecek.rowCount()):
            it0 = self.tbl_gonderilecek.item(r_i, 0)
            if it0 is not None and it0.checkState() == QtCore.Qt.Checked:
                rec = it0.data(QtCore.Qt.UserRole)
                if isinstance(rec, dict):
                    secilenler.append(rec)
        if not secilenler and self.tbl_gonderilecek.rowCount() > 0:
            cur = max(0, self.tbl_gonderilecek.currentRow())
            it0 = self.tbl_gonderilecek.item(cur, 0)
            if it0 is not None and isinstance(it0.data(QtCore.Qt.UserRole), dict):
                secilenler.append(it0.data(QtCore.Qt.UserRole))

        if not secilenler:
            return 0

        durumlar = self._load_durumlar()
        yil = date.today().year
        say = len(durumlar)
        for rec in secilenler:
            say += 1
            gib_no = f"{seri[:3].upper()}{yil}{say:09d}"
            ettn = str(uuid.uuid4()).upper()
            onay_bekler = (self.mod == "EFATURA" and sen == "TICARIFATURA")
            durumlar[rec["key"]] = {
                "gib_no": gib_no,
                "ettn": ettn,
                "senaryo": sen,
                "durum": "ONAY_BEKLIYOR" if onay_bekler else "GONDERILDI",
                "durum_kodu": "1220 - ONAY BEKLİYOR" if onay_bekler else "1300 - BAŞARIYLA TAMAMLANDI",
                "gonderim_tarihi": datetime.now().strftime("%d.%m.%Y %H:%M"),
            }
        self._save_durumlar(durumlar)
        self.refresh_all()
        return len(secilenler)

    def onayla_secili(self, kabul: bool = True) -> bool:
        r = self.tbl_onay_bekleyen.currentRow()
        if r < 0 and self.tbl_onay_bekleyen.rowCount() > 0:
            r = 0
        if r < 0:
            return False
        rec = self.tbl_onay_bekleyen.item(r, 0).data(QtCore.Qt.UserRole)
        if not isinstance(rec, dict):
            return False
        durumlar = self._load_durumlar()
        st = durumlar.get(rec["key"], {})
        if kabul:
            st["durum"] = "GONDERILDI"
            st["durum_kodu"] = "1300 - KABUL EDİLDİ"
        else:
            st["durum"] = "REDDEDILDI"
            st["durum_kodu"] = "1310 - REDDEDİLDİ"
        durumlar[rec["key"]] = st
        self._save_durumlar(durumlar)
        self.refresh_all()
        return True

    def iptal_et_secili(self) -> bool:
        r = self.tbl_gonderilenler.currentRow()
        if r < 0 and self.tbl_gonderilenler.rowCount() > 0:
            r = 0
        if r < 0:
            return False
        rec = self.tbl_gonderilenler.item(r, 0).data(QtCore.Qt.UserRole)
        if not isinstance(rec, dict):
            return False
        durumlar = self._load_durumlar()
        st = durumlar.get(rec["key"], {})
        st["durum"] = "IPTAL"
        st["durum_kodu"] = "İPTAL EDİLDİ"
        durumlar[rec["key"]] = st
        self._save_durumlar(durumlar)
        self.refresh_all()
        return True

    def gelen_faturalari_sorgula(self) -> int:
        gelen = self._load_gelen()
        yil = date.today().year
        ornekler = [
            {
                "key": f"GELEN_{len(gelen) + 1}",
                "tarih": date.today().isoformat(),
                "durum_kodu": "1300 - GELEN e-FATURA",
                "yerel_no": f"GIB-{len(gelen) + 1:04d}",
                "gib_no": f"ABC{yil}{len(gelen) + 1:09d}",
                "cari": "ANADOLU TEDARİK VE LOJİSTİK A.Ş.",
                "vkn": "1234567890",
                "sube": "01",
                "senaryo": "TICARIFATURA",
                "matrah": 5000.0,
                "doviz": "TL",
                "kdv": 1000.0,
                "toplam": 6000.0,
                "ettn": str(uuid.uuid4()).upper(),
                "durum": "GELEN_BEKLIYOR",
            },
            {
                "key": f"GELEN_{len(gelen) + 2}",
                "tarih": date.today().isoformat(),
                "durum_kodu": "1300 - GELEN e-FATURA",
                "yerel_no": f"GIB-{len(gelen) + 2:04d}",
                "gib_no": f"XYZ{yil}{len(gelen) + 2:09d}",
                "cari": "ZİRVE BİLİŞİM TEKNOLOJİLERİ A.Ş.",
                "vkn": "9876543210",
                "sube": "01",
                "senaryo": "TEMELFATURA",
                "matrah": 2500.0,
                "doviz": "TL",
                "kdv": 500.0,
                "toplam": 3000.0,
                "ettn": str(uuid.uuid4()).upper(),
                "durum": "GELEN_BEKLIYOR",
            },
        ]
        gelen.extend(ornekler)
        self._save_gelen(gelen)
        self.refresh_all()
        return len(ornekler)

    def _gelen_karar(self, karar: str) -> None:
        r = self.tbl_gelen.currentRow()
        if r < 0:
            return
        gelen = self._load_gelen()
        if 0 <= r < len(gelen):
            gelen[r]["durum"] = "KABUL_EDILDI" if karar == "KABUL" else "REDDEDILDI"
            gelen[r]["durum_kodu"] = "KABUL EDİLDİ" if karar == "KABUL" else "REDDEDİLDİ"
            self._save_gelen(gelen)
            self.refresh_all()

    def gelen_faturayi_alisa_aktar(self) -> int | None:
        r = self.tbl_gelen.currentRow()
        if r < 0 and self.tbl_gelen.rowCount() > 0:
            r = 0
        gelen = self._load_gelen()
        if not (0 <= r < len(gelen)):
            return None
        rec = gelen[r]
        cari_id = self.repo.upsert_cari(
            self.firma_id,
            f"320.99.{r + 1:03d}",
            str(rec.get("cari") or "TEDARİKÇİ"),
            "SATICI",
            vergi_no=str(rec.get("vkn") or ""),
        )
        stoklar = self.repo.list_stoklar(self.firma_id)
        if stoklar:
            s0 = stoklar[0]
        else:
            sid = self.repo.upsert_stok(self.firma_id, "STK-EBELGE", "TİCARİ MAL", "Adet", 20.0, 100.0, 120.0)
            s0 = {"id": sid, "kod": "STK-EBELGE", "ad": "TİCARİ MAL", "birim": "Adet"}
        fat_id = self.repo.save_fatura(
            firma_id=self.firma_id,
            fatura_no=str(rec.get("gib_no") or rec.get("yerel_no")),
            fatura_turu="ALIS",
            tarih=str(rec.get("tarih") or date.today().isoformat()),
            cari_id=cari_id,
            kalemler=[
                {
                    "stok_id": int(s0["id"]),
                    "stok_kodu": str(s0["kod"]),
                    "stok_adi": str(s0["ad"]),
                    "miktar": 1.0,
                    "birim": str(s0.get("birim") or "Adet"),
                    "birim_fiyat": float(rec.get("matrah") or 0.0),
                    "kdv_orani": 20.0,
                }
            ],
            aciklama=f"Gelen e-Fatura Aktarımı ({rec.get('gib_no')})",
        )
        rec["durum"] = "AKTARILDI"
        rec["durum_kodu"] = f"ALIŞ FATURASINA AKTARILDI (#{fat_id})"
        self._save_gelen(gelen)
        self.refresh_all()
        return fat_id

    def _save_ayar_form(self) -> None:
        ayar = {
            "EFATURA": self.ed_seri_efat.text().strip().upper() or "ZRV",
            "EARSIV": self.ed_seri_earsiv.text().strip().upper() or "ZEA",
            "EGIDER": self.ed_seri_egider.text().strip().upper() or "ZGP",
            "EMUSTAHSIL": self.ed_seri_emustahsil.text().strip().upper() or "ZMM",
            "ESMM": self.ed_seri_esmm.text().strip().upper() or "ZSM",
            "senaryo": self.cmb_varsayilan_senaryo.currentText(),
        }
        _save_kv_json(self.repo, self._kv_ayar, ayar)
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "Ayarlar", "e-Belge seri ve senaryo ayarları kaydedildi.")

    def _active_record(self) -> dict[str, Any] | None:
        if self.main_tabs.currentIndex() == 1:
            tbl = self.tbl_gelen
        elif self.sub_tabs.currentIndex() == 1:
            tbl = self.tbl_onay_bekleyen
        elif self.sub_tabs.currentIndex() == 2:
            tbl = self.tbl_gonderilenler
        else:
            tbl = self.tbl_gonderilecek
        r = tbl.currentRow()
        if r < 0 and tbl.rowCount() > 0:
            r = 0
        if r < 0 or not tbl.item(r, 0):
            return None
        rec = tbl.item(r, 0).data(QtCore.Qt.UserRole)
        return rec if isinstance(rec, dict) else None

    def build_gib_belge_html(self, rec: dict[str, Any]) -> str:
        mod_ad = _MOD_INFO[self.mod]["ad"]
        ettn = rec.get("ettn") or str(uuid.uuid4()).upper()
        gib_no = rec.get("gib_no") or rec.get("yerel_no") or "-"
        govde = f"""
        <div style="border:2px solid #1F4E79; padding:12px; border-radius:4px; background:#F8FAFC;">
          <table style="width:100%; border:none;">
            <tr>
              <td style="border:none;">
                <b style="font-size:14px; color:#1F4E79;">T.C. GELİR İDARESİ BAŞKANLIĞI — {escape(mod_ad.upper())}</b><br/>
                <b>Senaryo:</b> {escape(str(rec.get('senaryo', 'TEMELFATURA')))}<br/>
                <b>ETTN (UUID):</b> <span style="font-family:monospace;">{escape(str(ettn))}</span>
              </td>
              <td style="border:none; text-align:right;">
                <b>GİB Belge No:</b> {escape(str(gib_no))}<br/>
                <b>Yerel Evrak No:</b> {escape(str(rec.get('yerel_no', '')))}<br/>
                <b>Tarih:</b> {escape(str(rec.get('tarih', '')))}
              </td>
            </tr>
          </table>
          <hr/>
          <p><b>Alıcı / Muhatap:</b> {escape(str(rec.get('cari', '')))}</p>
          <table>
            <thead>
              <tr><th>Açıklama</th><th style="text-align:right;">Matrah</th><th style="text-align:right;">KDV / Stopaj</th><th style="text-align:right;">Genel Toplam</th></tr>
            </thead>
            <tbody>
              <tr>
                <td>{escape(mod_ad)} Belge Tutarı</td>
                <td style="text-align:right;">{fmt_money(float(rec.get('matrah') or 0.0))} {escape(str(rec.get('doviz', 'TL')))}</td>
                <td style="text-align:right;">{fmt_money(float(rec.get('kdv') or 0.0))} {escape(str(rec.get('doviz', 'TL')))}</td>
                <td style="text-align:right;"><b>{fmt_money(float(rec.get('toplam') or 0.0))} {escape(str(rec.get('doviz', 'TL')))}</b></td>
              </tr>
            </tbody>
          </table>
        </div>
        """
        return build_report_html(self.firma, f"GİB {mod_ad.upper()} GÖRÜNTÜLEME", f"Belge No: {gib_no}", govde)

    def preview_selected_belge(self) -> None:
        rec = self._active_record()
        if not rec:
            return
        html = self.build_gib_belge_html(rec)
        HtmlReportDialog("Fatura / e-Belge Göster", html, "gib_ebelge.pdf", parent=self).exec_()

    def _export_selected_ubl_xml(self) -> None:
        rec = self._active_record()
        if not rec:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "UBL-TR XML Kaydet", f"{rec.get('gib_no') or 'ebelge'}.xml", "XML (*.xml)")
        if not path:
            return
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2">\n'
            f"  <ID>{escape(str(rec.get('gib_no') or rec.get('yerel_no')))}</ID>\n"
            f"  <UUID>{escape(str(rec.get('ettn') or uuid.uuid4()))}</UUID>\n"
            f"  <IssueDate>{escape(str(rec.get('tarih') or ''))}</IssueDate>\n"
            f"  <PayableAmount>{float(rec.get('toplam') or 0.0):.2f}</PayableAmount>\n"
            "</Invoice>\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(xml)

    def _send_email_info(self) -> None:
        if QtWidgets.QApplication.platformName() != "offscreen":
            QtWidgets.QMessageBox.information(self, "E-Posta Gönder", "Seçili e-belge PDF + UBL XML ekiyle alıcı e-posta adresine gönderildi.")
