"""Bağımsız 3 ERP Uygulaması (Zirve, Logo Tiger 3, Mikro Jump) ve Kayıt Sistemi Testleri."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.db.seed import ensure_seed_data


class BagimsizErpUygulamalariTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "erp_apps_test.db"
        self.repo = Repository(self.db_path)
        ensure_seed_data(self.repo)
        self.firma_id = int(self.repo.list_firmalar()[0]["id"])

    def tearDown(self) -> None:
        self.repo.close()
        self.tmp.cleanup()

    def test_registry_ve_dinamik_eklenti_kaydi(self) -> None:
        from zirvepardus.apps import ERP_APP_REGISTRY, ErpAppSpec, get_erp_app, list_erp_apps, register_erp_app

        keys = [s.key for s in list_erp_apps()]
        self.assertIn("zirve", keys)
        self.assertIn("logo", keys)
        self.assertIn("mikro", keys)

        # Gelecekte yeni bir ERP eklenebilirliğini doğrula
        dummy = ErpAppSpec(
            key="eta_test",
            name="ETA V.8 SQL",
            short_name="ETA SQL",
            version="v8.0",
            description="Test Eklentisi",
            accent_color="#7C3AED",
            bg_color="#F5F3FF",
            badge_text="ETA",
            module_path="zirvepardus.apps.zirve_app",
            factory_fn="launch_zirve_app",
            sort_order=99,
        )
        register_erp_app(dummy)
        try:
            self.assertIsNotNone(get_erp_app("eta_test"))
        finally:
            ERP_APP_REGISTRY.pop("eta_test", None)

    def test_logo_tiger_bagimsiz_uygulama_ve_browserlar(self) -> None:
        from zirvepardus.apps.logo_tiger_app import (
            LogoBankaBrowser,
            LogoCariBrowser,
            LogoKasaBrowser,
            LogoMalzemeBrowser,
            LogoTigerLoginDialog,
            LogoTigerMainWindow,
            launch_logo_tiger_app,
        )

        login_dlg = LogoTigerLoginDialog(self.repo)
        self.assertIn("Logo Tiger 3", login_dlg.windowTitle())
        self.assertGreater(login_dlg.cmb_firma.count(), 0)
        login_dlg._on_login()
        self.assertIsNotNone(login_dlg.secilen_firma_id)
        login_dlg.close()

        win = launch_logo_tiger_app(self.repo, quick=True)
        self.assertIsInstance(win, LogoTigerMainWindow)
        assert win is not None
        self.assertIn("LOGO TIGER 3 ENTERPRISE", win.windowTitle())
        self.assertGreaterEqual(len(win.menuBar().actions()), 5)
        self.assertTrue(hasattr(win, "fkey_bar"))
        self.assertIn("net_kar", win._kpi_labels)
        self.assertGreater(win.tbl_dash_fat.rowCount(), 0)
        self.assertGreater(win.tbl_dash_fis.rowCount(), 0)
        self.assertTrue(hasattr(win, "dash_chart"))
        self.assertEqual(len(win.dash_chart.chart._series), 6)
        self.assertFalse(win.dash_chart.chart.grab().isNull())
        self.assertTrue(hasattr(win, "dash_alerts"))
        self.assertGreater(win.dash_alerts.table.rowCount(), 0)

        cari_w = win.open_module("cari")
        self.assertIsInstance(cari_w, LogoCariBrowser)
        self.assertTrue({"kart_adedi", "borc_toplam", "alacak_toplam", "net_bakiye"}.issubset(cari_w._cari_kpi.keys()))
        self.assertGreater(cari_w.table.rowCount(), 0)
        c_pdf = str(Path(self.tmp.name) / "logo_cari.pdf")
        self.assertEqual(cari_w.export_pdf(file_path=c_pdf), c_pdf)
        self.assertTrue(Path(c_pdf).read_bytes().startswith(b"%PDF-"))

        from zirvepardus.ui.erp_forms.stok_depo_module import ErpStokYonetimWidget

        stok_w = win.open_module("stok")
        self.assertIsInstance(stok_w, ErpStokYonetimWidget)

        kasa_w = win.open_module("kasa")
        self.assertIsInstance(kasa_w, LogoKasaBrowser)
        self.assertTrue({"islem_adedi", "giris_toplam", "cikis_toplam", "net_bakiye"}.issubset(kasa_w._kasa_kpi.keys()))
        k_pdf = str(Path(self.tmp.name) / "logo_kasa.pdf")
        self.assertEqual(kasa_w.export_pdf(file_path=k_pdf), k_pdf)
        self.assertTrue(Path(k_pdf).read_bytes().startswith(b"%PDF-"))

        banka_w = win.open_module("banka")
        self.assertIsInstance(banka_w, LogoBankaBrowser)
        self.assertTrue({"islem_adedi", "giris_toplam", "cikis_toplam", "net_bakiye"}.issubset(banka_w._banka_kpi.keys()))
        b_pdf = str(Path(self.tmp.name) / "logo_banka.pdf")
        self.assertEqual(banka_w.export_pdf(file_path=b_pdf), b_pdf)
        self.assertTrue(Path(b_pdf).read_bytes().startswith(b"%PDF-"))

        from zirvepardus.ui.erp_forms.logo_modules import LogoFaturaBrowser, LogoMuhasebeBrowser
        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import ErpCekSenetBrowser, ErpIrsaliyeBrowser
        from zirvepardus.ui.erp_forms.mali_raporlar_module import ErpMaliRaporlarWidget
        fat_w = win.open_module("fatura")
        self.assertIsInstance(fat_w, LogoFaturaBrowser)
        muh_w = win.open_module("genel_muhasebe")
        self.assertIsInstance(muh_w, LogoMuhasebeBrowser)
        self.assertTrue({"fis_adedi", "borc_toplam", "alacak_toplam", "denge"}.issubset(muh_w._muh_kpi.keys()))
        lm_pdf = str(Path(self.tmp.name) / "logo_muhasebe.pdf")
        self.assertEqual(muh_w.export_pdf(file_path=lm_pdf), lm_pdf)
        self.assertTrue(Path(lm_pdf).read_bytes().startswith(b"%PDF-"))
        irs_w = win.open_module("irsaliye")
        self.assertIsInstance(irs_w, ErpIrsaliyeBrowser)
        cek_w = win.open_module("cek_senet")
        self.assertIsInstance(cek_w, ErpCekSenetBrowser)

        rap_w = win.open_module("genel_raporlar")
        self.assertIsInstance(rap_w, ErpMaliRaporlarWidget)
        self.assertGreater(rap_w.tbl_gelir.rowCount(), 0)
        self.assertGreater(rap_w.tbl_aktif.rowCount(), 0)
        self.assertGreater(rap_w.tbl_pasif.rowCount(), 0)
        if rap_w.tbl_mizan.rowCount() > 0:
            rap_w._open_muavin_for_item(rap_w.tbl_mizan.item(0, 0))
            self.assertEqual(rap_w.tabs.currentIndex(), 1)
        mizan_w = win._instantiate_module("genel_muhasebe", lambda: None, baslangic_sekme=1)
        self.assertIsInstance(mizan_w, ErpMaliRaporlarWidget)
        self.assertEqual(mizan_w.tabs.currentIndex(), 0)

        from zirvepardus.ui.erp_forms.isletme_demirbas_modules import ErpIsletmeDefteriWidget, ErpSabitKiymetBrowser
        from zirvepardus.ui.erp_forms.ik_edevlet_modules import (
            ErpBeyannameMerkeziWidget,
            ErpGibEBelgeWidget,
            ErpPersonelBordroWidget,
        )
        isl_w = win.open_module("isletme_defteri")
        self.assertIsInstance(isl_w, ErpIsletmeDefteriWidget)
        dem_w = win.open_module("demirbas")
        self.assertIsInstance(dem_w, ErpSabitKiymetBrowser)
        per_w = win.open_module("personel_bordro")
        self.assertIsInstance(per_w, ErpPersonelBordroWidget)
        gib_w = win.open_module("gib_ebelge")
        self.assertIsInstance(gib_w, ErpGibEBelgeWidget)
        self.assertTrue({"adet", "matrah", "kdv", "genel"}.issubset(gib_w._gib_kpi.keys()))
        g_pdf = str(Path(self.tmp.name) / "gib_ebelge.pdf")
        self.assertEqual(gib_w.export_pdf(file_path=g_pdf), g_pdf)
        self.assertTrue(Path(g_pdf).read_bytes().startswith(b"%PDF-"))
        bey_w = win.open_module("beyannameler")
        self.assertIsInstance(bey_w, ErpBeyannameMerkeziWidget)
        self.assertGreater(bey_w.tbl_kdv.rowCount(), 0)
        win.close()

    def test_mikro_jump_bagimsiz_uygulama_ve_kodlu_navigasyon(self) -> None:
        from zirvepardus.apps.mikro_app import (
            MikroBankaBrowser,
            MikroCariBrowser,
            MikroKasaBrowser,
            MikroLoginDialog,
            MikroMainWindow,
            MikroStokBrowser,
            launch_mikro_app,
        )

        login_dlg = MikroLoginDialog(self.repo)
        self.assertIn("Mikro Jump", login_dlg.windowTitle())
        login_dlg._on_login()
        self.assertIsNotNone(login_dlg.secilen_firma_id)
        login_dlg.close()

        win = launch_mikro_app(self.repo, quick=True)
        self.assertIsInstance(win, MikroMainWindow)
        assert win is not None
        self.assertIn("MİKRO JUMP", win.windowTitle())
        self.assertGreaterEqual(len(win.menuBar().actions()), 6)
        self.assertTrue(hasattr(win, "fkey_bar"))
        self.assertTrue({"nakit", "satis", "kar", "kart"}.issubset(win._kpi_labels.keys()))
        self.assertGreater(win.tbl_dash_evrak.rowCount(), 0)
        self.assertTrue(hasattr(win, "dash_chart"))
        self.assertEqual(len(win.dash_chart.chart._series), 6)
        self.assertFalse(win.dash_chart.chart.grab().isNull())
        self.assertTrue(hasattr(win, "dash_alerts"))
        self.assertGreater(win.dash_alerts.table.rowCount(), 0)

        # 6 haneli Mikro kodlarıyla gezinme testi
        win.txt_mikro_kod.setText("041110")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("cari"), MikroCariBrowser)

        from zirvepardus.ui.erp_forms.stok_depo_module import ErpStokYonetimWidget

        win.txt_mikro_kod.setText("011100")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("stok"), ErpStokYonetimWidget)

        win.txt_mikro_kod.setText("072100")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("kasa"), MikroKasaBrowser)
        self.assertTrue(
            {"islem_adedi", "giris_toplam", "cikis_toplam", "net_bakiye"}.issubset(
                win._open_tabs["kasa"]._kasa_kpi.keys()
            )
        )
        mk_pdf = str(Path(self.tmp.name) / "mikro_kasa.pdf")
        self.assertEqual(win._open_tabs["kasa"].export_pdf(file_path=mk_pdf), mk_pdf)
        self.assertTrue(Path(mk_pdf).read_bytes().startswith(b"%PDF-"))

        win.txt_mikro_kod.setText("082100")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("banka"), MikroBankaBrowser)
        self.assertTrue(
            {"islem_adedi", "giris_toplam", "cikis_toplam", "net_bakiye"}.issubset(
                win._open_tabs["banka"]._banka_kpi.keys()
            )
        )
        mb_pdf = str(Path(self.tmp.name) / "mikro_banka.pdf")
        self.assertEqual(win._open_tabs["banka"].export_pdf(file_path=mb_pdf), mb_pdf)
        self.assertTrue(Path(mb_pdf).read_bytes().startswith(b"%PDF-"))

        from zirvepardus.ui.erp_forms.mikro_modules import MikroFaturaBrowser, MikroMuhasebeBrowser
        from zirvepardus.ui.erp_forms.irsaliye_cek_modules import ErpCekSenetBrowser, ErpIrsaliyeBrowser
        from zirvepardus.ui.erp_forms.mali_raporlar_module import ErpMaliRaporlarWidget
        win.txt_mikro_kod.setText("061100")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("fatura"), MikroFaturaBrowser)

        win.txt_mikro_kod.setText("081000")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("genel_muhasebe"), MikroMuhasebeBrowser)
        m_muh = win._open_tabs["genel_muhasebe"]
        self.assertTrue({"fis_adedi", "borc_toplam", "alacak_toplam", "denge"}.issubset(m_muh._muh_kpi.keys()))
        mm_pdf = str(Path(self.tmp.name) / "mikro_muhasebe.pdf")
        self.assertEqual(m_muh.export_pdf(file_path=mm_pdf), mm_pdf)
        self.assertTrue(Path(mm_pdf).read_bytes().startswith(b"%PDF-"))

        win.txt_mikro_kod.setText("062100")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("irsaliye"), ErpIrsaliyeBrowser)

        win.txt_mikro_kod.setText("074100")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("cek_senet"), ErpCekSenetBrowser)

        m_rap = win.open_module("genel_raporlar")
        self.assertIsInstance(m_rap, ErpMaliRaporlarWidget)
        self.assertGreater(m_rap.tbl_gelir.rowCount(), 0)
        self.assertGreater(m_rap.tbl_aktif.rowCount(), 0)
        self.assertGreater(m_rap.tbl_pasif.rowCount(), 0)
        if m_rap.tbl_mizan.rowCount() > 0:
            m_rap._open_muavin_for_item(m_rap.tbl_mizan.item(0, 0))
            self.assertEqual(m_rap.tabs.currentIndex(), 1)
        m_sub = win._instantiate_module("genel_muhasebe", lambda: None, baslangic_sekme=1)
        self.assertIsInstance(m_sub, ErpMaliRaporlarWidget)
        self.assertEqual(m_sub.tabs.currentIndex(), 0)

        from zirvepardus.ui.erp_forms.isletme_demirbas_modules import ErpIsletmeDefteriWidget, ErpSabitKiymetBrowser
        from zirvepardus.ui.erp_forms.ik_edevlet_modules import (
            ErpBeyannameMerkeziWidget,
            ErpGibEBelgeWidget,
            ErpPersonelBordroWidget,
        )
        win.txt_mikro_kod.setText("084000")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("isletme_defteri"), ErpIsletmeDefteriWidget)

        win.txt_mikro_kod.setText("087000")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("demirbas"), ErpSabitKiymetBrowser)

        win.txt_mikro_kod.setText("111100")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("personel_bordro"), ErpPersonelBordroWidget)

        win.txt_mikro_kod.setText("181000")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("gib_ebelge"), ErpGibEBelgeWidget)

        win.txt_mikro_kod.setText("191000")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("beyannameler"), ErpBeyannameMerkeziWidget)

        self.assertIsNotNone(win.txt_mikro_kod.completer())
        win.txt_mikro_kod.setText("085100 - Mali Tablolar & Mizan")
        win._on_code_entered()
        self.assertIsInstance(win._open_tabs.get("genel_raporlar"), ErpMaliRaporlarWidget)
        win.close()

    def test_muhasebe_fisi_dengeleme_kısayolu(self) -> None:
        from PyQt5 import QtWidgets as _Qw
        from zirvepardus.ui.erp_forms.logo_modules import LogoMuhasebeFisiDialog
        from zirvepardus.ui.erp_forms.mikro_modules import MikroMuhasebeFisiDialog

        for cls in (LogoMuhasebeFisiDialog, MikroMuhasebeFisiDialog):
            dlg = cls(self.repo, self.firma_id)
            dlg.tbl.setItem(0, 0, _Qw.QTableWidgetItem("100.01"))
            dlg.tbl.setItem(0, 3, _Qw.QTableWidgetItem("1500.00"))
            dlg.tbl.setItem(1, 0, _Qw.QTableWidgetItem("120.01"))
            dlg.tbl.setCurrentCell(1, 4)
            dlg._dengele_satir()
            self.assertEqual(float(dlg.tbl.item(1, 4).text().replace(",", ".")), 1500.0)
            self.assertIn("0,00 ₺", dlg.lbl_balance.text().split("|")[-1])
            dlg.close()

    def test_paket_baslatici_ve_zirve_uygulamasi(self) -> None:
        from zirvepardus.apps.launcher import ErpSuiteLauncherDialog, launch_selected_app

        launcher = ErpSuiteLauncherDialog()
        self.assertEqual(set(launcher.app_buttons.keys()), {"zirve", "logo", "mikro"})
        launcher.app_buttons["mikro"].click()
        self.assertEqual(launcher.secilen_app_key, "mikro")
        launcher.close()

        z_win = launch_selected_app("zirve", self.repo, quick=True)
        self.assertIsNotNone(z_win)
        self.assertIn("Zirve Finansman", z_win.windowTitle())
        z_win.close()

    def test_excel_csv_disa_aktarim(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.ui.erp_forms.erp_ux_helpers import export_table_to_csv

        win = launch_logo_tiger_app(self.repo, quick=True)
        assert win is not None
        cari_w = win.open_module("cari")
        csv_path = str(Path(self.tmp.name) / "cari_disa_aktar.csv")
        out = export_table_to_csv(cari_w.table, "cari", file_path=csv_path)
        self.assertEqual(out, csv_path)
        raw = Path(csv_path).read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        txt = raw.decode("utf-8-sig")
        self.assertIn(";", txt)
        self.assertIn("Kod;Ünvan;", txt)

        fat_w = win.open_module("fatura")
        fat_csv = str(Path(self.tmp.name) / "logo_fatura.csv")
        self.assertEqual(fat_w.export_csv(file_path=fat_csv), fat_csv)
        self.assertTrue(Path(fat_csv).exists())

        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpFirmaBilgileriWidget
        frm_w = win.open_module("firma_bilgileri")
        self.assertIsInstance(frm_w, ErpFirmaBilgileriWidget)
        frm_w.txt_vd.setText("ÇANKAYA VD TEST")
        frm_w._on_save()
        self.assertEqual((self.repo.get_firma(self.firma_id) or {}).get("vergi_dairesi"), "ÇANKAYA VD TEST")
        win.close()

    def test_mikro_firma_ve_muhasebe_csv_parite(self) -> None:
        from zirvepardus.apps.mikro_app import launch_mikro_app
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpFirmaBilgileriWidget

        win = launch_mikro_app(self.repo, quick=True)
        assert win is not None
        win.txt_mikro_kod.setText("501100")
        win._on_code_entered()
        frm = win._open_tabs.get("firma_bilgileri")
        self.assertIsInstance(frm, ErpFirmaBilgileriWidget)

        muh = win.open_module("genel_muhasebe")
        muh_csv = str(Path(self.tmp.name) / "mikro_muh.csv")
        self.assertEqual(muh.export_csv(file_path=muh_csv), muh_csv)
        self.assertTrue(Path(muh_csv).exists())
        win.close()

    def test_pdf_rapor_ciktisi(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.apps.mikro_app import launch_mikro_app

        w_logo = launch_logo_tiger_app(self.repo, quick=True)
        assert w_logo is not None
        rap = w_logo.open_module("genel_raporlar")
        mizan_pdf = str(Path(self.tmp.name) / "mizan_logo.pdf")
        out_mizan = rap.export_pdf(file_path=mizan_pdf)
        self.assertEqual(out_mizan, mizan_pdf)
        self.assertTrue(Path(mizan_pdf).read_bytes().startswith(b"%PDF-"))
        w_logo.close()

        w_mikro = launch_mikro_app(self.repo, quick=True)
        assert w_mikro is not None
        w_mikro.open_module("cari")
        cari_pdf = str(Path(self.tmp.name) / "cari_mikro.pdf")
        out_cari = w_mikro._print_active_table(pdf_path=cari_pdf)
        self.assertEqual(out_cari, cari_pdf)
        self.assertTrue(Path(cari_pdf).read_bytes().startswith(b"%PDF-"))
        w_mikro.close()

        from zirvepardus.ui.erp_forms.foy_dialogs import ErpCariFoyDialog, ErpStokFoyDialog
        cid = int(self.repo.list_cariler(self.firma_id)[0]["id"])
        sid = int(self.repo.list_stoklar(self.firma_id)[0]["id"])
        cf_dlg = ErpCariFoyDialog(self.repo, self.firma_id, cid, profil="LOGO_TIGER")
        cf_pdf = str(Path(self.tmp.name) / "cari_foy.pdf")
        self.assertEqual(cf_dlg.export_pdf(file_path=cf_pdf), cf_pdf)
        self.assertTrue(Path(cf_pdf).read_bytes().startswith(b"%PDF-"))
        cf_dlg.close()

        sf_dlg = ErpStokFoyDialog(self.repo, self.firma_id, sid, profil="MIKRO")
        sf_pdf = str(Path(self.tmp.name) / "stok_foy.pdf")
        self.assertEqual(sf_dlg.export_pdf(file_path=sf_pdf), sf_pdf)
        self.assertTrue(Path(sf_pdf).read_bytes().startswith(b"%PDF-"))
        sf_dlg.close()

    def test_kurumsal_evrak_detay_kisayol_ve_cok_sekmeli_kartlar(self) -> None:
        from zirvepardus.apps.logo_tiger_app import LogoKasaBrowser
        from zirvepardus.apps.mikro_app import MikroBankaBrowser
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpEvrakDetayDialog, ErpKisayolRehberiDialog
        from zirvepardus.ui.erp_forms.mikro_forms import MikroCariKartForm, MikroStokKartForm

        fats = self.repo.list_faturalar(self.firma_id)
        fisler = self.repo.list_muhasebe_fisleri(self.firma_id)
        self.assertGreater(len(fats), 0)
        self.assertGreater(len(fisler), 0)

        d_fat = ErpEvrakDetayDialog(self.repo, self.firma_id, "FATURA", int(fats[0]["id"]), profil="LOGO_TIGER")
        self.assertGreater(d_fat.table.rowCount(), 0)
        f_pdf = str(Path(self.tmp.name) / "evrak_fat.pdf")
        self.assertEqual(d_fat.export_pdf(file_path=f_pdf), f_pdf)
        self.assertTrue(Path(f_pdf).read_bytes().startswith(b"%PDF-"))
        d_fat.close()

        d_muh = ErpEvrakDetayDialog(self.repo, self.firma_id, "MUHASEBE", int(fisler[0]["id"]), profil="MIKRO")
        self.assertGreater(d_muh.table.rowCount(), 0)
        d_muh.close()

        k_logo = ErpKisayolRehberiDialog(profil="LOGO_TIGER")
        k_mikro = ErpKisayolRehberiDialog(profil="MIKRO")
        self.assertGreaterEqual(k_logo.table.rowCount(), 10)
        self.assertGreater(k_mikro.table.rowCount(), k_logo.table.rowCount())
        k_logo.close()
        k_mikro.close()

        mc = MikroCariKartForm(self.repo, self.firma_id)
        ms = MikroStokKartForm(self.repo, self.firma_id)
        self.assertEqual(mc.tabs.count(), 3)
        self.assertEqual(ms.tabs.count(), 3)
        mc.close()
        ms.close()

        lk = LogoKasaBrowser(self.repo, self.firma_id, lambda: None)
        mb = MikroBankaBrowser(self.repo, self.firma_id, lambda: None)
        k_csv = str(Path(self.tmp.name) / "kasa.csv")
        b_csv = str(Path(self.tmp.name) / "banka.csv")
        self.assertEqual(lk.export_csv(file_path=k_csv), k_csv)
        self.assertEqual(mb.export_csv(file_path=b_csv), b_csv)
        self.assertTrue(Path(k_csv).exists() and Path(b_csv).exists())
        lk.close()
        mb.close()

    def test_yevmiye_defteri_tam_bilanco_pdf_ve_yeni_firma_sihirbazi(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.ui.erp_forms.erp_ux_helpers import ErpYeniFirmaDialog

        w = launch_logo_tiger_app(self.repo, quick=True)
        assert w is not None
        rap = w.open_module("genel_raporlar")
        self.assertEqual(rap.tabs.count(), 5)
        self.assertGreater(rap.tbl_yevmiye.rowCount(), 0)
        rap.tabs.setCurrentIndex(0)  # Mizan (KPI + TDHP sınıf filtresi + genel toplam)
        self.assertTrue({"borc", "alacak", "borc_bakiye", "alacak_bakiye"}.issubset(rap._miz_kpi.keys()))
        self.assertGreater(rap.tbl_mizan.rowCount(), 1)
        self.assertIn("MİZAN GENEL TOPLAMI", rap.tbl_mizan.item(rap.tbl_mizan.rowCount() - 1, 1).text())
        tam_satir = rap.tbl_mizan.rowCount()
        rap.cmb_mizan_sinif.setCurrentIndex(1)  # 1 • Dönen Varlıklar
        self.assertLess(rap.tbl_mizan.rowCount(), tam_satir)
        rap.cmb_mizan_sinif.setCurrentIndex(0)  # Tüm Sınıflar
        self.assertEqual(rap.tbl_mizan.rowCount(), tam_satir)

        rap.tabs.setCurrentIndex(2)  # Gelir Tablosu (TDHP + Dikey Pay %)
        self.assertEqual(rap.tbl_gelir.columnCount(), 3)
        self.assertTrue({"net_satis", "brut_marj", "faaliyet", "net_kar"}.issubset(rap._gel_kpi.keys()))
        gel_pdf = str(Path(self.tmp.name) / "gelir_tablosu.pdf")
        self.assertEqual(rap.export_pdf(file_path=gel_pdf), gel_pdf)
        self.assertTrue(Path(gel_pdf).read_bytes().startswith(b"%PDF-"))

        rap.tabs.setCurrentIndex(3)  # Bilanço (Aktif + Pasif)
        self.assertEqual(rap.tbl_aktif.columnCount(), 3)
        self.assertEqual(rap.tbl_pasif.columnCount(), 3)
        self.assertTrue({"aktif", "pasif", "cari_oran", "ozkaynak_oran"}.issubset(rap._bil_kpi.keys()))
        self.assertIn("%", rap.tbl_aktif.item(0, 2).text())
        bil_pdf = str(Path(self.tmp.name) / "tam_bilanco.pdf")
        self.assertEqual(rap.export_pdf(file_path=bil_pdf), bil_pdf)
        self.assertTrue(Path(bil_pdf).read_bytes().startswith(b"%PDF-"))

        rap.tabs.setCurrentIndex(4)  # Yevmiye Defteri & e-Defter XML / Berat
        self.assertTrue({"madde", "borc", "alacak", "denge"}.issubset(rap._yev_kpi.keys()))
        self.assertIn("YEVMİYE GENEL TOPLAMI", rap.tbl_yevmiye.item(rap.tbl_yevmiye.rowCount() - 1, 4).text())
        self.assertGreater(rap.renumber_yevmiye(), 0)
        xbrl_path = str(Path(self.tmp.name) / "edefter_yevmiye.xml")
        self.assertEqual(rap.export_edefter_xml(file_path=xbrl_path), xbrl_path)
        xbrl_txt = Path(xbrl_path).read_text(encoding="utf-8")
        self.assertIn("<xbrli:xbrl", xbrl_txt)
        self.assertIn("<gl-cor:entryHeader>", xbrl_txt)
        berat_path = str(Path(self.tmp.name) / "edefter_berat.xml")
        self.assertEqual(rap.export_berat_xml(file_path=berat_path), berat_path)
        berat_txt = Path(berat_path).read_text(encoding="utf-8")
        self.assertIn("<edefter:berat", berat_txt)
        self.assertIn("<ds:DigestValue>", berat_txt)
        yev_pdf = str(Path(self.tmp.name) / "yevmiye_defteri.pdf")
        self.assertEqual(rap.export_pdf(file_path=yev_pdf), yev_pdf)
        self.assertTrue(Path(yev_pdf).read_bytes().startswith(b"%PDF-"))

        isl = w.open_module("isletme_defteri")
        self.assertEqual(isl.tabs.count(), 3)
        self.assertTrue({"gelir", "gider", "sonuc", "kdv_denge"}.issubset(isl._isl_kpi.keys()))
        isl.tabs.setCurrentIndex(2)  # İşletme Hesabı Özeti (VUK Md. 194)
        isl_pdf = str(Path(self.tmp.name) / "isletme_ozeti.pdf")
        self.assertEqual(isl.export_pdf(file_path=isl_pdf), isl_pdf)
        self.assertTrue(Path(isl_pdf).read_bytes().startswith(b"%PDF-"))

        bey = w.open_module("beyannameler")
        self.assertTrue({"kdv_durum", "muhsgk", "gecici", "toplam_vergi"}.issubset(bey._bey_kpi.keys()))
        bey_kdv_pdf = str(Path(self.tmp.name) / "bey_kdv.pdf")
        self.assertEqual(bey.export_pdf(file_path=bey_kdv_pdf), bey_kdv_pdf)
        self.assertTrue(Path(bey_kdv_pdf).read_bytes().startswith(b"%PDF-"))
        bey.tabs.setCurrentIndex(2)  # Form Ba / Bs
        bey_babs_pdf = str(Path(self.tmp.name) / "bey_babs.pdf")
        self.assertEqual(bey.export_pdf(file_path=bey_babs_pdf), bey_babs_pdf)
        self.assertTrue(Path(bey_babs_pdf).read_bytes().startswith(b"%PDF-"))

        irs = w.open_module("irsaliye")
        self.assertTrue({"toplam_belge", "bekleyen", "faturalanan", "toplam_tutar"}.issubset(irs._irs_kpi.keys()))
        irs_pdf = str(Path(self.tmp.name) / "irsaliye.pdf")
        self.assertEqual(irs.export_pdf(file_path=irs_pdf), irs_pdf)
        self.assertTrue(Path(irs_pdf).read_bytes().startswith(b"%PDF-"))

        cek = w.open_module("cek_senet")
        self.assertTrue({"giris_toplam", "cikis_toplam", "net_portfoy", "evrak_adedi"}.issubset(cek._cek_kpi.keys()))
        cek_pdf = str(Path(self.tmp.name) / "cek_senet.pdf")
        self.assertEqual(cek.export_pdf(file_path=cek_pdf), cek_pdf)
        self.assertTrue(Path(cek_pdf).read_bytes().startswith(b"%PDF-"))

        dem = w.open_module("demirbas")
        self.assertTrue({"adet", "bedel", "yillik_amort", "net_deger"}.issubset(dem._sk_kpi.keys()))
        dem_pdf = str(Path(self.tmp.name) / "sabit_kiymet.pdf")
        self.assertEqual(dem.export_pdf(file_path=dem_pdf), dem_pdf)
        self.assertTrue(Path(dem_pdf).read_bytes().startswith(b"%PDF-"))

        per = w.open_module("personel_bordro")
        self.assertTrue({"personel", "brut", "sgk_vergi", "net"}.issubset(per._per_kpi.keys()))
        per_pdf = str(Path(self.tmp.name) / "bordro.pdf")
        self.assertEqual(per.export_pdf(file_path=per_pdf), per_pdf)
        self.assertTrue(Path(per_pdf).read_bytes().startswith(b"%PDF-"))
        w.close()

        yd = ErpYeniFirmaDialog(self.repo, profil="MIKRO")
        yd.txt_kod.setText("02_OGR")
        yd.txt_unvan.setText("ÖĞRENCİ UYGULAMA A.Ş.")
        yd._on_save()
        self.assertIsNotNone(yd.created_firma_id)
        assert yd.created_firma_id is not None
        hesaplar = self.repo.list_hesap_plani(yd.created_firma_id)
        self.assertGreater(len(hesaplar), 50)
        yd.close()

    def test_personel_modulu_tam_is_akisi(self) -> None:
        from zirvepardus.apps.mikro_app import launch_mikro_app
        from zirvepardus.ui.erp_forms.personel_module import ErpPersonelKartDialog

        w = launch_mikro_app(self.repo, quick=True)
        assert w is not None
        per = w.open_module("personel_bordro")
        self.assertEqual(per.tabs.count(), 6)

        # 1. Yeni personel kartı ekle + düzenle
        dlg = ErpPersonelKartDialog(self.repo, self.firma_id, profil="MIKRO")
        dlg.txt_sicil.setText("PER-YENI")
        dlg.txt_tc.setText("22222222222")
        dlg.txt_ad.setText("ZEYNEP KAYA")
        dlg.spn_brut.setValue(42000.0)
        dlg._on_save()
        self.assertIsNotNone(dlg.saved_personel_id)
        dlg_edit = ErpPersonelKartDialog(self.repo, self.firma_id, profil="MIKRO", personel_id=dlg.saved_personel_id)
        dlg_edit.txt_gorev.setText("Kıdemli İK Uzmanı")
        dlg_edit._on_save()

        per.refresh_all()
        self.assertGreaterEqual(per.tbl_personel.rowCount(), 3)

        # 2. Aylık puantaj kaydet
        per.tabs.setCurrentIndex(1)
        puan_id = per.save_puantaj()
        self.assertIsNotNone(puan_id)

        # 3. Toplu bordro hesapla + BORDRO GENEL TOPLAMI + Ücret Pusulası PDF
        hesaplanan = per.toplu_bordro_hesapla()
        self.assertGreaterEqual(hesaplanan, 3)
        self.assertIn("BORDRO GENEL TOPLAMI", per.tbl_bordro.item(per.tbl_bordro.rowCount() - 1, 1).text())
        pusula_pdf = str(Path(self.tmp.name) / "pusula.pdf")
        self.assertEqual(per.export_ucret_pusulasi(file_path=pusula_pdf), pusula_pdf)
        self.assertTrue(Path(pusula_pdf).read_bytes().startswith(b"%PDF-"))

        # 4. İzin ve avans kaydet
        self.repo.save_izin(self.firma_id, int(dlg.saved_personel_id), "YILLIK_IZIN", "2026-04-01", "2026-04-05", 5, 1, "Planlı")
        self.repo.save_avans(self.firma_id, int(dlg.saved_personel_id), 2026, 4, "2026-04-10", 3000.0, "BANKA", "Avans")
        per.refresh_izin_avans()
        self.assertGreater(per.tbl_izin.rowCount(), 0)
        self.assertGreater(per.tbl_avans.rowCount(), 0)

        # 5. Kıdem ve İhbar tazminatı hesapla + PDF
        per.tabs.setCurrentIndex(4)
        taz = per.hesapla_tazminat()
        self.assertIsNotNone(taz)
        self.assertGreater(per.tbl_tazminat.rowCount(), 5)
        taz_pdf = str(Path(self.tmp.name) / "tazminat.pdf")
        self.assertEqual(per.export_pdf(file_path=taz_pdf), taz_pdf)
        self.assertTrue(Path(taz_pdf).read_bytes().startswith(b"%PDF-"))

        # 6. Mevzuat parametrelerini kaydet
        per.tabs.setCurrentIndex(5)
        self.assertGreater(per.save_parametreler(), 0)
        w.close()

    def test_stok_fatura_siparis_irsaliye_tam_is_akisi(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.apps.mikro_app import launch_mikro_app

        # 1. Logo Tiger 3: Stok / Depo / Transfer / Sayım
        wl = launch_logo_tiger_app(self.repo, quick=True)
        assert wl is not None
        stk = wl.open_module("stok")
        self.assertEqual(stk.tabs.count(), 4)
        self.assertTrue({"kart_adedi", "toplam_miktar", "envanter_degeri", "kritik_stok"}.issubset(stk._stok_kpi.keys()))

        stk.txt_depo_kod.setText("ANKARA")
        stk.txt_depo_ad.setText("Ankara Şube Deposu")
        self.assertIsNotNone(stk.save_depo())

        idx_tr = stk.cmb_tr_giris.findData("ANKARA")
        if idx_tr >= 0:
            stk.cmb_tr_giris.setCurrentIndex(idx_tr)
        stk.spn_tr_miktar.setValue(1.0)
        self.assertIsNotNone(stk.save_transfer())

        self.assertIsNotNone(stk.save_sayim())
        stk_pdf = str(Path(self.tmp.name) / "stok_envanter.pdf")
        self.assertEqual(stk.export_pdf(file_path=stk_pdf), stk_pdf)
        self.assertTrue(Path(stk_pdf).read_bytes().startswith(b"%PDF-"))

        # 2. Fatura KPI + UBL-TR XML + PDF
        fat = wl.open_module("fatura")
        self.assertTrue({"satis_toplam", "alis_toplam", "kdv_toplam", "evrak_adedi"}.issubset(fat._fat_kpi.keys()))
        ubl_path = str(Path(self.tmp.name) / "efatura.xml")
        self.assertEqual(fat.export_ubl_xml(file_path=ubl_path), ubl_path)
        self.assertIn("<Invoice", Path(ubl_path).read_text(encoding="utf-8"))
        fat_pdf = str(Path(self.tmp.name) / "faturalar_logo.pdf")
        self.assertEqual(fat.export_pdf(file_path=fat_pdf), fat_pdf)
        self.assertTrue(Path(fat_pdf).read_bytes().startswith(b"%PDF-"))
        wl.close()

        # 3. Mikro Jump: 3 sekmeli Sipariş & İrsaliye Merkezi + Evrak PDF + Faturalaştırma
        wm = launch_mikro_app(self.repo, quick=True)
        assert wm is not None
        wm.txt_mikro_kod.setText("014100")
        wm._on_code_entered()
        self.assertEqual(wm._open_tabs["stok"].tabs.currentIndex(), 2)

        cari_id = int(self.repo.list_cariler(self.firma_id)[0]["id"])
        s0 = self.repo.list_stoklar(self.firma_id)[0]
        kalem = [{"stok_id": int(s0["id"]), "stok_kodu": s0["kod"], "stok_adi": s0["ad"], "miktar": 2.0, "birim_fiyat": 1500.0, "kdv_orani": 20.0}]
        self.repo.save_irsaliye_siparis(self.firma_id, "SIP-2026-01", "SIPARIS_ALINAN", "2026-04-05", cari_id=cari_id, kalemler=kalem)
        self.repo.save_irsaliye_siparis(self.firma_id, "IRS-2026-01", "IRSALIYE_SATIS", "2026-04-06", cari_id=cari_id, kalemler=kalem)

        irs = wm.open_module("irsaliye")
        self.assertEqual(irs.tabs.count(), 3)
        self.assertGreater(irs.tbl_irsaliye.rowCount(), 0)
        self.assertGreater(irs.tbl_siparis.rowCount(), 0)
        irs_evrak_pdf = str(Path(self.tmp.name) / "sevk_irsaliyesi.pdf")
        self.assertEqual(irs.export_selected_belge_pdf(file_path=irs_evrak_pdf), irs_evrak_pdf)
        self.assertTrue(Path(irs_evrak_pdf).read_bytes().startswith(b"%PDF-"))
        irs.faturalastir_secili()

        mfat = wm.open_module("fatura")
        self.assertTrue({"satis_toplam", "alis_toplam", "kdv_toplam", "evrak_adedi"}.issubset(mfat._fat_kpi.keys()))
        wm.close()

    def test_gelismis_muhasebeci_mali_takvimi(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.apps.mikro_app import launch_mikro_app
        from zirvepardus.ui.erp_forms.mali_takvim_module import ErpMaliTakvimWidget

        wl = launch_logo_tiger_app(self.repo, quick=True)
        assert wl is not None
        tak = wl.open_module("mali_takvim")
        self.assertIsInstance(tak, ErpMaliTakvimWidget)
        self.assertTrue({"toplam", "yaklasan", "tamamlanan", "geciken"}.issubset(tak._takvim_kpi.keys()))
        self.assertGreaterEqual(tak.table.rowCount(), 5)

        onceki = tak.table.rowCount()
        tak.txt_baslik.setText("Müşteri KDV Mizan Kontrolü")
        tak.txt_ack.setText("SMMM Öncelikli Görev")
        self.assertIsNotNone(tak.add_custom_task())
        self.assertEqual(tak.table.rowCount(), onceki + 1)

        tak.table.selectRow(0)
        tak.toggle_selected_status()
        self.assertIn("TAMAMLANDI", tak.table.item(0, 5).text())

        tak_pdf = str(Path(self.tmp.name) / "mali_takvim.pdf")
        self.assertEqual(tak.export_pdf(file_path=tak_pdf), tak_pdf)
        self.assertTrue(Path(tak_pdf).read_bytes().startswith(b"%PDF-"))
        wl.close()

        wm = launch_mikro_app(self.repo, quick=True)
        assert wm is not None
        wm.txt_mikro_kod.setText("192000")
        wm._on_code_entered()
        self.assertIsInstance(wm._open_tabs.get("mali_takvim"), ErpMaliTakvimWidget)
        wm.close()

        from zirvepardus.apps.launcher import launch_selected_app

        wz = launch_selected_app("zirve", self.repo, quick=True)
        assert wz is not None
        z_tak = wz.open_module("mali_takvim")
        self.assertIsInstance(z_tak, ErpMaliTakvimWidget)
        self.assertGreaterEqual(z_tak.table.rowCount(), 5)
        wz.close()

    def test_veri_aktarim_ve_donem_sonu_kapanis_sihirbazlari(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.apps.mikro_app import launch_mikro_app
        from zirvepardus.ui.erp_forms.donem_ve_aktarim_module import ErpDonemSonuWidget, ErpVeriAktarimWidget

        wl = launch_logo_tiger_app(self.repo, quick=True)
        assert wl is not None

        # 1. Toplu Excel/CSV Veri Aktarım & Açılış Fişi Sihirbazı
        akt = wl.open_module("veri_aktarim")
        self.assertIsInstance(akt, ErpVeriAktarimWidget)
        self.assertTrue({"mevcut_cari", "mevcut_stok", "hazir_satir", "son_islem"}.issubset(akt._akt_kpi.keys()))
        tpl = str(Path(self.tmp.name) / "cari_sablon.csv")
        self.assertEqual(akt.export_template_csv(0, file_path=tpl), tpl)
        self.assertTrue(Path(tpl).exists())

        akt.fill_sample_cari()
        self.assertEqual(akt.import_cariler_from_table(), 2)
        akt.fill_sample_stok()
        self.assertEqual(akt.import_stoklar_from_table(), 2)
        akt.fill_sample_mizan()
        fis_id = akt.create_acilis_fisi_from_table()
        self.assertIsNotNone(fis_id)

        # 2. Dönem Sonu 7/A Yansıtma, 690 Kapatma ve Kapanış Sihirbazı
        ds = wl.open_module("donem_sonu")
        self.assertIsInstance(ds, ErpDonemSonuWidget)
        self.assertTrue({"maliyet_7a", "gelir_6xx", "gider_6xx", "net_sonuc"}.issubset(ds._ds_kpi.keys()))

        # 770.01'e örnek bir maliyet kaydı atıp 7/A -> 690 -> Kapanış zincirini uçtan uca test et
        ds._ensure_detay_hesap("770.01", "Genel Yönetim Giderleri", "MALIYET")
        ds._ensure_detay_hesap("100.01", "Merkez Kasa", "AKTIF")
        self.repo.save_muhasebe_fisi(
            self.firma_id,
            "MAHSUP",
            "2026-12-15",
            "Örnek 7/A Genel Yönetim Gideri",
            [
                {"hesap_kodu": "770.01", "aciklama": "Yönetim Gideri", "borc": 5000.0, "alacak": 0.0},
                {"hesap_kodu": "100.01", "aciklama": "Nakit Ödeme", "borc": 0.0, "alacak": 5000.0},
            ],
        )
        self.assertIsNotNone(ds.post_yansitma_fisi())
        self.assertIsNotNone(ds.post_690_kapatma_fisi())
        self.assertIsNotNone(ds.post_kapanis_fisi())

        ds_pdf = str(Path(self.tmp.name) / "donem_sonu.pdf")
        self.assertEqual(ds.export_pdf(file_path=ds_pdf), ds_pdf)
        self.assertTrue(Path(ds_pdf).read_bytes().startswith(b"%PDF-"))
        wl.close()

        # 3. Mikro Jump kodlarıyla erişim (088000 ve 502100)
        wm = launch_mikro_app(self.repo, quick=True)
        assert wm is not None
        wm.txt_mikro_kod.setText("088000")
        wm._on_code_entered()
        self.assertIsInstance(wm._open_tabs.get("donem_sonu"), ErpDonemSonuWidget)
        wm.txt_mikro_kod.setText("502100")
        wm._on_code_entered()
        self.assertIsInstance(wm._open_tabs.get("veri_aktarim"), ErpVeriAktarimWidget)
        wm.close()

    def test_finans_yaslandirma_mutabakat_ve_kur_degerleme(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.apps.mikro_app import launch_mikro_app
        from zirvepardus.ui.erp_forms.finans_analiz_module import ErpFinansAnalizWidget

        wl = launch_logo_tiger_app(self.repo, quick=True)
        assert wl is not None
        fa = wl.open_module("finans_analiz")
        self.assertIsInstance(fa, ErpFinansAnalizWidget)
        self.assertEqual(fa.tabs.count(), 4)
        self.assertTrue({"toplam_alacak", "toplam_borc", "vade_90", "net_isletme"}.issubset(fa._fa_kpi.keys()))

        # 1. Cari Yaşlandırma
        self.assertGreater(fa.tbl_yaslandirma.rowCount(), 1)
        self.assertIn(
            "YAŞLANDIRMA GENEL TOPLAMI",
            fa.tbl_yaslandirma.item(fa.tbl_yaslandirma.rowCount() - 1, 1).text(),
        )

        # 2. Mutabakat & Resmî Mutabakat Mektubu PDF
        fa.tabs.setCurrentIndex(1)
        self.assertGreater(fa.tbl_mutabakat.rowCount(), 0)
        mut_pdf = str(Path(self.tmp.name) / "mutabakat_mektubu.pdf")
        self.assertEqual(fa.export_mutabakat_mektubu_pdf(file_path=mut_pdf), mut_pdf)
        self.assertTrue(Path(mut_pdf).read_bytes().startswith(b"%PDF-"))

        # 3. Döviz & 646/656 Kur Değerleme Fişi
        fa.tabs.setCurrentIndex(2)
        fa.tbl_kur.item(0, 2).setText("1000")
        fa.tbl_kur.item(0, 3).setText("38.00")
        fa.tbl_kur.item(0, 4).setText("40.50")
        kur_fis_id = fa.post_kur_degerleme_fisi()
        self.assertIsNotNone(kur_fis_id)

        # 4. CFO Rasyolar & Genel PDF
        fa.tabs.setCurrentIndex(3)
        self.assertGreaterEqual(fa.tbl_rasyo.rowCount(), 6)
        fa_pdf = str(Path(self.tmp.name) / "finans_analiz.pdf")
        self.assertEqual(fa.export_pdf(file_path=fa_pdf), fa_pdf)
        self.assertTrue(Path(fa_pdf).read_bytes().startswith(b"%PDF-"))
        wl.close()

        wm = launch_mikro_app(self.repo, quick=True)
        assert wm is not None
        wm.txt_mikro_kod.setText("044100")
        wm._on_code_entered()
        self.assertIsInstance(wm._open_tabs.get("finans_analiz"), ErpFinansAnalizWidget)
        wm.close()

    def test_fonksiyon_tuslari_ve_zengin_formlar(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.apps.mikro_app import launch_mikro_app
        from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoMalzemeKartForm
        from zirvepardus.ui.erp_forms.mikro_forms import MikroCariKartForm, MikroStokKartForm

        lm = LogoMalzemeKartForm(self.repo, self.firma_id)
        self.assertEqual(lm.tabs.count(), 3)
        ean = lm._generate_ean13()
        self.assertEqual(len(ean), 13)
        self.assertTrue(ean.startswith("869"))
        lm.spn_alis.setValue(1000.0)
        lm._apply_markup(35)
        self.assertEqual(lm.spn_satis.value(), 1350.0)
        self.assertIn("35,0", lm.lbl_marj.text())
        lm.close()

        ms = MikroStokKartForm(self.repo, self.firma_id)
        self.assertEqual(ms.tabs.count(), 3)
        ms_ean = ms._generate_ean13()
        self.assertEqual(len(ms_ean), 13)
        ms.spn_alis.setValue(200.0)
        ms._apply_markup(50)
        self.assertEqual(ms.spn_satis.value(), 300.0)
        ms.close()

        mc = MikroCariKartForm(self.repo, self.firma_id)
        self.assertEqual(mc.tabs.count(), 3)
        mc.txt_vkn.setText("1234567890")
        self.assertIn("VKN", mc.lbl_vkn_durum.text())
        mc.txt_vkn.setText("12345678901")
        self.assertIn("TCKN", mc.lbl_vkn_durum.text())
        mc.close()

        wl = launch_logo_tiger_app(self.repo, quick=True)
        assert wl is not None
        wl.open_module("cari")
        wl._dispatch_active("FIND")
        wl._dispatch_active("REFRESH")
        wl.close()

        wm = launch_mikro_app(self.repo, quick=True)
        assert wm is not None
        wm._dispatch_active("MENU_CODE")
        wm.open_module("cari")
        wm._dispatch_active("FIND")
        wm._dispatch_active("REFRESH")
        wm.close()

    def test_uretim_bom_proje_ve_muhasebe_sablonlari(self) -> None:
        from zirvepardus.apps.logo_tiger_app import launch_logo_tiger_app
        from zirvepardus.apps.mikro_app import launch_mikro_app
        from zirvepardus.ui.erp_forms.logo_modules import LogoMuhasebeFisiDialog
        from zirvepardus.ui.erp_forms.mikro_modules import MikroMuhasebeFisiDialog
        from zirvepardus.ui.erp_forms.uretim_proje_module import ErpUretimProjeWidget

        # 1. Muhasebe Fişi Şablonları, KDV Ayır ve Satır Kopyala
        d_logo = LogoMuhasebeFisiDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(d_logo.apply_selected_template(), 2)
        d_logo.tbl.selectRow(0)
        onceki = d_logo.tbl.rowCount()
        d_logo.duplicate_current_row()
        self.assertEqual(d_logo.tbl.rowCount(), onceki + 1)
        self.assertTrue(d_logo.split_kdv_current_row(20.0))
        d_logo.close()

        d_mik = MikroMuhasebeFisiDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(d_mik.apply_selected_template(), 2)
        d_mik.close()

        # 2. Üretim / Reçete (BOM) & Proje Kârlılığı (021100)
        wl = launch_logo_tiger_app(self.repo, quick=True)
        assert wl is not None
        up = wl.open_module("uretim_proje")
        self.assertIsInstance(up, ErpUretimProjeWidget)
        self.assertEqual(up.tabs.count(), 3)
        self.assertTrue({"recete_adedi", "uretim_emri", "toplam_maliyet", "aktif_proje"}.issubset(up._up_kpi.keys()))

        self.assertIsNotNone(up.add_recete_line())
        self.assertIsNotNone(up.create_uretim_emri())
        self.assertIsNotNone(up.complete_selected_emir())
        up.txt_prj_ad.setText("Kurumsal ERP Dönüşüm Projesi")
        up.spn_prj_butce.setValue(100000.0)
        up.spn_prj_gelir.setValue(140000.0)
        up.spn_prj_gider.setValue(85000.0)
        self.assertIsNotNone(up.add_proje())
        up_pdf = str(Path(self.tmp.name) / "uretim_proje.pdf")
        self.assertEqual(up.export_pdf(file_path=up_pdf), up_pdf)
        self.assertTrue(Path(up_pdf).read_bytes().startswith(b"%PDF-"))
        wl.close()

        wm = launch_mikro_app(self.repo, quick=True)
        assert wm is not None
        wm.txt_mikro_kod.setText("021100")
        wm._on_code_entered()
        self.assertIsInstance(wm._open_tabs.get("uretim_proje"), ErpUretimProjeWidget)
        wm.close()

    def test_akilli_smmm_muhasebe_fisi_araclari(self) -> None:
        from PyQt5 import QtWidgets
        from zirvepardus.ui.erp_forms.logo_modules import LogoMuhasebeBrowser, LogoMuhasebeFisiDialog
        from zirvepardus.ui.erp_forms.mikro_modules import MikroMuhasebeBrowser, MikroMuhasebeFisiDialog
        from zirvepardus.ui.erp_forms.smmm_fis_tools import (
            SMMM_SABLONLAR,
            audit_voucher_rows,
            build_smmm_template_rows,
        )

        # 1. Tüm SMMM şablonları dengeli ve geçerli satır üretmeli
        self.assertEqual(len(SMMM_SABLONLAR), 8)
        for key, _, _, _ in SMMM_SABLONLAR:
            res = build_smmm_template_rows(self.repo, self.firma_id, key, tutar=15000.0)
            satirlar = res["satirlar"]
            self.assertGreaterEqual(len(satirlar), 2)
            tb = round(sum(float(s["borc"]) for s in satirlar), 2)
            ta = round(sum(float(s["alacak"]) for s in satirlar), 2)
            self.assertAlmostEqual(tb, ta, places=2, msg=f"{key} şablonu dengeli değil")

        # 2. Canlı SMMM Denetim kuralları
        a_err = audit_voucher_rows(
            self.repo,
            self.firma_id,
            [{"hesap_kodu": "999.99", "borc": 100.0, "alacak": 0.0}],
        )
        self.assertEqual(a_err["durum"], "error")

        a_warn = audit_voucher_rows(
            self.repo,
            self.firma_id,
            [
                {"hesap_kodu": "100.01", "borc": 8500.0, "alacak": 0.0},
                {"hesap_kodu": "120.01", "borc": 0.0, "alacak": 8500.0},
            ],
        )
        self.assertEqual(a_warn["durum"], "warning")

        a_ok = audit_voucher_rows(
            self.repo,
            self.firma_id,
            [
                {"hesap_kodu": "102.01", "borc": 8500.0, "alacak": 0.0},
                {"hesap_kodu": "120.01", "borc": 0.0, "alacak": 8500.0},
            ],
        )
        self.assertEqual(a_ok["durum"], "ok")

        # 3. LogoMuhasebeFisiDialog akıllı araçlar + kaydet + ters kayıt
        d_logo = LogoMuhasebeFisiDialog(self.repo, self.firma_id)
        d_logo.cmb_sablon.setCurrentIndex(d_logo.cmb_sablon.findData("MAAS"))
        d_logo.spn_sablon_tutar.setValue(20000.0)
        self.assertEqual(d_logo.apply_selected_template(), 4)
        self.assertIn("SMMM Denetim Tamam", d_logo.lbl_audit.text())

        # Col 0 yazınca Hesap Adı otomatik dolmalı
        d_logo.tbl.setItem(0, 0, QtWidgets.QTableWidgetItem("102.01"))
        self.assertIn("BANKA", d_logo.tbl.item(0, 1).text().upper())

        # %10 KDV ayırma
        d_logo.tbl.selectRow(0)
        self.assertTrue(d_logo.split_kdv_current_row(10.0))
        self.assertEqual(d_logo.tbl.item(1, 0).text(), "191.10")

        # Ters çevirme ve kaydetme
        self.assertGreaterEqual(d_logo.reverse_all_rows(), 2)
        d_logo.apply_selected_template()
        d_logo._on_save()
        self.assertIsNotNone(d_logo.saved_fis_id)

        br_logo = LogoMuhasebeBrowser(self.repo, self.firma_id, close_cb=lambda: None)
        br_logo.table.selectRow(0)
        ters_id = br_logo.create_ters_kayit_selected()
        self.assertIsNotNone(ters_id)
        ters_fis = self.repo.get_muhasebe_fisi(int(ters_id))
        self.assertIsNotNone(ters_fis)
        self.assertIn("TERS KAYIT", ters_fis["aciklama"])
        br_logo.close()

        # 4. MikroMuhasebeFisiDialog + MikroMuhasebeBrowser Ters Kayıt
        d_mik = MikroMuhasebeFisiDialog(self.repo, self.firma_id)
        d_mik.cmb_sablon.setCurrentIndex(d_mik.cmb_sablon.findData("POS_TAHSIL"))
        d_mik.spn_sablon_tutar.setValue(10000.0)
        self.assertEqual(d_mik.apply_selected_template(), 3)
        d_mik._on_save()
        self.assertIsNotNone(d_mik.saved_fis_id)

        br_mik = MikroMuhasebeBrowser(self.repo, self.firma_id, close_cb=lambda: None)
        br_mik.table.selectRow(0)
        self.assertIsNotNone(br_mik.create_ters_kayit_selected())
        br_mik.close()

    def test_gelismis_ana_moduller_ve_tiger_form_gorunumu(self) -> None:
        from zirvepardus.apps.logo_tiger_app import (
            LogoBankaBrowser,
            LogoCariBrowser,
            LogoKasaBrowser,
        )
        from zirvepardus.ui.erp_forms.logo_modules import LogoFaturaBrowser, LogoFaturaFisiDialog
        from zirvepardus.ui.erp_forms.logo_tiger_forms import (
            LogoBankaFisiForm,
            LogoCariKartForm,
            LogoKasaFisiForm,
            LogoMalzemeKartForm,
        )
        from zirvepardus.ui.erp_forms.stok_depo_module import ErpStokYonetimWidget

        # 1. LogoCariKartForm otomatik kod üretimi
        c_frm = LogoCariKartForm(self.repo, self.firma_id)
        kod1 = c_frm.generate_next_cari_code()
        self.assertTrue(kod1.startswith("120.01."))
        c_frm.cmb_tip.setCurrentIndex(c_frm.cmb_tip.findData("SATICI"))
        kod2 = c_frm.generate_next_cari_code()
        self.assertTrue(kod2.startswith("320.01."))
        c_frm.close()

        # 2. LogoMalzemeKartForm EAN-13 barkod ve fiyat/marj analizi
        m_frm = LogoMalzemeKartForm(self.repo, self.firma_id)
        barkod = m_frm.generate_ean13_barcode()
        self.assertEqual(len(barkod), 13)
        self.assertTrue(barkod.startswith("869"))
        m_frm.spn_alis.setValue(100.0)
        m_frm.spn_satis.setValue(150.0)
        self.assertIn("KDV Dahil", m_frm.lbl_fiyat_analiz.text())
        self.assertIn("50,0", m_frm.lbl_fiyat_analiz.text())
        m_frm.close()

        # 3. LogoKasaFisiForm & LogoBankaFisiForm döviz + cari bakiye çekme
        k_frm = LogoKasaFisiForm(self.repo, self.firma_id)
        self.assertGreaterEqual(k_frm.cmb_doviz.count(), 3)
        self.assertGreaterEqual(k_frm.fill_from_cari_balance(), 0.0)
        k_frm.close()

        b_frm = LogoBankaFisiForm(self.repo, self.firma_id)
        self.assertGreaterEqual(b_frm.cmb_doviz.count(), 3)
        b_frm.close()

        # 4. LogoFaturaFisiDialog genel iskonto + döviz + senaryo
        f_frm = LogoFaturaFisiDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(f_frm.cmb_doviz.count(), 3)
        self.assertGreaterEqual(f_frm.cmb_efat_senaryo.count(), 3)
        stoklar = self.repo.list_stoklar(self.firma_id)
        if stoklar:
            f_frm._apply_stok_to_row(0, stoklar[0])
            net_iskontosuz = f_frm.lbl_net.text()
            f_frm.spn_genel_isk.setValue(10.0)
            self.assertNotEqual(f_frm.lbl_net.text(), net_iskontosuz)
        f_frm.close()

        # 5. Ana Browser modülleri (Cari, Kasa, Banka, Fatura, Stok)
        cb = LogoCariBrowser(self.repo, self.firma_id, close_cb=lambda: None)
        self.assertTrue(cb.pnl_cari_detay.isEnabled())
        self.assertGreaterEqual(cb.cmb_tip_filtre.count(), 4)
        self.assertGreaterEqual(cb.cmb_bakiye_filtre.count(), 4)
        cb.cmb_tip_filtre.setCurrentIndex(cb.cmb_tip_filtre.findData("ALICI"))
        cb.close()

        kb = LogoKasaBrowser(self.repo, self.firma_id, close_cb=lambda: None)
        self.assertGreaterEqual(kb.cmb_kasa_filtre.count(), 1)
        self.assertGreaterEqual(kb.cmb_yon_filtre.count(), 3)
        kb.close()

        bb = LogoBankaBrowser(self.repo, self.firma_id, close_cb=lambda: None)
        self.assertGreaterEqual(bb.cmb_banka_filtre.count(), 1)
        self.assertGreaterEqual(bb.cmb_yon_filtre.count(), 3)
        bb.close()

        fb = LogoFaturaBrowser(self.repo, self.firma_id, close_cb=lambda: None)
        self.assertIn("Seçili Fatura", fb.lbl_fatura_detay.text())
        fb.close()

        sw = ErpStokYonetimWidget(self.repo, self.firma_id, close_cb=lambda: None, profil="LOGO_TIGER")
        self.assertGreaterEqual(sw.cmb_stok_durum.count(), 3)
        sw.cmb_stok_durum.setCurrentIndex(sw.cmb_stok_durum.findData("KRITIK"))
        sw.close()

    def test_akilli_item_picker_ve_form_secicileri(self) -> None:
        from PyQt5 import QtWidgets
        from zirvepardus.ui.erp_forms.logo_modules import LogoFaturaFisiDialog
        from zirvepardus.ui.erp_forms.pickers import (
            ErpCariKodWidget,
            ErpCariPickerDialog,
            ErpStokKodWidget,
            ErpStokPickerDialog,
            smart_match,
        )
        from zirvepardus.ui.widgets import ItemPickerDialog, attach_hesap_picker

        # 1. Türkçe-duyarlı çok kelimeli arama
        self.assertTrue(smart_match("sirket 120", "120.01.001", "Anadolu Şirketi"))
        self.assertFalse(smart_match("ankara 999", "120.01.001", "Anadolu Şirketi"))

        # Benzersiz cari ve stok ekle
        self.repo.upsert_cari(self.firma_id, "120.99.001", "Eşsiz Güneş Enerji A.Ş.", cari_tipi="ALICI", risk_limiti=50000.0)
        self.repo.upsert_stok(self.firma_id, "STK-999", "Özel Lazer Tarayıcı Pro", alis_fiyati=2000.0, satis_fiyati=3000.0, kdv_orani=20.0)

        # 2. ErpStokPickerDialog
        sp = ErpStokPickerDialog(self.repo, self.firma_id, profil="LOGO_TIGER")
        self.assertGreaterEqual(sp.cmb_durum.count(), 3)
        self.assertGreaterEqual(sp.cmb_sira.count(), 4)
        sp.txt_ara.setText("lazer tarayici")
        self.assertEqual(sp.table.rowCount(), 1)
        self.assertIn("KDV Dahil Satış", sp.lbl_preview.text())
        self.assertIn("1 malzeme", sp.lbl_count.text())
        sp.close()

        # 3. ErpCariPickerDialog
        cp = ErpCariPickerDialog(self.repo, self.firma_id, profil="LOGO_TIGER")
        self.assertGreaterEqual(cp.cmb_tip.count(), 6)
        cp.txt_ara.setText("gunes enerji")
        self.assertEqual(cp.table.rowCount(), 1)
        self.assertIn("Bakiye:", cp.lbl_preview.text())
        self.assertIn("1 cari", cp.lbl_count.text())
        cp.close()

        # 4. ErpCariKodWidget & ErpStokKodWidget akıllı tek-eşleşme + QCompleter + rozet
        cw = ErpCariKodWidget(self.repo, self.firma_id)
        self.assertIsNotNone(cw.txt_kod.completer())
        cw.txt_kod.setText("gunes enerji")
        cw._resolve_by_code()
        self.assertEqual(cw.txt_kod.text(), "120.99.001")
        self.assertFalse(cw.lbl_bakiye.isHidden())
        self.assertIn("Bakiye:", cw.lbl_bakiye.text())

        sw_kod = ErpStokKodWidget(self.repo, self.firma_id)
        self.assertIsNotNone(sw_kod.txt_kod.completer())
        sw_kod.txt_kod.setText("lazer tarayici")
        sw_kod._resolve_by_code()
        self.assertEqual(sw_kod.txt_kod.text(), "STK-999")
        self.assertFalse(sw_kod.lbl_stok_bilgi.isHidden())
        self.assertIn("Stok:", sw_kod.lbl_stok_bilgi.text())

        # 5. attach_hesap_picker QCompleter & canlı doğrulama etiketi
        le_hesap = QtWidgets.QLineEdit()
        box = attach_hesap_picker(le_hesap, self.repo, self.firma_id)
        self.assertIsNotNone(le_hesap.completer())
        le_hesap.setText("100.01")
        self.assertIn("✓", box.lbl_hesap_ad.text())
        le_hesap.setText("999.99")
        self.assertIn("Tanımsız", box.lbl_hesap_ad.text())

        # 6. ItemPickerDialog Türkçe arama & sayaç
        ip = ItemPickerDialog(
            "Test Picker",
            ["Kod", "Ad"],
            [(1, ["100", "Çelik Çatı Profili"]), (2, ["200", "Alüminyum Ray"])],
        )
        ip.txt_ara.setText("celik cati")
        self.assertEqual(ip.table.rowCount(), 1)
        self.assertIn("1 kayıt", ip.lbl_count.text())
        ip.close()

        # 7. LogoFaturaFisiDialog akıllı tek-eşleşme cari/stok & bakiye rozeti
        ff = LogoFaturaFisiDialog(self.repo, self.firma_id)
        ff.txt_cari_kod.setText("gunes enerji")
        ff._resolve_cari_by_code()
        self.assertEqual(ff.txt_cari_kod.text(), "120.99.001")
        self.assertIn("Bakiye:", ff.lbl_cari_bakiye.text())
        ff.tbl.setItem(0, 0, QtWidgets.QTableWidgetItem("lazer tarayici"))
        self.assertEqual(ff.tbl.item(0, 0).text(), "STK-999")
        ff.close()

    def test_zirve_finansman_gercek_ekran_modulleri(self) -> None:
        from zirvepardus.ui.finans_kasa_banka import BankaModuleWidget
        from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveCariDekontDialog,
            ZirveMuavinTabWidget,
            ZirveSiparisRaporDialog,
            ZirveTopluFaturaDialog,
        )

        # 1. ZirveCariDekontDialog
        self.repo.upsert_cari(self.firma_id, "120.77.001", "Zirve Test Cari 1", cari_tipi="ALICI")
        self.repo.upsert_cari(self.firma_id, "120.77.002", "Zirve Test Cari 2", cari_tipi="ALICI")
        self.repo.upsert_stok(self.firma_id, "STK-777", "Zirve Hizmet Kalemi", alis_fiyati=500.0, satis_fiyati=1000.0, kdv_orani=20.0)

        dk = ZirveCariDekontDialog(self.repo, self.firma_id, default_tur="BORC_DEKONTU")
        dk.spn_tutar.setValue(3200.0)
        dk.txt_aciklama.setText("Vade farkı borç dekontu")
        hid = dk.save_dekont(close_after=True)
        self.assertIsNotNone(hid)
        self.assertEqual(len(dk.saved_ids), 1)
        dk.close()

        # 2. ZirveTopluFaturaDialog (2 işaretli cariye toplu fatura)
        tf = ZirveTopluFaturaDialog(self.repo, self.firma_id)
        tf._select_all_cariler()
        stok_777 = next(s for s in self.repo.list_stoklar(self.firma_id) if s["kod"] == "STK-777")
        tf.add_stok_row(stok_777, miktar=2.0)
        created = tf.create_bulk_invoices()
        self.assertGreaterEqual(len(created), 2)
        tf.close()

        # 3. ZirveSiparisRaporDialog
        sr = ZirveSiparisRaporDialog(self.repo, self.firma_id)
        self.assertEqual(len(sr.rapor_radios), 8)
        self.assertGreaterEqual(sr.run_report(), 0)
        sr.clear_filters()
        sr.close()

        # 4. ZirveMuavinTabWidget + GenelMuhasebeWidget entegrasyonu
        gm = GenelMuhasebeWidget(self.repo, self.firma_id, close_cb=lambda: None)
        self.assertIsInstance(gm.muavin_tab, ZirveMuavinTabWidget)
        gm.muavin_tab.txt_hesap_kod.setText("100.01")
        self.assertGreaterEqual(gm.muavin_tab.refresh_muavin(), 0)
        self.assertIn("Dönem Toplamı", gm.muavin_tab.lbl_muavin_ozet.text())
        gm.close()

        # 5. BankaModuleWidget POS Hareketleri + Banka Kredileri
        bm = BankaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None)
        self.assertTrue(hasattr(bm, "tbl_pos"))
        self.assertTrue(hasattr(bm, "tbl_kredi_plan"))
        bm.spn_kredi_vade.setValue(6)
        self.assertEqual(bm.hesapla_kredi_plani(), 6)
        bm.close()

    def test_ortak_sekmeli_giris_ile_bagimsiz_uygulama_baslatma(self) -> None:
        from zirvepardus.app import create_app_window_for_profile
        from zirvepardus.apps.logo_tiger_app import LogoTigerMainWindow
        from zirvepardus.apps.mikro_app import MikroMainWindow
        from zirvepardus.ui.login_firma import FirmaSecimDialog
        from zirvepardus.ui.main_window import MainWindow

        dlg = FirmaSecimDialog(self.repo, aktif_firma_id=self.firma_id)
        dlg.erp_login_tabs.setCurrentIndex(1)
        self.assertEqual(dlg.secilen_profil, "LOGO_TIGER")
        dlg.erp_login_tabs.setCurrentIndex(2)
        self.assertEqual(dlg.secilen_profil, "MIKRO")
        dlg.erp_login_tabs.setCurrentIndex(0)
        self.assertEqual(dlg.secilen_profil, "KLASIK")
        dlg.close()

        w_zirve = create_app_window_for_profile(self.repo, self.firma_id, "SERVER", "KLASIK")
        w_logo = create_app_window_for_profile(self.repo, self.firma_id, "SERVER", "LOGO_TIGER")
        w_mikro = create_app_window_for_profile(self.repo, self.firma_id, "SERVER", "MIKRO")
        self.assertIsInstance(w_zirve, MainWindow)
        self.assertIsInstance(w_logo, LogoTigerMainWindow)
        self.assertIsInstance(w_mikro, MikroMainWindow)
        w_zirve.close()
        w_logo.close()
        w_mikro.close()

    def test_zirve_cari_ve_kasa_alt_fis_diyaloglari(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveCariAcilisFisiDialog,
            ZirveCariOdemeTahsilatDialog,
            ZirveCariVirmanDialog,
            ZirveKasaAcilisDialog,
            ZirveKasaVirmanDialog,
        )

        # 1. Cari Ödeme / Tahsilat
        d_od = ZirveCariOdemeTahsilatDialog(self.repo, self.firma_id, default_tur="TAHSILAT")
        d_od.spn_tutar.setValue(750.0)
        self.assertIsNotNone(d_od.save_fis(close_after=False))
        d_od.close()

        # 2. Cari Virman (en az 2 cari var)
        cariler = self.repo.list_cariler(self.firma_id)
        if len(cariler) >= 2:
            d_vr = ZirveCariVirmanDialog(self.repo, self.firma_id)
            d_vr.spn_tutar.setValue(500.0)
            ids_v = d_vr.save_virman(close_after=False)
            self.assertIsNotNone(ids_v)
            self.assertEqual(len(ids_v), 2)
            d_vr.close()

        # 3. Cari Açılış Fişi
        d_ac = ZirveCariAcilisFisiDialog(self.repo, self.firma_id)
        d_ac.spn_tutar.setValue(1200.0)
        self.assertIsNotNone(d_ac.save_acilis(close_after=False))
        d_ac.close()

        # 4. Kasa Açılış Fişi
        d_ka = ZirveKasaAcilisDialog(self.repo, self.firma_id)
        d_ka.spn_tutar.setValue(2500.0)
        self.assertIsNotNone(d_ka.save_acilis(close_after=False))
        d_ka.close()

        # 5. Kasa Virman (2. kasa ekle ve virman yap)
        self.repo.upsert_kasa(self.firma_id, "K02", "DOLAR KASASI", "USD", "100.02")
        d_kv = ZirveKasaVirmanDialog(self.repo, self.firma_id)
        d_kv.spn_tutar.setValue(300.0)
        kv_ids = d_kv.save_virman(close_after=False)
        self.assertIsNotNone(kv_ids)
        self.assertEqual(len(kv_ids), 2)
        d_kv.close()

    def test_zirve_banka_virman_toplu_dekont_ve_aylik_ozet(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveAylikOzetDialog,
            ZirveBankaAcilisDialog,
            ZirveBankaVirmanDialog,
            ZirveTopluDekontDialog,
        )

        # 1. Banka Açılış & Virman
        d_ba = ZirveBankaAcilisDialog(self.repo, self.firma_id)
        d_ba.spn_tutar.setValue(4000.0)
        self.assertIsNotNone(d_ba.save_acilis(close_after=False))
        d_ba.close()

        self.repo.upsert_banka(self.firma_id, "B02", "GARANTİ BBVA", "KIZILAY", "999888", "", "102.02")
        d_bv = ZirveBankaVirmanDialog(self.repo, self.firma_id)
        d_bv.spn_tutar.setValue(1000.0)
        bv_ids = d_bv.save_virman(close_after=False)
        self.assertIsNotNone(bv_ids)
        self.assertEqual(len(bv_ids), 2)
        d_bv.close()

        # 2. Toplu Dekont (2 satır)
        d_td = ZirveTopluDekontDialog(self.repo, self.firma_id)
        d_td.tbl.item(0, 6).setText("250.00")
        d_td.add_row(tutar=350.0, tur="ALACAK_DEKONTU", aciklama="Toplu Alacak")
        created = d_td.save_all(close_after=False)
        self.assertEqual(len(created), 2)
        d_td.close()

        # 3. Aylık Özet (12 ay satırı)
        d_ao = ZirveAylikOzetDialog(self.repo, self.firma_id, default_hesap_kodu="100.01")
        self.assertEqual(d_ao.tbl.rowCount(), 12)
        d_ao.close()

    def test_zirve_fatura_raporlari_ve_toplu_siparis(self) -> None:
        from PyQt5 import QtCore
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveFaturaRaporDialog,
            ZirveTopluSiparisDialog,
        )
        from zirvepardus.ui.fatura_irsaliye import FaturaModuleWidget, IrsaliyeSiparisWidget

        c1_id = self.repo.upsert_cari(self.firma_id, "120.01.001", "MÜŞTERİ A.Ş.", "ALICI")
        s1_id = self.repo.upsert_stok(self.firma_id, "STK001", "TEST ÜRÜN", "Adet", 20.0, 100.0, 150.0)
        self.repo.save_fatura(
            firma_id=self.firma_id,
            fatura_no="FAT-RPR-01",
            fatura_turu="SATIS",
            tarih="2026-03-10",
            cari_id=c1_id,
            kalemler=[
                {
                    "stok_id": s1_id,
                    "stok_kodu": "STK001",
                    "stok_adi": "TEST ÜRÜN",
                    "miktar": 2.0,
                    "birim": "Adet",
                    "birim_fiyat": 150.0,
                    "kdv_orani": 20.0,
                }
            ],
        )

        # 1. Fatura Raporları (26 rapor radyo butonu + canlı sonuç tablosu)
        d_fr = ZirveFaturaRaporDialog(self.repo, self.firma_id)
        self.assertEqual(len(d_fr.report_radios), 26)
        self.assertGreaterEqual(d_fr.tbl.rowCount(), 1)
        d_fr.close()

        # 2. Toplu Sipariş Oluşturma (seçili cari + stoktan gerçek sipariş kaydı)
        d_ts = ZirveTopluSiparisDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(d_ts.tbl_cari.rowCount(), 1)
        self.assertGreaterEqual(d_ts.tbl_stok.rowCount(), 1)
        d_ts.tbl_cari.item(0, 0).setCheckState(QtCore.Qt.Checked)
        d_ts.ed_sip_no.setText("TSIP9001")
        created = d_ts.create_bulk_orders(show_msg=False)
        self.assertEqual(created, 1)
        sip_list = self.repo.list_irsaliye_siparis(self.firma_id, belge_kategorisi="SIPARIS_ALINAN")
        self.assertTrue(any(s.get("belge_no") == "TSIP9001" for s in sip_list))
        d_ts.close()

        # 3. FaturaModuleWidget & IrsaliyeSiparisWidget dropdown menüleri (KLASIK profil)
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        fm = FaturaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertIsNotNone(fm.z_b1.menu())
        self.assertGreaterEqual(len(fm.z_b1.menu().actions()), 6)
        fm.start_yeni_fatura("ALIS")
        self.assertEqual(fm.cmb_turu.currentData(), "ALIS")
        fm.close()

        iw = IrsaliyeSiparisWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertIsNotNone(iw.btn_yeni_belge.menu())
        self.assertGreaterEqual(len(iw.btn_yeni_belge.menu().actions()), 3)
        iw.close()
        win_mock.close()

    def test_zirve_gider_karti_rapor_ve_isletme_hesap_ozeti(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveGiderKartiDialog,
            ZirveGiderRaporDialog,
            ZirveIsletmeHesapOzetiDialog,
        )
        from zirvepardus.ui.gider_mustahsil import GiderPusulasiModuleWidget
        from zirvepardus.ui.isletme_defteri import IsletmeDefteriWidget

        # 1. Gider Kartı
        d_gk = ZirveGiderKartiDialog(self.repo, self.firma_id)
        d_gk.ed_kod.setText("GENEL-ELEKTRIK")
        d_gk.ed_ad.setText("ELEKTRİK GİDERLERİ")
        d_gk.sp_fiyat_tl.setValue(1250.0)
        self.assertTrue(d_gk.save_card(close_after=False, show_msg=False))
        self.assertIsNotNone(d_gk.saved_card)
        self.assertEqual(d_gk.saved_card["kod"], "GENEL-ELEKTRIK")
        d_gk.close()

        # 2. Gider Raporları (14 rapor radyo butonu + kaydedilen kart/hareket)
        d_gr = ZirveGiderRaporDialog(self.repo, self.firma_id)
        self.assertEqual(len(d_gr.report_radios), 14)
        self.assertGreaterEqual(d_gr.tbl.rowCount(), 1)
        d_gr.close()

        # 3. İşletme Hesap Özeti (canlı hesaplama + anlık görüntü kaydı)
        d_io = ZirveIsletmeHesapOzetiDialog(self.repo, self.firma_id)
        snap = d_io.save_snapshot(show_msg=False)
        self.assertIn("donem_kari", snap)
        self.assertGreaterEqual(d_io.tbl_kayitli.rowCount(), 1)
        d_io.close()

        # 4. Modül araç çubuğu bağlantıları (KLASIK profil)
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        gm = GiderPusulasiModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(gm, "zb_kart"))
        self.assertTrue(hasattr(gm, "zb_rap"))
        gm.close()

        islet = IsletmeDefteriWidget(self.repo, self.firma_id, close_callback=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(islet, "zb_ozet"))
        islet.close()
        win_mock.close()

    def test_zirve_irsaliye_raporu_ve_odeme_tahsilat_tablosu(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveIrsaliyeRaporDialog,
            ZirveOdemeTahsilatTablosuDialog,
        )
        from zirvepardus.ui.fatura_irsaliye import IrsaliyeSiparisWidget
        from zirvepardus.ui.finans_kasa_banka import KasaModuleWidget

        c1 = self.repo.upsert_cari(self.firma_id, "120.01.001", "MÜŞTERİ A.Ş.", "ALICI")
        s1 = self.repo.upsert_stok(self.firma_id, "STK001", "ÜRÜN 1", "Adet", 20.0, 100.0, 150.0)
        self.repo.save_irsaliye_siparis(
            firma_id=self.firma_id,
            belge_no="IRS-RPR-01",
            belge_kategorisi="IRSALIYE_SATIS",
            tarih="2026-04-01",
            cari_id=c1,
            kalemler=[{"stok_id": s1, "stok_kodu": "STK001", "stok_adi": "ÜRÜN 1", "miktar": 3.0, "birim": "Adet", "birim_fiyat": 150.0, "kdv_orani": 20.0}],
        )
        self.repo.save_fatura(
            firma_id=self.firma_id,
            fatura_no="FAT-OD-01",
            fatura_turu="SATIS",
            tarih="2026-04-02",
            cari_id=c1,
            kalemler=[{"stok_id": s1, "stok_kodu": "STK001", "stok_adi": "ÜRÜN 1", "miktar": 2.0, "birim": "Adet", "birim_fiyat": 150.0, "kdv_orani": 20.0}],
        )

        # 1. İrsaliye Raporları (5 rapor + 17 tür onay kutusu + canlı veri)
        d_ir = ZirveIrsaliyeRaporDialog(self.repo, self.firma_id)
        self.assertEqual(len(d_ir.report_radios), 5)
        self.assertEqual(len(d_ir.tur_checks), 17)
        self.assertGreaterEqual(d_ir.tbl.rowCount(), 1)
        d_ir.close()

        # 2. Ödeme / Tahsilat Tablosu
        d_ot = ZirveOdemeTahsilatTablosuDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(d_ot.tbl_tahsilat.rowCount(), 1)
        d_ot.close()

        # 3. Modül menü bağlantıları (KLASIK profil)
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        iw = IrsaliyeSiparisWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertIsNotNone(iw.btn_yeni_belge.menu())
        self.assertGreaterEqual(len(iw.btn_yeni_belge.menu().actions()), 18)
        iw.start_yeni_belge("IRSALIYE_ALIS")
        self.assertEqual(iw.cmb_kat.currentData(), "IRSALIYE_ALIS")
        iw.close()

        km = KasaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(any("Ödeme / Tahsilat Tablosu" in a.text() for a in km.b_kfis.menu().actions()))
        km.close()
        win_mock.close()

    def test_zirve_cek_senet_durum_degistirme_ve_banka_kredisi(self) -> None:
        from PyQt5 import QtCore
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveCekSenetDurumDegistirDialog,
            ZirveBankaKredisiDialog,
        )
        from zirvepardus.ui.cek_senet import CekSenetModuleWidget
        from zirvepardus.ui.finans_kasa_banka import BankaModuleWidget

        c1 = self.repo.upsert_cari(self.firma_id, "120.01.001", "MÜŞTERİ A.Ş.", "ALICI")
        self.repo.save_cek_senet(
            self.firma_id,
            "PRT-001",
            "MUSTERI_CEKI",
            "2026-04-01",
            "2026-06-01",
            "CEK-9901",
            "ZİRAAT BANKASI",
            "MÜŞTERİ A.Ş.",
            c1,
            25000.0,
        )

        # 1. Çek / Senet Durum Değiştirme
        d_dd = ZirveCekSenetDurumDegistirDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(d_dd.tbl.rowCount(), 1)
        target_row = next(
            (r for r in range(d_dd.tbl.rowCount()) if d_dd.tbl.item(r, 3) and d_dd.tbl.item(r, 3).text() == "PRT-001"),
            0,
        )
        d_dd.tbl.item(target_row, 0).setCheckState(QtCore.Qt.Checked)
        d_dd.cmb_yeni_durum.setCurrentIndex(0)  # TAHSIL_EDILDI
        updated = d_dd.apply_status_change(close_after=False, show_msg=False)
        self.assertEqual(updated, 1)
        cekler = self.repo.list_cek_senetler(self.firma_id)
        self.assertTrue(any(c.get("portfoy_no") == "PRT-001" and c.get("durum") == "TAHSIL_EDILDI" for c in cekler))
        d_dd.close()

        # 2. Banka Kredisi ve Taksit Planı
        d_bk = ZirveBankaKredisiDialog(self.repo, self.firma_id)
        self.assertEqual(d_bk.tbl_taksit.rowCount(), 12)
        kredi = d_bk.save_kredi(show_msg=False)
        self.assertIsNotNone(kredi)
        self.assertEqual(len(kredi["plan"]), 12)
        d_bk.close()

        # 3. Modül buton bağlantıları (KLASIK profil)
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        cs_w = CekSenetModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(cs_w, "b_dur"))
        cs_w.close()

        bk_w = BankaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(bk_w, "btn_yeni_kredi"))
        bk_w.close()
        win_mock.close()

    def test_zirve_mizan_toplu_cari_sil_ve_matrah_artirimi(self) -> None:
        from PyQt5 import QtCore
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveMizanDialog,
            ZirveTopluCariSilDialog,
            ZirveMatrahArtirimiDialog,
        )
        from zirvepardus.ui.cari_stok import CariModuleWidget
        from zirvepardus.ui.login_firma import FirmaBilgileriWidget

        # 1. Mizan (10 Mizan Türü + hesap planı satırları)
        d_mz = ZirveMizanDialog(self.repo, self.firma_id)
        self.assertEqual(len(d_mz.tur_radios), 10)
        self.assertGreaterEqual(d_mz.tbl.rowCount(), 1)
        d_mz.close()

        # 2. Cari Toplu Silme İşlemleri
        self.repo.upsert_cari(self.firma_id, "SIL-001", "SİLİNECEK CARİ A.Ş.", "ALICI")
        d_cs = ZirveTopluCariSilDialog(self.repo, self.firma_id)
        target_row = next(
            (r for r in range(d_cs.tbl.rowCount()) if d_cs.tbl.item(r, 1) and d_cs.tbl.item(r, 1).text() == "SIL-001"),
            None,
        )
        self.assertIsNotNone(target_row)
        d_cs.tbl.item(target_row, 0).setCheckState(QtCore.Qt.Checked)
        deleted, _skipped = d_cs.delete_selected(show_msg=False)
        self.assertEqual(deleted, 1)
        d_cs.close()

        # 3. Matrah Artırımı 7440 Sayılı Kanun (2018-2022 hesaplama + kayıt)
        d_ma = ZirveMatrahArtirimiDialog(self.repo, self.firma_id)
        self.assertEqual(d_ma.tbl_kurumlar.rowCount(), 5)
        toplam_v = d_ma.save_hesaplama(show_msg=False)
        self.assertGreater(toplam_v, 0.0)
        d_ma.close()

        # 4. Modül menü & buton bağlantıları (KLASIK profil)
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        cm = CariModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(any("Toplu Cari Silme" in a.text() for a in cm.b_dek.menu().actions()))
        cm.close()

        fb = FirmaBilgileriWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(fb, "zb_mat"))
        fb.close()
        win_mock.close()

    def test_zirve_kur_gir_ve_genel_muhasebe_donem_sonu_menusu(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveKurGirDialog
        from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget

        # 1. Döviz Kurları (Kur Gir)
        d_kur = ZirveKurGirDialog(self.repo, self.firma_id)
        self.assertEqual(len(d_kur.kur_radios), 8)
        self.assertGreaterEqual(d_kur.tbl.rowCount(), 1)
        d_kur._update_reference_rates()
        self.assertGreaterEqual(d_kur.tbl.rowCount(), 2)
        saved_rows = d_kur.save_kurlar(show_msg=False)
        self.assertGreaterEqual(saved_rows, 2)
        d_kur.close()

        # 2. Genel Muhasebe KLASIK üst çubuk (Dönem Sonu menüsü, Kur Gir, Aylık Özet)
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        gm = GenelMuhasebeWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(gm, "zb_oto"))
        self.assertIsNotNone(gm.zb_oto.menu())
        self.assertGreaterEqual(len(gm.zb_oto.menu().actions()), 16)
        self.assertTrue(hasattr(gm, "zb_kur"))
        self.assertTrue(hasattr(gm, "zb_aylik"))
        gm.close()
        win_mock.close()

    def test_zirve_hesap_plani_ve_fis_islemleri(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveHesapPlaniDialog,
            ZirveFisIslemleriDialog,
        )
        from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget

        # 1. Hesap Planı (lacivert Zirve tablosu + arama + seçim)
        d_hp = ZirveHesapPlaniDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(d_hp.tbl.rowCount(), 10)
        d_hp.ed_ara.setText("100")
        self.assertGreaterEqual(d_hp.tbl.rowCount(), 1)
        d_hp._accept_selected()
        self.assertTrue(d_hp.selected_hesap_kodu.startswith("100"))
        d_hp.close()

        # 2. Fiş İşlemleri (örnek muhasebe fişi + detay tablosu)
        self.repo.save_muhasebe_fisi(
            self.firma_id,
            "MAHSUP",
            "2026-04-10",
            "Test Mahsup Fişi",
            [
                {"hesap_kodu": "100.01", "aciklama": "Kasa Giriş", "borc": 500.0, "alacak": 0.0},
                {"hesap_kodu": "120.01", "aciklama": "Cari Mahsup", "borc": 0.0, "alacak": 500.0},
            ],
        )
        d_fi = ZirveFisIslemleriDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(d_fi.tbl_fisler.rowCount(), 1)
        self.assertGreaterEqual(d_fi.tbl_detay.rowCount(), 2)
        d_fi.close()

        # 3. GenelMuhasebeWidget buton bağlantıları
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        gm = GenelMuhasebeWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(gm, "zb_hp"))
        self.assertTrue(hasattr(gm, "zb_fis_isl"))
        gm.close()
        win_mock.close()

    def test_pencereler_tam_ekran_ve_buyutulebilir(self) -> None:
        from PyQt5 import QtCore
        from zirvepardus.ui.zirve_classic_theme import install_window_maximize_support
        from zirvepardus.ui.login_firma import FirmaSecimDialog
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveCariDekontDialog,
            ZirveFaturaRaporDialog,
            ZirveHesapPlaniDialog,
        )

        app = QtWidgets.QApplication.instance()
        self.assertIsNotNone(app)
        install_window_maximize_support(app)

        for dlg in (
            FirmaSecimDialog(self.repo),
            ZirveCariDekontDialog(self.repo, self.firma_id),
            ZirveFaturaRaporDialog(self.repo, self.firma_id),
            ZirveHesapPlaniDialog(self.repo, self.firma_id),
        ):
            dlg.ensurePolished()
            flags = dlg.windowFlags()
            self.assertTrue(bool(flags & QtCore.Qt.WindowMaximizeButtonHint), f"Maximize eksik: {type(dlg).__name__}")
            self.assertTrue(bool(flags & QtCore.Qt.WindowMinimizeButtonHint), f"Minimize eksik: {type(dlg).__name__}")
            self.assertEqual(dlg.maximumWidth(), 16777215)
            self.assertEqual(dlg.maximumHeight(), 16777215)
            self.assertTrue(dlg.isSizeGripEnabled())
            dlg.close()

        d_max = ZirveFaturaRaporDialog(self.repo, self.firma_id)
        d_max.showMaximized()
        app.processEvents()
        d_max.close()

    def test_zirve_defter_tasdik_ve_genel_kurul(self) -> None:
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveDefterTasdikDialog,
            ZirveGenelKurulDialog,
        )
        from zirvepardus.ui.login_firma import FirmaBilgileriWidget

        # 1. Defter Tasdik Bilgileri (8 yasal defter + kayıt ekleme/saklama)
        d_dt = ZirveDefterTasdikDialog(self.repo, self.firma_id)
        self.assertEqual(d_dt.tbl_defter.rowCount(), 8)
        d_dt.add_defter_kaydi()
        saved = d_dt.save_kayitlar(show_msg=False)
        self.assertGreaterEqual(saved, 1)
        d_dt.close()

        # 2. Genel Kurul (6 yazdırma seçeneği + karar kaydı)
        d_gk = ZirveGenelKurulDialog(self.repo, self.firma_id)
        self.assertEqual(len(d_gk.yazdir_radios), 6)
        data = d_gk.save_karar(show_msg=False)
        self.assertIn("karar_no", data)
        d_gk.close()

        # 3. FirmaBilgileriWidget buton bağlantıları
        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        fb = FirmaBilgileriWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        self.assertTrue(hasattr(fb, "zb_dt"))
        self.assertTrue(hasattr(fb, "zb_gk"))
        fb.close()
        win_mock.close()

    def test_zirve_stok_karti_6_sekmeli_tam_form(self) -> None:
        from zirvepardus.ui.cari_stok import StokModuleWidget, StokKartDialog

        win_mock = QtWidgets.QWidget()
        win_mock.arayuz_profili = "KLASIK"
        sm = StokModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_mock)
        dlg = StokKartDialog(sm)
        self.assertEqual(dlg.stok_tabs.count(), 6)
        self.assertTrue(hasattr(dlg, "cmb_stok_tipi"))
        self.assertTrue(hasattr(dlg, "txt_marka"))
        self.assertTrue(hasattr(dlg, "spn_otv"))
        self.assertTrue(hasattr(dlg, "txt_smm_muh"))
        self.assertTrue(hasattr(dlg, "tbl_ek_barkod"))
        dlg.close()
        sm.close()
        win_mock.close()

    def test_zirve_kisayol_tuslari_kasa_ve_genel(self) -> None:
        from PyQt5 import QtCore, QtGui
        from zirvepardus.ui.zirve_classic_theme import (
            install_window_maximize_support,
            _parse_shortcut_from_text,
        )
        from zirvepardus.ui.finans_kasa_banka import KasaModuleWidget
        from zirvepardus.ui.fatura_irsaliye import FaturaModuleWidget

        # 1. Kısayol ayrıştırma doğrulamaları
        self.assertEqual(_parse_shortcut_from_text("Yeni Kasa Kartı (F3)"), "F3")
        self.assertEqual(_parse_shortcut_from_text("Kasa Fiş İşlemleri (Ctrl+F5)"), "CTRL+F5")
        self.assertEqual(_parse_shortcut_from_text("Fiş Sil (Ctrl + Del)"), "CTRL+DELETE")
        self.assertEqual(_parse_shortcut_from_text("Evrak Bul (Alt + B)"), "ALT+B")
        self.assertEqual(_parse_shortcut_from_text("Ekstre Yazdır (Alt+Y)"), "ALT+Y")
        self.assertEqual(_parse_shortcut_from_text("Mizan Alt+M"), "ALT+M")
        self.assertEqual(_parse_shortcut_from_text("Toplu Dekont\tCtrl+N"), "CTRL+N")
        self.assertEqual(_parse_shortcut_from_text("Kapat (Esc)"), "ESCAPE")

        app = QtWidgets.QApplication.instance()
        flt = install_window_maximize_support(app)

        # 2. Kasa modülünde F5 ve Esc kısayollarını WindowMaximizeEventFilter üzerinden tetikle
        win_k = QtWidgets.QMainWindow()
        win_k.arayuz_profili = "KLASIK"
        closed = []
        km = KasaModuleWidget(self.repo, self.firma_id, close_cb=lambda: closed.append(True), parent=win_k)
        self.assertIsNotNone(km.b_cfis.menu())
        self.assertTrue(hasattr(km, "b_bfis"))
        self.assertTrue(hasattr(km, "b_csen"))
        self.assertTrue(hasattr(km, "b_evr"))
        self.assertTrue(hasattr(km, "b_fis_yaz"))
        win_k.setCentralWidget(km)
        win_k.show()
        app.processEvents()

        # F5 -> Raporlar (F5) sekme geçişi
        ev_f5 = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_F5, QtCore.Qt.NoModifier)
        self.assertTrue(flt.eventFilter(km.table, ev_f5))
        self.assertEqual(km.tabs.currentIndex(), 2)

        # Esc -> Kapat (Esc)
        ev_esc = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier)
        self.assertTrue(flt.eventFilter(km.table, ev_esc))
        self.assertEqual(len(closed), 1)
        win_k.close()

        # 3. Fatura modülünde menü aksiyonu kısayolu (Ctrl+F3 -> Alış Faturası)
        win_f = QtWidgets.QMainWindow()
        win_f.arayuz_profili = "KLASIK"
        fm = FaturaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_f)
        win_f.setCentralWidget(fm)
        win_f.show()
        app.processEvents()
        ev_cf3 = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_F3, QtCore.Qt.ControlModifier)
        self.assertTrue(flt.eventFilter(fm, ev_cf3))
        self.assertEqual(fm.cmb_turu.currentData(), "ALIS")
        win_f.close()

    def test_cari_ve_banka_tum_buton_ve_kisayol_baglantilari(self) -> None:
        from PyQt5 import QtCore, QtGui
        from zirvepardus.ui.zirve_classic_theme import install_window_maximize_support
        from zirvepardus.ui.cari_stok import CariModuleWidget
        from zirvepardus.ui.finans_kasa_banka import BankaModuleWidget

        app = QtWidgets.QApplication.instance()
        flt = install_window_maximize_support(app)

        win_c = QtWidgets.QMainWindow()
        win_c.arayuz_profili = "KLASIK"
        closed_c = []
        cm = CariModuleWidget(self.repo, self.firma_id, close_cb=lambda: closed_c.append(True), parent=win_c)
        self.assertTrue(hasattr(cm, "b_bnk"))
        self.assertIsNotNone(cm.b_fat.menu())
        self.assertTrue(hasattr(cm, "b_cek"))
        self.assertTrue(hasattr(cm, "b_evr"))
        win_c.setCentralWidget(cm)
        win_c.show()
        app.processEvents()
        self.assertTrue(flt.eventFilter(cm.tbl_ekstre, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier)))
        self.assertEqual(len(closed_c), 1)
        win_c.close()

        win_b = QtWidgets.QMainWindow()
        win_b.arayuz_profili = "KLASIK"
        closed_b = []
        bm = BankaModuleWidget(self.repo, self.firma_id, close_cb=lambda: closed_b.append(True), parent=win_b)
        self.assertTrue(hasattr(bm, "btn_online"))
        self.assertTrue(hasattr(bm, "b_evr"))
        self.assertTrue(hasattr(bm, "b_fis_yaz"))
        win_b.setCentralWidget(bm)
        win_b.show()
        app.processEvents()
        self.assertTrue(flt.eventFilter(bm.table, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_F5, QtCore.Qt.NoModifier)))
        self.assertEqual(bm.tabs.currentIndex(), 2)
        self.assertTrue(flt.eventFilter(bm.table, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier)))
        self.assertEqual(len(closed_b), 1)
        win_b.close()

    def test_zirve_taksitli_satis_kasa_ve_banka_kk(self) -> None:
        from PyQt5 import QtWidgets
        from zirvepardus.ui.cari_stok import CariModuleWidget
        from zirvepardus.ui.finans_kasa_banka import BankaModuleWidget, KasaModuleWidget
        from zirvepardus.ui.zirve_finansman_dialogs import ZirveTaksitliSatisDialog

        QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        cariler = self.repo.list_cariler(self.firma_id)
        cid = int(cariler[0]["id"]) if cariler else int(
            self.repo.upsert_cari(self.firma_id, "C-TAK", "TAKSİT TEST A.Ş.", "ALICI")
        )

        # 1. ZirveTaksitliSatisDialog: plan ekle, taksit tahsil et, kalıcılığı doğrula
        dlg = ZirveTaksitliSatisDialog(self.repo, self.firma_id, selected_cari_id=cid)
        plan = dlg.add_plan(
            cari_id=cid,
            evrak_no="TS-2026-01",
            evrak_turu="Taksitli Satış",
            tutar=3000.0,
            pesinat=0.0,
            taksit_sayisi=3,
            dvz="TL",
            aciklama="3 Taksit Satış",
        )
        self.assertEqual(len(plan["taksitler"]), 3)
        self.assertEqual(dlg.tbl_plan.rowCount(), 1)
        self.assertEqual(dlg.tbl_taksit.rowCount(), 3)
        dlg.tbl_taksit.selectRow(0)
        dlg.pay_selected_installment()
        self.assertIn("2.000,00", dlg.lbl_ozet_kalan.text())

        dlg2 = ZirveTaksitliSatisDialog(self.repo, self.firma_id, selected_cari_id=cid)
        self.assertEqual(dlg2.tbl_plan.rowCount(), 1)
        self.assertIn("2.000,00", dlg2.lbl_ozet_kalan.text())

        # CariModuleWidget b_odm butonu mevcut
        win_c = QtWidgets.QMainWindow()
        win_c.arayuz_profili = "KLASIK"
        cm = CariModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_c)
        self.assertTrue(hasattr(cm, "b_odm"))

        # 2. KasaModuleWidget: Kasa Kartı yeni alanlar ve KV kalıcılığı
        win_k = QtWidgets.QMainWindow()
        win_k.arayuz_profili = "KLASIK"
        km = KasaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_k)
        km._clear_kasa_form()
        km.txt_kasa_kod.setText("K-99")
        km.txt_kasa_ad.setText("ŞUBE MERKEZ KASA")
        km.txt_kasa_aciklama.setText("Günlük tahsilat kasası")
        km.txt_kasa_ent_kodu.setText("2")
        km.txt_kasa_ozel_kod.setText("OZL-K99")
        self.assertTrue(km.save_kasa_karti())

        km2 = KasaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_k)
        for r in range(km2.tbl_kasalar.rowCount()):
            if km2.tbl_kasalar.item(r, 0).text() == "K-99":
                km2.tbl_kasalar.selectRow(r)
                km2._on_kasa_card_selected()
                break
        self.assertEqual(km2.txt_kasa_aciklama.text(), "Günlük tahsilat kasası")
        self.assertEqual(km2.txt_kasa_ent_kodu.text(), "2")
        self.assertEqual(km2.txt_kasa_ozel_kod.text(), "OZL-K99")

        # 3. BankaModuleWidget: Kredi Kartı Bilgileri sekmesi ve POS tablosu kalıcılığı
        win_b = QtWidgets.QMainWindow()
        win_b.arayuz_profili = "KLASIK"
        bm = BankaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_b)
        bm._clear_banka_form()
        bm.txt_b_kod.setText("B-99")
        bm.txt_b_ad.setText("GARANTİ POS BANKA")
        bm.txt_b_pos_terminal.setText("POS-445566")
        bm.txt_b_komisyon_muh.setText("780.99")
        bm.txt_b_promosyon_muh.setText("760.99")
        bm.txt_b_hizmet_muh.setText("770.99")
        row_before = bm.tbl_b_pos_plan.rowCount()
        bm._add_pos_row()
        self.assertEqual(bm.tbl_b_pos_plan.rowCount(), row_before + 1)
        self.assertTrue(bm.save_banka_karti())

        bm2 = BankaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_b)
        for r in range(bm2.tbl_bankalar.rowCount()):
            if bm2.tbl_bankalar.item(r, 0).text() == "B-99":
                bm2.tbl_bankalar.selectRow(r)
                bm2._on_banka_card_selected()
                break
        self.assertEqual(bm2.txt_b_pos_terminal.text(), "POS-445566")
        self.assertEqual(bm2.txt_b_komisyon_muh.text(), "780.99")
        self.assertEqual(bm2.txt_b_promosyon_muh.text(), "760.99")
        self.assertEqual(bm2.txt_b_hizmet_muh.text(), "770.99")
        self.assertEqual(bm2.tbl_b_pos_plan.rowCount(), row_before + 1)

    def test_cari_tum_zirve_kisayollari_ve_shortcut_override(self) -> None:
        from PyQt5 import QtCore, QtGui, QtWidgets
        from zirvepardus.ui.cari_stok import CariModuleWidget
        from zirvepardus.ui.zirve_classic_theme import (
            _find_zirve_shortcut_target,
            install_window_maximize_support,
        )

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        flt = install_window_maximize_support(app)

        win = QtWidgets.QMainWindow()
        win.arayuz_profili = "KLASIK"
        win.workspace_tabs = QtWidgets.QTabWidget()
        win.setCentralWidget(win.workspace_tabs)

        # MainWindow'da çakışan global QShortcut'lar simüle edilir
        QtWidgets.QShortcut(QtGui.QKeySequence("F3"), win)
        QtWidgets.QShortcut(QtGui.QKeySequence("F8"), win)
        QtWidgets.QShortcut(QtGui.QKeySequence("F9"), win)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+D"), win)
        QtWidgets.QShortcut(QtGui.QKeySequence("Alt+S"), win)

        closed = []
        cm = CariModuleWidget(self.repo, self.firma_id, close_cb=lambda: closed.append(True), parent=win)
        win.workspace_tabs.addTab(cm, "Cari")
        win.show()
        app.processEvents()

        # Bağlantıları ve öznitelikleri doğrula
        for attr in ("btn_yeni", "btn_duzelt", "btn_kopya", "btn_sil", "btn_toplu_sil", "btn_silinen", "b_fsil", "b_sube_bak", "b_fis_yaz", "b_rapor", "b_ek_yaz"):
            self.assertTrue(hasattr(cm, attr), f"Eksik attribute: {attr}")

        # ShortcutOverride: Cari modülündeki tüm kısayollar global QShortcut'lar tarafından yutulmadan kabul edilmeli
        keys = [
            (QtCore.Qt.Key_F3, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F4, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F5, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F6, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F7, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F8, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F9, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F12, QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_F, QtCore.Qt.AltModifier),
            (QtCore.Qt.Key_S, QtCore.Qt.AltModifier),
            (QtCore.Qt.Key_B, QtCore.Qt.AltModifier),
            (QtCore.Qt.Key_N, QtCore.Qt.AltModifier),
            (QtCore.Qt.Key_Y, QtCore.Qt.AltModifier),
            (QtCore.Qt.Key_D, QtCore.Qt.ControlModifier),
            (QtCore.Qt.Key_O, QtCore.Qt.ControlModifier),
            (QtCore.Qt.Key_L, QtCore.Qt.ControlModifier),
            (QtCore.Qt.Key_N, QtCore.Qt.ControlModifier),
            (QtCore.Qt.Key_Delete, QtCore.Qt.ControlModifier),
            (QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier),
        ]
        for key, mod in keys:
            ev_ov = QtGui.QKeyEvent(QtCore.QEvent.ShortcutOverride, key, mod)
            ev_ov.ignore()
            self.assertTrue(flt.eventFilter(cm.tbl_cari, ev_ov), f"ShortcutOverride kabul edilmedi: {key} {mod}")
            self.assertTrue(ev_ov.isAccepted())

        # Focus-aware Ctrl+Del ayrımı: tbl_cari -> btn_sil, tbl_ekstre -> b_fsil
        t_cari = _find_zirve_shortcut_target(win, "CTRL+DELETE", cm.tbl_cari)
        t_ekstre = _find_zirve_shortcut_target(win, "CTRL+DELETE", cm.tbl_ekstre)
        self.assertIsNotNone(t_cari)
        self.assertIsNotNone(t_ekstre)
        self.assertIs(t_cari[1], cm.btn_sil)
        self.assertIs(t_ekstre[1], cm.b_fsil)

        # QLineEdit (txt_ara) odaktayken Ctrl+C çalınmaz, ancak F5 / Alt+F çalışır
        ev_copy = QtGui.QKeyEvent(QtCore.QEvent.ShortcutOverride, QtCore.Qt.Key_C, QtCore.Qt.ControlModifier)
        ev_copy.ignore()
        self.assertFalse(flt.eventFilter(cm.txt_ara, ev_copy))
        self.assertFalse(ev_copy.isAccepted())

        self.assertTrue(flt.eventFilter(cm.txt_ara, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_F5, QtCore.Qt.NoModifier)))
        self.assertEqual(cm.tabs.currentIndex(), 1)
        cm.tabs.setCurrentIndex(0)
        app.processEvents()

        # Menü açan F8 / Alt+F ve Esc kapatma
        self.assertTrue(flt.eventFilter(cm.tbl_cari, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_F8, QtCore.Qt.NoModifier)))
        app.processEvents()
        if cm.b_dek.menu() is not None:
            cm.b_dek.menu().close()
        self.assertTrue(flt.eventFilter(cm.tbl_cari, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_F, QtCore.Qt.AltModifier)))
        app.processEvents()
        if cm.b_fat.menu() is not None:
            cm.b_fat.menu().close()
        self.assertTrue(flt.eventFilter(cm.tbl_cari, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier)))
        self.assertEqual(len(closed), 1)
        win.close()
        app.processEvents()

    def test_banka_sirket_kk_cari_filtre_ve_stok_kisayollari(self) -> None:
        from PyQt5 import QtCore, QtGui, QtWidgets
        from zirvepardus.ui.cari_stok import CariModuleWidget, StokModuleWidget
        from zirvepardus.ui.finans_kasa_banka import BankaModuleWidget
        from zirvepardus.ui.zirve_classic_theme import install_window_maximize_support

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        flt = install_window_maximize_support(app)

        # 1. BankaModuleWidget -> 4. alt sekme: Şirket Kredi Kartları
        win_b = QtWidgets.QMainWindow()
        win_b.arayuz_profili = "KLASIK"
        bm = BankaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_b)
        self.assertEqual(bm.bottom_tabs.count(), 4)
        self.assertEqual(bm.bottom_tabs.tabText(3), "Şirket Kredi Kartları")
        bm.add_sirket_kk("SKK-01", "GARANTİ BONUS BUSINESS", "4321", limit=100000.0)
        bm.add_sirket_kk_hareket("SKK-01", "HARCAMA", 15000.0, "Yakıt ve Ofis", "KK-001", taksit=3)
        bm.add_sirket_kk_hareket("SKK-01", "ODEME", 5000.0, "Kısmi Ekstre Ödemesi", "KK-002", taksit=1)
        self.assertEqual(bm.tbl_sirket_kk.rowCount(), 1)
        self.assertIn("10.000,00", bm.tbl_sirket_kk.item(0, 4).text())
        self.assertIn("90.000,00", bm.tbl_sirket_kk.item(0, 5).text())
        self.assertEqual(bm.tbl_sirket_kk_har.rowCount(), 2)

        bm2 = BankaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_b)
        self.assertEqual(bm2.tbl_sirket_kk.rowCount(), 1)
        self.assertIn("90.000,00", bm2.tbl_sirket_kk.item(0, 5).text())

        # 2. CariModuleWidget -> Zirve Cari Tipi Filtreleri
        win_c = QtWidgets.QMainWindow()
        win_c.arayuz_profili = "KLASIK"
        cm = CariModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_c)
        items = [cm.cmb_tip_filtre.itemText(i) for i in range(cm.cmb_tip_filtre.count())]
        for expected in ("HEPSİ", "ALICI", "SATICI", "HER İKİSİ", "ORTAK", "ÖZEL CARİ", "PERSONEL", "PLASİYER"):
            self.assertIn(expected, items)

        # 3. StokModuleWidget -> Klasik Zirve Üst Bar ve Kısayollar (F5, Esc)
        win_s = QtWidgets.QMainWindow()
        win_s.arayuz_profili = "KLASIK"
        closed_s = []
        sm = StokModuleWidget(self.repo, self.firma_id, close_cb=lambda: closed_s.append(True), parent=win_s)
        for attr in ("zb_yeni", "zb_duz", "zb_kopya", "zb_depo", "zb_seri", "zb_rapor", "zb_yazdir", "zb_sil", "zb_kap"):
            self.assertTrue(hasattr(sm, attr), f"Eksik Stok butonu: {attr}")
        win_s.setCentralWidget(sm)
        win_s.show()
        app.processEvents()
        self.assertTrue(flt.eventFilter(sm.tbl_stok, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_F5, QtCore.Qt.NoModifier)))
        self.assertEqual(sm.tabs.currentIndex(), sm.tabs.count() - 1)
        self.assertTrue(flt.eventFilter(sm.tbl_stok, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier)))
        self.assertEqual(len(closed_s), 1)
        win_s.close()
        app.processEvents()

    def test_zirve_excel_veri_cekme_ve_kdv_beyannamesi(self) -> None:
        import tempfile
        from pathlib import Path
        from PyQt5 import QtWidgets
        from zirvepardus.ui.isletme_defteri import IsletmeDefteriWidget
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveExcelVeriCekmeDialog,
            ZirveKdvBeyannamesiDialog,
        )

        QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

        # 1. ZirveExcelVeriCekmeDialog: CSV/Excel aktarımı ve şablon kalıcılığı
        dlg_xls = ZirveExcelVeriCekmeDialog(self.repo, self.firma_id)
        with tempfile.TemporaryDirectory() as td:
            csv_p = Path(td) / "isletme_import.csv"
            csv_p.write_text(
                "Tarih;Evrak Tarihi;Evrak No;Açıklama;KDV Oranı;Matrah;Toplam;Hesap Kodu\n"
                "2026-12-01;2026-12-01;FT-X101;Kırtasiye Malzeme Alımı;20;1000;1200;153\n",
                encoding="utf-8",
            )
            cnt = dlg_xls.import_csv_file(str(csv_p), show_msg=False)
            self.assertEqual(cnt, 1)

        giderler = self.repo.list_isletme_kayitlari(self.firma_id, "GIDER")
        self.assertTrue(any(g.get("belge_no") == "FT-X101" for g in giderler))

        # 2. ZirveKdvBeyannamesiDialog: 9 sekme, hazırlama, kaydetme, XML çıktısı
        self.repo.save_isletme_kaydi(
            firma_id=self.firma_id,
            sayfa_turu="GELIR",
            kayit_tarihi="2026-12-02",
            belge_tarihi="2026-12-02",
            belge_no="SAT-01",
            belge_turu="FT",
            islem_kodu="MS",
            alt_tur="MAL_SATIS",
            cari_unvan="MÜŞTERİ A.Ş.",
            aciklama="Mal Satışı",
            kdv_orani=20.0,
            matrah_tutar=5000.0,
        )
        dlg_kdv = ZirveKdvBeyannamesiDialog(self.repo, self.firma_id)
        self.assertEqual(dlg_kdv.tabs.count(), 9)
        dlg_kdv.cmb_ay.setCurrentIndex(11)  # ARALIK
        res = dlg_kdv.prepare_beyanname(show_msg=False)
        self.assertGreaterEqual(res["hesaplanan_kdv"], 1000.0)
        self.assertGreaterEqual(res["indirilecek_kdv"], 200.0)
        saved = dlg_kdv.save_beyanname(show_msg=False)
        self.assertEqual(saved["donem_ay"], 12)
        self.assertGreaterEqual(dlg_kdv.lst_hazir_donemler.count(), 1)
        dlg_kdv._toggle_kdv_kontrol_panel()
        self.assertFalse(dlg_kdv.w_kdv_kontrol_panel.isHidden())
        self.assertEqual(dlg_kdv.tbl_kdv_mizan.columnCount(), 7)
        dlg_kdv._pos_kontrol()
        self.assertTrue(bool(dlg_kdv.ed_pos_kredi_karti.text()))
        xml_txt = dlg_kdv.build_xml_content()
        self.assertIn("<beyanname", xml_txt)
        self.assertIn("<matrah>", xml_txt)

        from zirvepardus.ui.zirve_finansman_dialogs import ZirveKdvKodTablosuDialog

        dlg_kt = ZirveKdvKodTablosuDialog(self.repo, self.firma_id, parent=dlg_kdv)
        self.assertEqual(dlg_kt.tbl_kod_matrah.columnCount(), 7)
        self.assertEqual(dlg_kt.tbl_kod_ind.columnCount(), 6)
        dlg_kt._save_data(show_msg=False)
        dlg_kt.close()
        dlg_kdv.close()

        # 3. IsletmeDefteriWidget üst bar butonları
        win_i = QtWidgets.QMainWindow()
        win_i.arayuz_profili = "KLASIK"
        iw = IsletmeDefteriWidget(self.repo, self.firma_id, parent=win_i)
        self.assertTrue(hasattr(iw, "zb_excel"))
        self.assertTrue(hasattr(iw, "zb_kdv_beyan"))
        win_i.close()

    def test_zirve_e_tebligat_ve_vadesi_gelmis_faturalar(self) -> None:
        from PyQt5 import QtCore, QtWidgets
        from zirvepardus.ui.fatura_irsaliye import FaturaModuleWidget
        from zirvepardus.ui.login_firma import FirmaBilgileriWidget
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveETebligatDialog,
            ZirveVadesiGelmisFaturalarDialog,
        )

        QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

        # 1. ZirveETebligatDialog: ekle, okundu işaretle, KV kalıcılığı doğrula
        d_etb = ZirveETebligatDialog(self.repo, self.firma_id)
        d_etb.add_tebligat(
            kurum="Gelir İdaresi Başkanlığı",
            gonderen_birim="Çankaya Vergi Dairesi",
            belge_turu="Bilgi İsteme Yazısı",
            belge_no="ETB-2026-01",
        )
        self.assertEqual(d_etb.tbl_tebligat.rowCount(), 1)
        self.assertEqual(d_etb.tbl_tebligat.item(0, 6).text(), "Hayır")
        d_etb.tbl_tebligat.selectRow(0)
        d_etb.show_selected_tebligat(show_msg=False)
        self.assertEqual(d_etb.tbl_tebligat.item(0, 6).text(), "Evet")

        d_etb2 = ZirveETebligatDialog(self.repo, self.firma_id)
        self.assertEqual(d_etb2.tbl_tebligat.rowCount(), 1)
        self.assertEqual(d_etb2.tbl_tebligat.item(0, 6).text(), "Evet")

        # 2. ZirveVadesiGelmisFaturalarDialog: gecikme gününü ve listeyi doğrula
        d_vade = ZirveVadesiGelmisFaturalarDialog(self.repo, self.firma_id)
        d_vade.dt_referans.setDate(QtCore.QDate.currentDate().addDays(365))
        d_vade.refresh_list()
        faturalar = self.repo.list_faturalar(self.firma_id)
        if faturalar:
            self.assertGreaterEqual(d_vade.tbl_vade.rowCount(), 1)

        # 3. Modül buton bağlantıları
        win_fb = QtWidgets.QMainWindow()
        win_fb.arayuz_profili = "KLASIK"
        fb = FirmaBilgileriWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_fb)
        self.assertTrue(hasattr(fb, "zb_tebligat"))
        win_fb.close()

        win_fm = QtWidgets.QMainWindow()
        win_fm.arayuz_profili = "KLASIK"
        fm = FaturaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_fm)
        self.assertTrue(hasattr(fm, "z_vade"))
        win_fm.close()

    def test_zirve_hizli_fis_ve_ilgili_cari(self) -> None:
        from PyQt5 import QtWidgets
        from zirvepardus.ui.fatura_irsaliye import FaturaModuleWidget
        from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveHizliFisDialog,
            ZirveIlgiliCariDialog,
        )

        QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

        # 1. ZirveHizliFisDialog: Satış Faturası Mahsubu + gerçek muhasebe fişi kaydı
        d_hf = ZirveHizliFisDialog(self.repo, self.firma_id)
        d_hf.cmb_sablon.setCurrentIndex(0)
        d_hf.spn_matrah.setValue(10000.0)
        d_hf.cmb_kdv.setCurrentText("20")
        rows = d_hf.build_preview_rows()
        self.assertEqual(len(rows), 3)
        self.assertAlmostEqual(sum(r["borc"] for r in rows), 12000.0, places=2)
        self.assertAlmostEqual(sum(r["alacak"] for r in rows), 12000.0, places=2)
        fis_id = d_hf.save_fis(show_msg=False)
        self.assertIsNotNone(fis_id)
        self.assertGreater(fis_id, 0)

        # 2. ZirveIlgiliCariDialog: sevk adresi kaydetme ve KV kalıcılığı
        d_ic = ZirveIlgiliCariDialog(self.repo, self.firma_id)
        d_ic.ed_cari_kod.setText("120.01.001")
        d_ic.ed_unvan.setText("ANADOLU SEVK A.Ş.")
        d_ic.txt_adres.setPlainText("OSB 4. Cadde No:18")
        d_ic.ed_ilce.setText("Sincan")
        d_ic.ed_sehir.setText("Ankara")
        d_ic.save_data(show_msg=False)

        d_ic2 = ZirveIlgiliCariDialog(self.repo, self.firma_id)
        self.assertEqual(d_ic2.ed_cari_kod.text(), "120.01.001")
        self.assertEqual(d_ic2.ed_unvan.text(), "ANADOLU SEVK A.Ş.")
        self.assertEqual(d_ic2.ed_sehir.text(), "Ankara")

        # 3. Modül buton bağlantıları
        win_gm = QtWidgets.QMainWindow()
        win_gm.arayuz_profili = "KLASIK"
        gm = GenelMuhasebeWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_gm)
        for attr in ("zb_bosalt", "zb_kopyala", "zb_kdv1", "zb_hizli_fis"):
            self.assertTrue(hasattr(gm, attr), f"Eksik GenelMuhasebe butonu: {attr}")
        win_gm.close()

        win_fm = QtWidgets.QMainWindow()
        win_fm.arayuz_profili = "KLASIK"
        fm = FaturaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_fm)
        self.assertTrue(hasattr(fm, "z_ilgili_cari"))
        win_fm.close()

    def test_zirve_kurumlar_kdv2_serbest_ve_bordro_klasik(self) -> None:
        from PyQt5 import QtWidgets
        from zirvepardus.ui.bordro_beyanname import (
            BeyannamelerModuleWidget,
            PersonelBordroWidget,
            ZirveSerbestMeslekMakbuzuWidget,
        )
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveKdv2BeyannamesiDialog,
            ZirveKurumlarVergisiBeyannamesiDialog,
        )

        QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

        # 1. ZirveKurumlarVergisiBeyannamesiDialog (1010)
        d_kv = ZirveKurumlarVergisiBeyannamesiDialog(self.repo, self.firma_id)
        self.assertEqual(d_kv.tabs.count(), 8)
        d_kv.spn_ticari_kar.setValue(100000.0)
        res_kv = d_kv.recalc_vergi()
        self.assertAlmostEqual(res_kv["kv"], 25000.0, places=2)
        d_kv.save_beyanname(show_msg=False)
        xml_kv = d_kv.build_xml_content()
        self.assertIn("KURUMLAR_1010", xml_kv)

        d_kv2 = ZirveKurumlarVergisiBeyannamesiDialog(self.repo, self.firma_id)
        self.assertAlmostEqual(d_kv2.spn_hesaplanan_kv.value(), 25000.0, places=2)

        # 2. ZirveKdv2BeyannamesiDialog (1015B)
        d_kdv2 = ZirveKdv2BeyannamesiDialog(self.repo, self.firma_id)
        self.assertEqual(d_kdv2.tabs.count(), 6)
        d_kdv2.add_kesinti_row("1234567890", "TEDARİKÇİ A.Ş.", 10000.0, 20.0, "9/10")
        self.assertIn("1.800,00", d_kdv2.lbl_odenecek_kdv2.text())
        d_kdv2.save_beyanname(show_msg=False)
        self.assertIn("KDV2_1015B", d_kdv2.build_xml_content())

        d_kdv2_b = ZirveKdv2BeyannamesiDialog(self.repo, self.firma_id)
        self.assertEqual(d_kdv2_b.tbl_kesinti.rowCount(), 1)
        self.assertIn("1.800,00", d_kdv2_b.lbl_odenecek_kdv2.text())

        # 3. Klasik Zirve modül üst barları (Beyannameler, SMM, Personel/Bordro)
        win_by = QtWidgets.QMainWindow()
        win_by.arayuz_profili = "KLASIK"
        bm = BeyannamelerModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_by)
        for attr in ("zb_kdv1", "zb_kdv2", "zb_ygv", "zb_kv", "zb_gecici", "zb_kapat"):
            self.assertTrue(hasattr(bm, attr), f"Eksik Beyanname butonu: {attr}")
        win_by.close()

        win_smm = QtWidgets.QMainWindow()
        win_smm.arayuz_profili = "KLASIK"
        smm = ZirveSerbestMeslekMakbuzuWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_smm)
        for attr in ("zb_smm_kaydet", "zb_smm_hazirla", "zb_smm_muhsgk", "zb_smm_fis"):
            self.assertTrue(hasattr(smm, attr), f"Eksik SMM butonu: {attr}")
        win_smm.close()

        win_pb = QtWidgets.QMainWindow()
        win_pb.arayuz_profili = "KLASIK"
        pb = PersonelBordroWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_pb)
        for attr in ("zb_yeni_per", "zb_kaydet_per", "zb_bordro_hazirla", "zb_ayarlar", "zb_bildirge", "zb_ise_giris", "zb_isten_cikis", "zb_yazdir", "zb_sayfa_gec", "lst_zirve_personel", "ed_zb_sgk_no", "zirve_per_tabs"):
            self.assertTrue(hasattr(pb, attr), f"Eksik Bordro butonu/alanı: {attr}")
        self.assertEqual(pb.zirve_per_tabs.count(), 7)
        self.assertEqual(pb._zirve_bordro_stack.currentIndex(), 0)
        pb.zb_sayfa_gec.click()
        self.assertEqual(pb._zirve_bordro_stack.currentIndex(), 1)
        pb.zb_sayfa_gec.click()
        self.assertEqual(pb._zirve_bordro_stack.currentIndex(), 0)
        pb._new_zirve_personel_form()
        pb.ed_zp_ad.setText("AYŞE")
        pb.ed_zp_soyad.setText("KAYA")
        pb.ed_zp_tc.setText("12345678901")
        pb.spn_zp_ucret.setValue(42500.0)
        pb.ed_zp_sgk_sicil.setText("SGK-9988")
        pb.ed_zp_adres.setText("Kızılay Mah. Çankaya/Ankara")
        pb.ed_zp_iban.setText("TR330006100519786457841326")
        pb.txt_zp_notlar.setPlainText("Zirve personel notu")
        pb._save_zirve_personel()
        win_pb.close()

        win_pb2 = QtWidgets.QMainWindow()
        win_pb2.arayuz_profili = "KLASIK"
        pb2 = PersonelBordroWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_pb2)
        self.assertGreaterEqual(pb2.lst_zirve_personel.count(), 1)
        found = False
        for i in range(pb2.lst_zirve_personel.count()):
            if "AYŞE KAYA" in pb2.lst_zirve_personel.item(i).text():
                pb2.lst_zirve_personel.setCurrentRow(i)
                found = True
                break
        self.assertTrue(found, "Kaydedilen Zirve personeli listede bulunamadı")
        self.assertEqual(pb2.ed_zp_tc.text(), "12345678901")
        self.assertAlmostEqual(pb2.spn_zp_ucret.value(), 42500.0, places=2)
        self.assertEqual(pb2.ed_zp_sgk_sicil.text(), "SGK-9988")
        self.assertEqual(pb2.ed_zp_adres.text(), "Kızılay Mah. Çankaya/Ankara")
        self.assertEqual(pb2.ed_zp_iban.text(), "TR330006100519786457841326")
        self.assertEqual(pb2.txt_zp_notlar.toPlainText(), "Zirve personel notu")

        from zirvepardus.ui.bordro_beyanname import ZirveBordroHazirlaDialog, ZirveBordroRaporDialog

        dlg_h = ZirveBordroHazirlaDialog(self.repo, self.firma_id, parent=pb2)
        self.assertTrue(dlg_h.rb_tip_firma.isChecked())
        self.assertTrue(dlg_h.rb_sekil_1.isChecked())
        self.assertTrue(dlg_h.rb_tur_asil.isChecked())
        self.assertTrue(dlg_h.chk_puantaj_tablo.isChecked())
        dlg_h.close()

        dlg_r = ZirveBordroRaporDialog(self.repo, self.firma_id, donem_ay=1, donem_yil=2026, parent=pb2)
        self.assertTrue(dlg_r.rb_r_sec_firma.isChecked())
        self.assertEqual(len(dlg_r.rapor_radios), 20)
        self.assertTrue(dlg_r.rapor_radios[0][0].isChecked())
        dlg_r.close()

        self.assertTrue(pb2.chk_zb_genel.isChecked())
        self.assertEqual(pb2.tbl_zb_genel_liste.columnCount(), 5)
        self.assertGreaterEqual(pb2.tbl_zb_genel_liste.rowCount(), 1)
        pb2.zb_sayfa_gec.click()
        self.assertEqual(pb2._zirve_bordro_stack.currentIndex(), 1)
        self.assertEqual(pb2.tbl_zb_b1.columnCount(), 14)
        self.assertEqual(pb2.tbl_zb_b2.columnCount(), 15)
        self.assertEqual(pb2.tbl_zb_b3.columnCount(), 11)
        self.assertEqual(pb2.tbl_zb_b4.columnCount(), 10)
        pb2.zb_sayfa_gec.click()
        self.assertEqual(pb2._zirve_bordro_stack.currentIndex(), 0)

        from zirvepardus.ui.bordro_beyanname import ZirveBildirgeRaporlarDialog, ZirvePuantajBilgiGirisiDialog

        dlg_p = ZirvePuantajBilgiGirisiDialog(self.repo, self.firma_id, donem_ay=11, donem_yil=2026, parent=pb2)
        self.assertEqual(dlg_p.tbl_puantaj_f4.columnCount(), 18)
        self.assertEqual(dlg_p.tbl_ek_kesinti_f6.columnCount(), 6)
        self.assertGreaterEqual(dlg_p.tbl_puantaj_f4.rowCount(), 1)
        dlg_p.tbl_pc_gun.item(0, 0).setText("R")
        self.assertEqual(dlg_p.tbl_puantaj_f4.item(0, 6).text(), "1")
        self.assertEqual(dlg_p.tbl_puantaj_f4.item(0, 12).text(), "29")
        dlg_p.chk_tum_ek_evet.setChecked(True)
        self.assertEqual(dlg_p.tbl_ek_odeme_f5.item(0, 5).text(), "E")
        dlg_p._uygula_tum_subeye()
        if dlg_p.tbl_puantaj_f4.rowCount() > 1:
            self.assertEqual(dlg_p.tbl_puantaj_f4.item(1, 6).text(), "1")
            self.assertEqual(dlg_p.tbl_puantaj_f4.item(1, 12).text(), "29")
        dlg_p._kaydet_ve_hazirla_f2()
        saved_b = self.repo.list_bordrolar(self.firma_id, donem_ay=11, donem_yil=2026)
        self.assertGreaterEqual(len(saved_b), 1)
        dlg_p.close()

        dlg_e = ZirveBildirgeRaporlarDialog(self.repo, self.firma_id, parent=pb2)
        self.assertEqual(dlg_e.lst_raporlar.count(), 6)
        self.assertGreaterEqual(len(dlg_e._evrak_radios), 38)
        dlg_e.close()

        from zirvepardus.ui.bordro_beyanname import ZirveGelirVergisiBeyannamesiDialog

        dlg_ygv = ZirveGelirVergisiBeyannamesiDialog(self.repo, self.firma_id, yil=2026, parent=pb2)
        self.assertEqual(dlg_ygv.tabs.count(), 6)
        self.assertEqual(dlg_ygv.tbl_ticari_kazanc.columnCount(), 8)
        dlg_ygv.btn_vg_ind_hesapla.click()
        html_ygv = dlg_ygv._generate_report_html()
        self.assertIn("YILLIK GELİR VERGİSİ BEYANNAMESİ", html_ygv)
        self.assertIn("GELİR VERGİSİ SAFİ MATRAHI", html_ygv)
        dlg_ygv.close()
        win_pb2.close()

    def test_zirve_muhsgk_1003a_ve_epaket_klasik(self) -> None:
        from PyQt5 import QtWidgets
        from zirvepardus.ui.bordro_beyanname import BeyannamelerModuleWidget
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveEBeyannamePaketDialog,
            ZirveMuhsgkBeyannamesiDialog,
        )

        QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

        # 1. ZirveMuhsgkBeyannamesiDialog (1003A)
        d_muh = ZirveMuhsgkBeyannamesiDialog(self.repo, self.firma_id, ay=1)
        self.assertEqual(d_muh.tabs.count(), 8)
        res_m = d_muh.prepare_beyanname(show_msg=False)
        self.assertGreaterEqual(res_m["matrah"], 0.0)
        d_muh.save_beyanname(show_msg=False)
        self.assertGreaterEqual(d_muh.lst_hazir_donemler.count(), 1)
        self.assertIn("MUHSGK_1003A", d_muh.build_xml_content())
        d_muh.close()

        # 2. ZirveEBeyannamePaketDialog
        d_ep = ZirveEBeyannamePaketDialog(self.repo, self.firma_id)
        self.assertEqual(d_ep.tbl_paket.columnCount(), 14)
        self.assertGreaterEqual(d_ep.tbl_paket.rowCount(), 1)
        d_ep.scan_records()
        pkg = d_ep.create_package(show_msg=False)
        self.assertEqual(pkg["paket_adi"], "BEYAN_PAKET")
        d_ep.close()

        # 3. BeyannamelerModuleWidget klasik üst bar yeni butonları
        win_by = QtWidgets.QMainWindow()
        win_by.arayuz_profili = "KLASIK"
        bm = BeyannamelerModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win_by)
        for attr in ("zb_muhsgk", "zb_epaket", "open_zirve_muhsgk_dialog", "open_ebeyanname_paket_dialog"):
            self.assertTrue(hasattr(bm, attr), f"Eksik Beyanname özelliği: {attr}")
        win_by.close()

    def test_zirve_on_ve_genel_muhasebe_klasik_moduller(self) -> None:
        from PyQt5 import QtWidgets
        from zirvepardus.ui.cek_senet import CekSenetModuleWidget
        from zirvepardus.ui.demirbas import DemirbasModuleWidget
        from zirvepardus.ui.finans_kasa_banka import GelirGiderWidget
        from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget

        QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        win = QtWidgets.QMainWindow()
        win.arayuz_profili = "KLASIK"

        dmb = DemirbasModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        for attr in ("zb_yeni", "zb_kaydet", "zb_kapat", "ed_zk_kod", "tbl_degerleme_ozet"):
            self.assertTrue(hasattr(dmb, attr), f"Eksik Demirbaş özelliği: {attr}")
        dmb.close()

        cs = CekSenetModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        for attr in ("zb_cs_yazdir", "zb_bordro_yaz", "zb_raporlar"):
            self.assertTrue(hasattr(cs, attr), f"Eksik Çek/Senet özelliği: {attr}")
        cs.close()

        gg = GelirGiderWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        for attr in ("zb_gg_yeni", "zb_gg_duzelt", "zb_gg_sil", "zb_gg_rapor", "zb_gg_kapat"):
            self.assertTrue(hasattr(gg, attr), f"Eksik Gelir/Gider özelliği: {attr}")
        gg.close()

        gm = GenelMuhasebeWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        for attr in ("zb_hp", "zb_oto", "zb_kur", "zb_aylik", "zb_fis_isl"):
            self.assertTrue(hasattr(gm, attr), f"Eksik Genel Muhasebe özelliği: {attr}")
        gm.close()

        from zirvepardus.ui.gib_ebelge import ZirveGibEBelgeWidget
        from zirvepardus.ui.isletme_defteri import IsletmeDefteriWidget
        from zirvepardus.ui.ticari_ayarlar import TicariAyarlarWidget

        ta = TicariAyarlarWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        for attr in ("zb_yetki", "zb_depo", "zb_satici", "zb_seri", "zb_pos", "zb_kapat"):
            self.assertTrue(hasattr(ta, attr), f"Eksik Ticari Ayarlar özelliği: {attr}")
        ta.close()

        isl = IsletmeDefteriWidget(self.repo, self.firma_id, close_callback=lambda: None, parent=win)
        for attr in ("zb_kdv_ozet", "zb_kdv_gec", "zb_muh_gec"):
            self.assertTrue(hasattr(isl, attr), f"Eksik İşletme Defteri özelliği: {attr}")
        isl.close()

        gib = ZirveGibEBelgeWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        self.assertEqual(gib.tabs.count(), 4)
        gib.close()

        # FirmaBilgileriWidget -> Defter / Firma Modül Bilgileri (2. sekme)
        from zirvepardus.ui.login_firma import FirmaBilgileriWidget

        fb = FirmaBilgileriWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        self.assertEqual(fb.tabs.count(), 11)
        self.assertEqual(len(fb._modul_checks), 27)
        fb._modul_checks["e_defter"].setChecked(True)
        fb.rb_muhsgk_ucaylik.setChecked(True)
        fb.chk_muhsgk_vergi_3ay.setChecked(True)
        fb.save()
        fb.close()

        fb2 = FirmaBilgileriWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        self.assertTrue(fb2._modul_checks["e_defter"].isChecked())
        self.assertTrue(fb2.rb_muhsgk_ucaylik.isChecked())
        self.assertTrue(fb2.chk_muhsgk_vergi_3ay.isChecked())
        fb2.close()
        win.close()

    def test_zirve_ustat_fis_ve_hesap_bilgi_girisi(self) -> None:
        from zirvepardus.ui.genel_muhasebe import GenelMuhasebeWidget
        from zirvepardus.ui.zirve_finansman_dialogs import (
            ZirveHesapBilgiGirisiDialog,
            ZirveHesapPlaniDialog,
            ZirveUstatFisDialog,
        )

        # 1. ZirveUstatFisDialog -> Binek Araçlar %70/%30 KKEG formül hesaplaması
        uf = ZirveUstatFisDialog(self.repo, self.firma_id)
        self.assertGreaterEqual(uf.lst_tanimlar.count(), 5)
        self.assertEqual(uf.tbl_formula.rowCount(), 7)
        uf.tbl_formula.item(0, 4).setText("10000")
        uf.recalculate_formulas()

        beklenen = [10000.0, 5833.40, 1166.60, 2500.0, 500.0, 3000.0, 3000.0]
        for idx, exp in enumerate(beklenen):
            self.assertAlmostEqual(
                uf._parse_tr_num(uf.tbl_formula.item(idx, 4).text()),
                exp,
                places=2,
                msg=f"Satır A{idx + 1} tutarı hatalı",
            )
        self.assertIn("DENGEDE", uf.lbl_denge.text())

        fis_id = uf.save_to_voucher()
        self.assertIsNotNone(fis_id)
        self.assertEqual(uf.saved_fis_id, fis_id)
        fis = self.repo.get_muhasebe_fisi(int(fis_id))
        self.assertIsNotNone(fis)
        self.assertEqual(len(fis["satirlar"]), 7)
        uf.close()

        # 2. ZirveHesapBilgiGirisiDialog & ZirveHesapPlaniDialog
        hb = ZirveHesapBilgiGirisiDialog(self.repo, self.firma_id, "100.01", "MERKEZ TL KASASI")
        hb.cmb_kdv.setCurrentText("20")
        hb.ed_kdv_hesap.setText("191.20")
        hb.chk_babs.setChecked(True)
        hb.chk_kur_farki.setChecked(True)
        hb.save_bilgi()
        hb.close()

        hb2 = ZirveHesapBilgiGirisiDialog(self.repo, self.firma_id, "100.01")
        self.assertEqual(hb2.cmb_kdv.currentText(), "20")
        self.assertEqual(hb2.ed_kdv_hesap.text(), "191.20")
        self.assertTrue(hb2.chk_babs.isChecked())
        self.assertTrue(hb2.chk_kur_farki.isChecked())
        hb2.close()

        hp = ZirveHesapPlaniDialog(self.repo, self.firma_id)
        self.assertIn("Hesap Sayısı =", hp.lbl_hesap_sayisi.text())
        self.assertTrue(hasattr(hp, "btn_bilgi_girisi"))
        hp.close()

        # 3. GenelMuhasebeWidget KLASIK profil -> Üstat Fiş F6 ve alt bilgi şeridi
        win = QtWidgets.QWidget()
        win.arayuz_profili = "KLASIK"
        gm = GenelMuhasebeWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        self.assertTrue(hasattr(gm, "zb_ustat_fis"))
        self.assertTrue(hasattr(gm, "lbl_z_ana_hesap"))
        self.assertTrue(hasattr(gm, "rb_z_kdv_dahil"))
        gm.close()
        win.close()

    def test_zirve_e_defter_modulu(self) -> None:
        from zirvepardus.ui.e_defter import (
            ZirveEDefterHazirlaDialog,
            ZirveEDefterMaliMuhurDialog,
            ZirveEDefterWidget,
        )

        # 1. Mali Mühür Bilgileri kalıcılığı
        mm = ZirveEDefterMaliMuhurDialog(self.repo, self.firma_id)
        mm.rb_bulut.setChecked(True)
        mm.save_and_accept()
        mm.close()

        mm2 = ZirveEDefterMaliMuhurDialog(self.repo, self.firma_id)
        self.assertTrue(mm2.rb_bulut.isChecked())
        mm2.close()

        # 2. Yeni E-Defter Sihirbazı seçenekleri
        hz = ZirveEDefterHazirlaDialog()
        self.assertTrue(hz.chk_uygunluk.isChecked())
        self.assertTrue(hz.chk_ikincil_kopya.isChecked())
        opts = hz.get_options()
        self.assertIn("defter_tipi", opts)
        hz.close()

        # 3. ZirveEDefterWidget 5 sekme + hazırlama + gönderim + uygunluk + silme
        ed = ZirveEDefterWidget(self.repo, self.firma_id, close_cb=lambda: None)
        self.assertEqual(ed.tabs.count(), 5)
        self.assertIn("Bulutta İmzalama", ed.lbl_firma_bant.text())

        olusan = ed.hazirla_defter(3, 2026, "YEVMIYE_KEBIR")
        self.assertEqual(len(olusan), 2)
        self.assertEqual(ed.tbl_yevmiye.rowCount(), 1)
        self.assertEqual(ed.tbl_kebir.rowCount(), 1)

        env = ed.hazirla_defter(12, 2026, "ENVANTER")
        self.assertEqual(len(env), 1)
        self.assertEqual(ed.tbl_envanter.rowCount(), 1)

        gonderilen = ed.gonder_tum_bekleyenler()
        self.assertEqual(gonderilen, 3)
        self.assertEqual(ed.tbl_yevmiye.item(0, 8).text(), "Evet")
        self.assertIn("GİB Onaylı", ed.tbl_yevmiye.item(0, 7).text())
        self.assertEqual(ed.tbl_yedek.rowCount(), 3)

        ozet = ed.run_uygunluk_kontrolu()
        self.assertIn("vuk_disi", ozet)
        self.assertIn("tms_disi", ozet)

        ed.tabs.setCurrentIndex(0)
        ed.tbl_yevmiye.selectRow(0)
        self.assertTrue(ed.sil_secili_defter())
        self.assertEqual(ed.tbl_yevmiye.rowCount(), 0)
        ed.chk_silinmis.setChecked(True)
        self.assertEqual(ed.tbl_yevmiye.rowCount(), 1)
        ed.close()

    def test_zirve_ebelge_paketi_ve_fatura_entegrasyonu(self) -> None:
        from PyQt5 import QtCore
        from zirvepardus.ui.e_belge_paketi import ZirveEBelgePaketiDialog
        from zirvepardus.ui.fatura_irsaliye import FaturaModuleWidget

        c1 = self.repo.upsert_cari(self.firma_id, "120.88.001", "E-FATURA TEST MÜŞTERİ A.Ş.", "ALICI", vergi_no="1234567890")
        s1 = self.repo.upsert_stok(self.firma_id, "STK-EF01", "BULUT LİSANS", "Adet", 20.0, 500.0, 1000.0)
        self.repo.save_fatura(
            firma_id=self.firma_id,
            fatura_no="EFAT-2026-001",
            fatura_turu="SATIS",
            tarih="2026-04-15",
            cari_id=c1,
            kalemler=[
                {
                    "stok_id": s1,
                    "stok_kodu": "STK-EF01",
                    "stok_adi": "BULUT LİSANS",
                    "miktar": 2.0,
                    "birim": "Adet",
                    "birim_fiyat": 1000.0,
                    "kdv_orani": 20.0,
                }
            ],
        )

        # 1. ZirveEBelgePaketiDialog gönderim + ticari onay + GİB HTML
        dlg = ZirveEBelgePaketiDialog(self.repo, self.firma_id, mod="EFATURA")
        self.assertGreaterEqual(dlg.tbl_gonderilecek.rowCount(), 1)
        self.assertEqual(dlg.gonder_secilenler(senaryo="TICARIFATURA"), 1)
        self.assertGreaterEqual(dlg.tbl_onay_bekleyen.rowCount(), 1)
        self.assertTrue(dlg.onayla_secili(True))
        self.assertGreaterEqual(dlg.tbl_gonderilenler.rowCount(), 1)

        gib_no = dlg.tbl_gonderilenler.item(0, 4).text()
        self.assertTrue(gib_no.startswith("ZRV"))
        self.assertEqual(len(gib_no), 16)

        rec = dlg.tbl_gonderilenler.item(0, 0).data(QtCore.Qt.UserRole)
        html = dlg.build_gib_belge_html(rec)
        self.assertIn("ETTN", html)
        self.assertIn("GİB", html)

        # 2. Gelen e-Fatura sorgulama + alış faturasına aktarma
        onceki_faturalar = len(self.repo.list_faturalar(self.firma_id))
        self.assertGreaterEqual(dlg.gelen_faturalari_sorgula(), 2)
        yeni_alis_id = dlg.gelen_faturayi_alisa_aktar()
        self.assertIsNotNone(yeni_alis_id)
        self.assertEqual(len(self.repo.list_faturalar(self.firma_id)), onceki_faturalar + 1)
        dlg.close()

        # 3. FaturaModuleWidget KLASIK profil -> 15 belge türü + e-Belge butonları
        win = QtWidgets.QWidget()
        win.arayuz_profili = "KLASIK"
        fm = FaturaModuleWidget(self.repo, self.firma_id, close_cb=lambda: None, parent=win)
        for attr in ("z_efatura", "z_earsiv", "z_egider", "z_emustahsil"):
            self.assertTrue(hasattr(fm, attr), f"Eksik fatura e-Belge butonu: {attr}")
        gercek_aksiyonlar = [a for a in fm.z_b1.menu().actions() if not a.isSeparator()]
        self.assertGreaterEqual(len(gercek_aksiyonlar), 15)
        fm.close()
        win.close()


if __name__ == "__main__":
    unittest.main()
