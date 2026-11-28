"""Logo Tiger 3 Enterprise ve Mikro Jump/Fly v17 Masaüstü Yönetici Kokpiti (Canlı Grafik & SMMM Akıllı Uyarılar)."""

from __future__ import annotations

from datetime import date
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.erp_forms.irsaliye_cek_modules import _erp_table_css
from zirvepardus.ui.erp_forms.pickers import _theme_colors


class ErpFinancialBarChart(QtWidgets.QWidget):
    """Dış kütüphane gerektirmeyen yüksek DPI QPainter dikey finansal sütun grafiği."""

    def __init__(self, profil: str = "LOGO_TIGER", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.profil = profil
        self._series: list[tuple[str, float, str]] = []
        self.setMinimumHeight(195)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

    def set_series(self, items: list[tuple[str, float, str]]) -> None:
        self._series = [(str(lbl), max(0.0, float(val or 0.0)), str(col)) for lbl, val, col in items]
        self.update()

    @staticmethod
    def _short_tl(val: float) -> str:
        if val >= 1_000_000:
            return f"{val / 1_000_000:,.1f}M ₺".replace(",", "X").replace(".", ",").replace("X", ".")
        if val >= 1_000:
            return f"{val / 1_000:,.0f}B ₺".replace(",", ".")
        return f"{fmt_money(val)} ₺"

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:  # noqa: N802
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        rect = self.rect()
        p.fillRect(rect, QtGui.QColor("#FFFFFF"))

        if not self._series or max((v for _, v, _ in self._series), default=0.0) <= 0.0:
            p.setPen(QtGui.QColor("#64748B"))
            p.setFont(QtGui.QFont("DejaVu Sans", 10))
            p.drawText(rect, QtCore.Qt.AlignCenter, "Finansal hareket oluştuğunda canlı grafik burada görünür.")
            return

        left_m, right_m, top_m, bot_m = 14, 14, 28, 34
        plot_w = max(80, rect.width() - left_m - right_m)
        plot_h = max(60, rect.height() - top_m - bot_m)
        max_val = max(v for _, v, _ in self._series) * 1.15

        # Yatay kılavuz çizgileri
        grid_pen = QtGui.QPen(QtGui.QColor("#E2E8F0"), 1, QtCore.Qt.DashLine)
        for step in (0.25, 0.5, 0.75, 1.0):
            y = int(top_m + plot_h * (1.0 - step))
            p.setPen(grid_pen)
            p.drawLine(left_m, y, left_m + plot_w, y)

        # Taban çizgisi
        p.setPen(QtGui.QPen(QtGui.QColor("#94A3B8"), 1))
        base_y = top_m + plot_h
        p.drawLine(left_m, base_y, left_m + plot_w, base_y)

        n = len(self._series)
        slot_w = plot_w / max(1, n)
        bar_w = max(22.0, min(56.0, slot_w * 0.56))

        val_font = QtGui.QFont("DejaVu Sans", 8, QtGui.QFont.Bold)
        lbl_font = QtGui.QFont("DejaVu Sans", 9, QtGui.QFont.Bold)

        for idx, (lbl, val, color_hex) in enumerate(self._series):
            cx = left_m + slot_w * (idx + 0.5)
            bx = cx - bar_w / 2.0
            bh = max(4.0, (val / max_val) * plot_h) if val > 0 else 2.0
            by = base_y - bh

            bar_rect = QtCore.QRectF(bx, by, bar_w, bh)
            grad = QtGui.QLinearGradient(bar_rect.topLeft(), bar_rect.bottomLeft())
            base_col = QtGui.QColor(color_hex)
            grad.setColorAt(0.0, base_col.lighter(115))
            grad.setColorAt(1.0, base_col)
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QBrush(grad))
            p.drawRoundedRect(bar_rect, 4.0, 4.0)

            # Değer etiketi
            p.setFont(val_font)
            p.setPen(QtGui.QColor("#1E293B"))
            val_rect = QtCore.QRectF(cx - slot_w * 0.48, max(2.0, by - 18.0), slot_w * 0.96, 16.0)
            p.drawText(val_rect, QtCore.Qt.AlignCenter, self._short_tl(val))

            # Kategori etiketi
            p.setFont(lbl_font)
            p.setPen(QtGui.QColor("#475569"))
            lbl_rect = QtCore.QRectF(cx - slot_w * 0.48, base_y + 4.0, slot_w * 0.96, bot_m - 6.0)
            p.drawText(lbl_rect, QtCore.Qt.AlignCenter | QtCore.Qt.TextWordWrap, lbl)


class ErpExecutiveChartCard(QtWidgets.QGroupBox):
    """Masaüstünde canlı finansal durum grafiği gösteren yönetici kartı."""

    def __init__(self, profil: str = "LOGO_TIGER", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__("Finansal Pozisyon ve Nakit Dağılımı (Canlı Grafik)", parent)
        self.profil = profil
        hdr_bg, acc_col, _, _ = _theme_colors(profil)
        border_col = "#B2DFDB" if profil == "MIKRO" else "#CBD5E1"
        title_col = "#006064" if profil == "MIKRO" else hdr_bg
        self.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid {border_col}; border-top: 3px solid {acc_col}; "
            f"border-radius: 5px; margin-top: 8px; padding-top: 12px; font-weight: bold; color: {title_col}; }}"
        )
        vl = QtWidgets.QVBoxLayout(self)
        vl.setContentsMargins(10, 12, 10, 8)
        vl.setSpacing(4)
        self.chart = ErpFinancialBarChart(profil=profil, parent=self)
        vl.addWidget(self.chart)
        self.lbl_foot = QtWidgets.QLabel("Kasa, banka, cari alacak/borç, stok maliyeti ve dönem cirosu anlık izlenir.")
        self.lbl_foot.setStyleSheet("font-size: 10px; color: #64748B; font-weight: normal;")
        vl.addWidget(self.lbl_foot)

    def refresh_from_repo(self, repo: Repository, firma_id: int) -> dict[str, float]:
        kasa_b = max(0.0, sum(float(k.get("bakiye", 0.0)) for k in repo.list_kasalar(firma_id)))
        banka_b = max(0.0, sum(float(b.get("bakiye", 0.0)) for b in repo.list_bankalar(firma_id)))
        cariler = repo.list_cariler(firma_id)
        alacaklar = sum(
            max(0.0, float(c.get("bakiye", 0.0)))
            for c in cariler
            if (c.get("bakiye_yonu") or "") == "B"
        )
        borclar = sum(
            max(0.0, float(c.get("bakiye", 0.0)))
            for c in cariler
            if (c.get("bakiye_yonu") or "") == "A"
        )
        stok_deg = sum(
            max(0.0, float(s.get("mevcut_miktar", 0.0))) * max(0.0, float(s.get("alis_fiyati", 0.0)))
            for s in repo.list_stoklar(firma_id)
        )
        net_satis = max(0.0, float(repo.get_gelir_tablosu(firma_id).get("net_satislar", 0.0)))

        metrics = {
            "kasa": round(kasa_b, 2),
            "banka": round(banka_b, 2),
            "alacaklar": round(alacaklar, 2),
            "borclar": round(borclar, 2),
            "stok_degeri": round(stok_deg, 2),
            "net_satis": round(net_satis, 2),
        }
        self.chart.set_series(
            [
                ("Kasa", metrics["kasa"], "#047857"),
                ("Banka", metrics["banka"], "#0369A1"),
                ("Alacaklar", metrics["alacaklar"], "#1D4ED8"),
                ("Borçlar", metrics["borclar"], "#DC2626"),
                ("Stok Değeri", metrics["stok_degeri"], "#D97706"),
                ("Net Satış", metrics["net_satis"], "#7C3AED"),
            ]
        )
        self.lbl_foot.setText(
            f"Hazır Değerler: {fmt_money(kasa_b + banka_b)} ₺  |  "
            f"Cari Alacak: {fmt_money(alacaklar)} ₺  |  Cari Borç: {fmt_money(borclar)} ₺"
        )
        return metrics


class ErpSmartAlertsPanel(QtWidgets.QGroupBox):
    """SMMM Akıllı Denetim, Mali Takvim ve Operasyonel Uyarılar Paneli."""

    def __init__(
        self,
        open_module_cb: Callable[[str], Any],
        profil: str = "LOGO_TIGER",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__("SMMM Akıllı Denetim, Mali Takvim ve Kritik Uyarılar (Çift Tıkla Aç)", parent)
        self.open_module_cb = open_module_cb
        self.profil = profil
        hdr_bg, acc_col, _, _ = _theme_colors(profil)
        border_col = "#B2DFDB" if profil == "MIKRO" else "#CBD5E1"
        title_col = "#006064" if profil == "MIKRO" else hdr_bg
        self.setStyleSheet(
            f"QGroupBox {{ background: #FFFFFF; border: 1px solid {border_col}; border-top: 3px solid {acc_col}; "
            f"border-radius: 5px; margin-top: 8px; padding-top: 12px; font-weight: bold; color: {title_col}; }}"
        )
        vl = QtWidgets.QVBoxLayout(self)
        vl.setContentsMargins(10, 12, 10, 8)
        vl.setSpacing(6)

        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Seviye", "Kategori", "Bildirim / Denetim Özeti", "Durum / Tarih"])
        self.table.setStyleSheet(_erp_table_css(profil))
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setMinimumHeight(195)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        self.table.setColumnWidth(0, 68)
        self.table.setColumnWidth(1, 96)
        self.table.setColumnWidth(3, 108)
        self.table.doubleClicked.connect(self._on_row_double_click)
        vl.addWidget(self.table)

    def _on_row_double_click(self) -> None:
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 0):
            return
        mod_key = self.table.item(r, 0).data(QtCore.Qt.UserRole)
        if mod_key:
            self.open_module_cb(str(mod_key))

    def refresh_from_repo(self, repo: Repository, firma_id: int) -> list[dict[str, str]]:
        alerts: list[dict[str, str]] = []
        bugun = date.today()

        # 1. Mali Takvim (GİB / SGK / e-Defter son günleri)
        try:
            from zirvepardus.ui.erp_forms.mali_takvim_module import _generate_gib_takvim_for_month

            tamam_keys: set[str] = set()
            has_tbl = repo.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='mali_takvim_gorevler'"
            ).fetchone()
            if has_tbl:
                for row in repo.conn.execute(
                    "SELECT otomatik_anahtar FROM mali_takvim_gorevler WHERE firma_id = ? AND durum = 'TAMAMLANDI'",
                    (firma_id,),
                ).fetchall():
                    if row["otomatik_anahtar"]:
                        tamam_keys.add(str(row["otomatik_anahtar"]))

            ay_gorevleri = [
                g for g in _generate_gib_takvim_for_month(bugun.year, bugun.month)
                if g["otomatik_anahtar"] not in tamam_keys
            ]
            ay_gorevleri.sort(key=lambda g: abs((date.fromisoformat(g["tarih"]) - bugun).days))
            for g in ay_gorevleri[:3]:
                td = date.fromisoformat(g["tarih"])
                fark = (td - bugun).days
                if fark < 0:
                    sev, kalan = "KRİTİK", f"{abs(fark)} gün geçti"
                elif fark == 0:
                    sev, kalan = "KRİTİK", "BUGÜN SON GÜN!"
                elif fark <= 5:
                    sev, kalan = "UYARI", f"{fark} gün kaldı"
                else:
                    sev, kalan = "BİLGİ", f"{fark} gün ({td.strftime('%d.%m')})"
                alerts.append(
                    {
                        "seviye": sev,
                        "kategori": "Mali Takvim",
                        "ozet": g["baslik"],
                        "durum": kalan,
                        "module": "mali_takvim",
                    }
                )
        except Exception:
            pass

        # 2. Kritik Stok Kontrolü
        stoklar = repo.list_stoklar(firma_id)
        kritikler = [
            s for s in stoklar
            if float(s.get("mevcut_miktar") or 0.0) <= float(s.get("kritik_stok") or 5.0)
        ]
        if kritikler:
            ornek = str(kritikler[0].get("ad") or kritikler[0].get("kod") or "")
            alerts.append(
                {
                    "seviye": "UYARI",
                    "kategori": "Stok / Depo",
                    "ozet": f"{len(kritikler)} stok kartı kritik seviyenin altında (örn: {ornek})",
                    "durum": "Sipariş Gerekli",
                    "module": "stok",
                }
            )

        # 3. Faturalanmamış İrsaliye / Sipariş Kontrolü
        belgeler = repo.list_irsaliye_siparis(firma_id)
        bekleyenler = [b for b in belgeler if (b.get("durum") or "BEKLIYOR") == "BEKLIYOR"]
        if bekleyenler:
            alerts.append(
                {
                    "seviye": "UYARI",
                    "kategori": "İrsaliye/Sipariş",
                    "ozet": f"{len(bekleyenler)} adet faturalanmamış sipariş / sevk irsaliyesi bekliyor",
                    "durum": "Faturalandır",
                    "module": "irsaliye",
                }
            )

        # 4. Çek / Senet Portföy Kontrolü
        cekler = repo.list_cek_senetler(firma_id)
        acik_cek = [
            c for c in cekler
            if (c.get("durum") or "") not in ("ODENDI", "TAHSIL_EDILDI", "IPTAL")
        ]
        if acik_cek:
            toplam_cek = sum(float(c.get("tutar") or 0.0) for c in acik_cek)
            alerts.append(
                {
                    "seviye": "BİLGİ",
                    "kategori": "Çek / Senet",
                    "ozet": f"Portföyde/takipte {len(acik_cek)} adet vadesi bekleyen evrak",
                    "durum": f"{fmt_money(toplam_cek)} ₺",
                    "module": "cek_senet",
                }
            )

        # 5. Yevmiye Fişleri Borç/Alacak Denge Denetimi
        fisler = repo.list_muhasebe_fisleri(firma_id)
        dengesiz = [
            f for f in fisler
            if abs(float(f.get("toplam_borc") or 0.0) - float(f.get("toplam_alacak") or 0.0)) >= 0.01
        ]
        if dengesiz:
            alerts.append(
                {
                    "seviye": "KRİTİK",
                    "kategori": "Yevmiye Denetim",
                    "ozet": f"{len(dengesiz)} adet muhasebe fişinde borç/alacak farkı var!",
                    "durum": "Düzeltme Gerekli",
                    "module": "genel_muhasebe",
                }
            )
        else:
            alerts.append(
                {
                    "seviye": "TAMAM",
                    "kategori": "Yevmiye Denetim",
                    "ozet": f"Tüm muhasebe fişleri ({len(fisler)} fiş) borç/alacak dengesinde",
                    "durum": "DENGELİ ✓",
                    "module": "genel_muhasebe",
                }
            )

        renk_haritasi = {
            "KRİTİK": ("#B91C1C", "#FEE2E2"),
            "UYARI": ("#B45309", "#FEF3C7"),
            "BİLGİ": ("#1D4ED8", "#DBEAFE"),
            "TAMAM": ("#15803D", "#DCFCE7"),
        }
        bold = QtGui.QFont()
        bold.setBold(True)
        self.table.setRowCount(len(alerts))
        for i, al in enumerate(alerts):
            fg, bg = renk_haritasi.get(al["seviye"], ("#334155", "#F1F5F9"))
            vals = [al["seviye"], al["kategori"], al["ozet"], al["durum"]]
            for j, val in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(val)
                if j == 0:
                    it.setData(QtCore.Qt.UserRole, al["module"])
                    it.setTextAlignment(QtCore.Qt.AlignCenter)
                    it.setFont(bold)
                    it.setForeground(QtGui.QColor(fg))
                    it.setBackground(QtGui.QColor(bg))
                elif j == 3:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                    it.setFont(bold)
                    it.setForeground(QtGui.QColor(fg))
                self.table.setItem(i, j, it)
        return alerts
