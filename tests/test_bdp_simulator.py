"""GİB Beyanname Düzenleme Programı (BDP) Birim Testleri."""

from __future__ import annotations

import os
from pathlib import Path
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from PyQt5 import QtWidgets

from zirvepardus.bdp.main_window import BdpMainWindow, BdpNewDeclarationDialog
from zirvepardus.bdp.models import (
    BEYANNAME_TURLERI,
    BdpDeclaration,
    BdpManager,
    BdpPackage,
    yukle_beyanname_kod_listeleri,
)
from zirvepardus.bdp.packaging_dialog import BdpPackagingDialog
from zirvepardus.db.repository import Repository
from zirvepardus.edonusum.models import EDonusumManager


class TestBdpSimulator(unittest.TestCase):
    """BDP eğitim simülatörü taslak düzenleme, yerel kontrol ve paketleme testleri."""

    @classmethod
    def setUpClass(cls) -> None:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        cls.app = QtWidgets.QApplication.instance()
        if cls.app is None:
            cls.app = QtWidgets.QApplication([])

    def setUp(self) -> None:
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_bdp.db")
        self.repo = Repository(self.db_path)
        self.firma_id = self.repo.create_firma(
            "EGT01",
            "Eğitim Ticaret A.Ş.",
            2026,
            "BILANCO",
            vergi_dairesi="Kızılbey Vergi Dairesi",
            vergi_no="1234567890",
        )

        # Özel BDP dizini
        self.bdp_dir = os.path.join(self.temp_dir, "bdp_data")
        os.environ["ZIRVE_BDP_DIR"] = self.bdp_dir
        self.manager = BdpManager(self.repo)

    def tearDown(self) -> None:
        self.repo.close()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_bdp_declaration_creation_and_calculation(self) -> None:
        """KDV-1 beyannamesi oluşturma ve sonuç hesaplarının canlı hesaplanması testi."""
        decl = self.manager.create_new_declaration(
            firma_id=self.firma_id,
            beyan_turu="KDV1",
            donem_yil=2026,
            donem_ay=1,
        )
        self.assertIsNotNone(decl)
        self.assertEqual(decl.beyan_turu, "KDV1")

        # Matrah ve indirim gir
        decl.matrah_data = {"matrah_20": 100000.0, "matrah_10": 20000.0, "matrah_1": 0.0}
        decl.indirim_data = {"onceki_devir": 5000.0, "bu_donem_indirilecek": 7000.0}
        decl.calculate_results()

        # Hesaplanan KDV = (100.000 * 0.20) + (20.000 * 0.10) = 20.000 + 2.000 = 22.000 TL
        # İndirimler Toplamı = 5.000 + 7.000 = 12.000 TL
        # Ödenecek KDV = 22.000 - 12.000 = 10.000 TL
        # Damga Vergisi = 584.20 TL
        # Toplam Tahakkuk = 10.584.20 TL
        self.assertAlmostEqual(decl.matrah_data["hesaplanan_kdv"], 22000.0, places=2)
        self.assertAlmostEqual(decl.indirim_data["toplam_indirim"], 12000.0, places=2)
        self.assertAlmostEqual(decl.sonuc_data["odenecek_vergi"], 10000.0, places=2)
        self.assertAlmostEqual(decl.sonuc_data["devreden_vergi"], 0.0, places=2)
        self.assertAlmostEqual(decl.sonuc_data["toplam_tahakkuk"], 10584.20, places=2)

    def test_bdp_local_validation_is_not_official_sematron_validation(self) -> None:
        """Simülatör alan kontrollerini resmî şematron iddiası olmadan doğrula."""
        decl = self.manager.create_new_declaration(self.firma_id, "KDV1", 2026, 1)

        hatalar = decl.validate_local()
        self.assertEqual(len(hatalar), 0)

        # Hatalı VKN uzunluğu
        decl.vergi_no = "123456789"
        decl.tc_kimlik_no = ""
        hatalar_vkn = decl.validate_local()
        self.assertTrue(any("10 haneli" in h for h in hatalar_vkn))

        decl.vergi_no = "1234567890"
        decl.vergi_dairesi = ""
        hatalar_vd = decl.validate_local()
        self.assertTrue(any("Vergi Dairesi" in h for h in hatalar_vd))
        self.assertEqual(decl.validate_sematron(), hatalar_vd)

    def test_bdp_xml_generation(self) -> None:
        """Eğitim simülatörünün taslak XML içeriğini doğrula."""
        decl = self.manager.create_new_declaration(self.firma_id, "KDV1", 2026, 1)
        decl.matrah_data = {"matrah_20": 50000.0}
        decl.indirim_data = {"onceki_devir": 2000.0, "bu_donem_indirilecek": 3000.0}
        decl.calculate_results()

        xml = decl.to_xml()
        self.assertIn("ebeyanname:Beyanname", xml)
        self.assertIn('kod="KDV1"', xml)
        self.assertIn("<VergiDairesi>", xml)
        self.assertIn("<MatrahBildirimi>", xml)
        self.assertIn("<SonucHesaplari>", xml)

    def test_bdp_packaging_and_local_portal_simulation(self) -> None:
        """Taslak paket dosyasını ve yerel portal simülasyonu kaydını doğrula."""
        decl = self.manager.create_new_declaration(self.firma_id, "KDV1", 2026, 1)
        decl.matrah_data = {"matrah_20": 80000.0}
        decl.calculate_results()
        self.manager.save_declaration(decl)

        # Paket oluşturma
        pkg = self.manager.create_package([decl], "TEST_KDV1_202601.bxml")
        self.assertTrue(os.path.exists(pkg.dosya_yolu))
        self.assertEqual(len(pkg.beyannameler), 1)

        # Yerel e-Beyanname eğitim simülasyonuna kayıt
        p_id = self.manager.send_package_to_ebeyanname(pkg, self.firma_id)
        self.assertGreater(p_id, 0)
        self.assertTrue(pkg.gonderildi)

        # Yerel portal simülasyonu veritabanındaki kaydı doğrula
        edonusum_mgr = EDonusumManager(self.repo)
        paketler = edonusum_mgr.list_ebeyanname_paketler(self.firma_id)
        p = next(x for x in paketler if x["id"] == p_id)
        self.assertEqual(p["durum"], "ONAY_BEKLIYOR")
        self.assertEqual(p["beyan_turu"], "KDV1")

    def test_bdp_main_window_gui(self) -> None:
        """BdpMainWindow arayüz ve paketleme diyaloğu testi."""
        win = BdpMainWindow(self.repo, firma_id=self.firma_id)
        menu_titles = [action.text().replace("&", "") for action in win.menuBar().actions()]
        self.assertEqual(menu_titles, ["Dosya", "Kayıtlar", "Paketleme", "Yardım"])
        self.assertFalse(win.findChildren(QtWidgets.QToolBar))
        self.assertIn("#86A7CF", win.page_welcome.styleSheet())
        win.show()
        self.app.processEvents()

        # Örnek senaryo yükleme
        win._action_load_sample()
        self.app.processEvents()
        self.assertIsNotNone(win.manager.active_declaration)
        self.assertEqual(win.central_stack.currentIndex(), 1)  # Editor sayfası açık

        # Temel yerel ön kontrol
        valid = win._action_validate()
        self.assertTrue(valid)
        self.assertEqual(win.lbl_sb_durum.text(), "Kontrol: Tamam")
        self.assertIn("Resmî GİB BDP değildir", win.central_stack_warning.toolTip())

        # Paketleme penceresi açma
        dlg = BdpPackagingDialog(win.manager, self.firma_id, parent=win)
        self.assertIn("QPushButton", dlg.styleSheet())
        self.assertEqual(dlg.windowTitle(), "BDP Eğitim Simülatörü — Taslak Paketleme")
        dlg.show()
        self.app.processEvents()
        self.assertGreaterEqual(dlg.tbl_kayitli.rowCount(), 1)

        win.close()

    def test_simulator_can_launch_official_bdp_with_fallback_disabled(self) -> None:
        win = BdpMainWindow(self.repo, firma_id=self.firma_id)
        with patch("zirvepardus.bdp.launcher.launch_bdp", return_value=0) as launch:
            win._action_launch_official_bdp()
        launch.assert_called_once_with(
            prefer_official=True,
            parent=win,
            allow_simulator_fallback=False,
        )
        win.close()

    def test_current_catalog_exposes_all_active_declaration_codes(self) -> None:
        self.assertGreaterEqual(len(BEYANNAME_TURLERI), 40)
        self.assertEqual(BEYANNAME_TURLERI["KDV1"]["versiyon"], "45")
        self.assertEqual(BEYANNAME_TURLERI["GGECICI"]["donem_tip"], "CEYREK")
        self.assertEqual(BEYANNAME_TURLERI["KURUMLAR"]["donem_tip"], "YILLIK")

        quarter_decl = self.manager.create_new_declaration(
            self.firma_id,
            "GGECICI",
            2026,
            4,
            2,
        )
        self.assertEqual(quarter_decl.donem_tip, "CEYREK")
        self.assertIn('deger="Q2"', quarter_decl.to_xml())

    def test_new_declaration_dialog_selects_period_by_form_type(self) -> None:
        dialog = BdpNewDeclarationDialog()
        self.assertIn(dialog.windowTitle(), ["Lütfen Beyanname Tipini Seçiniz", "Beyanname Türü Seçimi"])
        self.assertIn("QDialog", dialog.styleSheet())
        self.assertEqual(dialog.minimumWidth(), 500)
        self.assertEqual(dialog.tbl_tipler.columnCount(), 3)
        self.assertEqual(dialog.tbl_tipler.horizontalHeaderItem(0).text(), "Kodu")
        self.assertEqual(dialog.tbl_tipler.horizontalHeaderItem(1).text(), "Kullanıma Başlama Tarihi")
        self.assertEqual(dialog.tbl_tipler.horizontalHeaderItem(2).text(), "Adı")
        self.assertEqual(dialog.cmb_tur.count(), len(BEYANNAME_TURLERI))

        dialog.cmb_tur.setCurrentIndex(dialog.cmb_tur.findData("GGECICI"))
        self.assertFalse(dialog.cmb_ceyrek.isHidden())
        self.assertTrue(dialog.cmb_ay.isHidden())

        dialog.cmb_tur.setCurrentIndex(dialog.cmb_tur.findData("KURUMLAR"))
        self.assertTrue(dialog.cmb_ceyrek.isHidden())
        self.assertTrue(dialog.cmb_ay.isHidden())
        dialog.close()

    def test_generic_form_data_is_editable_and_exported_as_draft_xml(self) -> None:
        decl = self.manager.create_new_declaration(
            self.firma_id,
            "KDV4",
            2026,
            5,
        )
        decl.matrah_data = {"custom_field": "A&B"}
        decl.indirim_data = {"credit": 125.5}
        self.manager.active_declaration = decl

        win = BdpMainWindow(self.repo, firma_id=self.firma_id)
        win.manager.active_declaration = decl
        win._sync_fields_from_declaration(decl)
        self.assertTrue(win.tabs_form.isTabVisible(4))
        self.assertFalse(win.tabs_form.isTabVisible(0))

        win.genel_matrah_editor.table.item(0, 1).setText('"Updated"')
        edited = win._sync_declaration_from_fields()
        self.assertEqual(edited.matrah_data["custom_field"], "Updated")
        self.assertEqual(edited.indirim_data["credit"], 125.5)
        self.manager.save_declaration(edited)
        saved = self.manager.list_saved_declarations()
        self.assertEqual(saved[0].matrah_data["custom_field"], "Updated")
        self.assertEqual(saved[0].indirim_data["credit"], 125.5)

        root = ET.fromstring(edited.to_xml())
        self.assertEqual(root.attrib["kod"], "KDV4")
        self.assertEqual(root.findtext(".//Alan"), '"Updated"')
        win.close()

    def test_external_draft_file_opens_and_preserves_simulator_data(self) -> None:
        original = self.manager.create_new_declaration(self.firma_id, "KDV4", 2026, 5)
        original.matrah_data = {"custom": 123.5}
        original.ekler_data = [{"liste": "Oranlar", "kod": "20"}]
        with tempfile.TemporaryDirectory() as file_dir:
            path = Path(file_dir) / "sample.bdp"
            path.write_text(
                json.dumps(original.__dict__, ensure_ascii=False),
                encoding="utf-8",
            )
            loaded = self.manager.load_declaration(path)

        self.assertEqual(loaded.beyan_turu, "KDV4")
        self.assertEqual(loaded.matrah_data, {"custom": 123.5})
        self.assertEqual(loaded.ekler_data, [{"liste": "Oranlar", "kod": "20"}])
        self.assertEqual(loaded.dosya_adi, "sample.bdp")
        self.assertIs(self.manager.active_declaration, loaded)

    def test_external_draft_load_reports_invalid_json_and_invalid_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as file_dir:
            path = Path(file_dir) / "broken.bdp"
            path.write_text("{", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Taslak dosyası okunamadı"):
                self.manager.load_declaration(path)

            payload = self.manager.create_new_declaration(self.firma_id, "KDV1", 2026, 1).__dict__.copy()
            payload["matrah_data"] = []
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "matrah_data"):
                self.manager.load_declaration(path)

    def test_open_action_loads_selected_external_draft(self) -> None:
        decl = self.manager.create_new_declaration(self.firma_id, "KDV4", 2026, 5)
        with tempfile.TemporaryDirectory() as file_dir:
            path = Path(file_dir) / "draft.bdp"
            path.write_text(json.dumps(decl.__dict__, ensure_ascii=False), encoding="utf-8")
            win = BdpMainWindow(self.repo, firma_id=self.firma_id)
            with (
                patch.object(QtWidgets.QInputDialog, "getItem", return_value=("Dosyadan taslak aç...", True)),
                patch.object(QtWidgets.QFileDialog, "getOpenFileName", return_value=(str(path), "BDP")),
            ):
                win._action_open()

            self.assertEqual(win.manager.active_declaration.beyan_turu, "KDV4")
            self.assertEqual(win.central_stack.currentIndex(), 1)
            win.close()

    def test_corrupt_local_draft_is_logged_instead_of_silently_ignored(self) -> None:
        broken_file = Path(self.manager.beyan_dir) / "broken.bdp"
        broken_file.write_text("{", encoding="utf-8")
        with self.assertLogs("zirvepardus.bdp.models", level="WARNING") as logs:
            declarations = self.manager.list_saved_declarations()

        self.assertEqual(declarations, [])
        self.assertIn("broken.bdp", logs.output[0])

    def test_draft_json_and_xml_exports_can_be_loaded_and_parsed(self) -> None:
        decl = self.manager.create_new_declaration(self.firma_id, "KDV4", 2026, 5)
        decl.matrah_data = {"alan": "İçerik & taslak"}
        with tempfile.TemporaryDirectory() as output_dir:
            json_path = Path(output_dir) / "backup.json"
            xml_path = Path(output_dir) / "draft.xml"
            self.manager.export_draft_json(decl, json_path)
            self.manager.export_draft_xml(decl, xml_path)

            restored = self.manager.load_declaration(json_path)
            xml_root = ET.parse(xml_path).getroot()

        self.assertEqual(restored.matrah_data, {"alan": "İçerik & taslak"})
        self.assertEqual(xml_root.attrib["kod"], "KDV4")
        self.assertEqual(xml_root.findtext(".//Grup[@ad='Matrah']/Alan"), '"İçerik & taslak"')

    def test_export_actions_add_default_extensions(self) -> None:
        decl = self.manager.create_new_declaration(self.firma_id, "KDV4", 2026, 5)
        win = BdpMainWindow(self.repo, firma_id=self.firma_id)
        win.manager.active_declaration = decl
        win._sync_fields_from_declaration(decl)
        with tempfile.TemporaryDirectory() as output_dir:
            json_path = Path(output_dir) / "backup"
            xml_path = Path(output_dir) / "draft"
            with patch.object(QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(json_path), "JSON")):
                win._action_export_draft_json()
            with patch.object(QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(xml_path), "XML")):
                win._action_export_draft_xml()

            self.assertTrue(json_path.with_suffix(".json").is_file())
            self.assertTrue(xml_path.with_suffix(".xml").is_file())
        win.close()

    def test_export_actions_save_active_draft_to_user_selected_path(self) -> None:
        decl = self.manager.create_new_declaration(self.firma_id, "KDV4", 2026, 5)
        self.manager.active_declaration = decl
        win = BdpMainWindow(self.repo, firma_id=self.firma_id)
        win.manager.active_declaration = decl
        win._sync_fields_from_declaration(decl)
        with tempfile.TemporaryDirectory() as output_dir:
            json_path = Path(output_dir) / "chosen.json"
            xml_path = Path(output_dir) / "chosen.xml"
            with patch.object(QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(json_path), "JSON")):
                win._action_export_draft_json()
            with patch.object(QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(xml_path), "XML")):
                win._action_export_draft_xml()

            self.assertTrue(json_path.is_file())
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))["beyan_turu"], "KDV4")
            self.assertEqual(ET.parse(xml_path).getroot().attrib["kod"], "KDV4")
            self.assertIn("resmî GİB dosyası değildir", win.lbl_sb_info.text())
        win.close()

    def test_versioned_code_lists_can_be_added_saved_and_exported_as_draft_annexes(self) -> None:
        decl = self.manager.create_new_declaration(self.firma_id, "KDV1", 2026, 5)
        win = BdpMainWindow(self.repo, firma_id=self.firma_id)
        win.manager.active_declaration = decl
        win._sync_fields_from_declaration(decl)

        self.assertTrue(win.kod_listeleri_editor.cmb_group.count())
        self.assertGreater(win.kod_listeleri_editor.table.rowCount(), 0)
        win.kod_listeleri_editor.table.setCurrentCell(0, 0)
        win.kod_listeleri_editor.btn_add.click()

        edited = win._sync_declaration_from_fields()
        self.assertEqual(len(edited.ekler_data), 1)
        self.assertTrue(edited.ekler_data[0]["liste"])
        self.assertTrue(edited.ekler_data[0]["kod"])
        self.manager.save_declaration(edited)
        saved = self.manager.list_saved_declarations()[0]
        self.assertEqual(saved.ekler_data, edited.ekler_data)

        root = ET.fromstring(saved.to_xml())
        serialized_annex = root.findtext(".//TaslakEkler/Ek")
        self.assertIsNotNone(serialized_annex)
        self.assertEqual(json.loads(serialized_annex), saved.ekler_data[0])
        win.close()

    def test_code_list_loader_matches_form_version_and_handles_missing_or_invalid_files(self) -> None:
        groups = yukle_beyanname_kod_listeleri("KDV1", "45")
        self.assertTrue(groups)
        self.assertTrue(any(groups.values()))

        with tempfile.TemporaryDirectory() as code_dir:
            directory = Path(code_dir)
            self.assertEqual(
                yukle_beyanname_kod_listeleri("KDV1", "missing", [directory]),
                {},
            )
            (directory / "KDV1_45_Kodlar.xml").write_text("<kodlar><invalid", encoding="utf-8")
            self.assertEqual(
                yukle_beyanname_kod_listeleri("KDV1", "45", [directory]),
                {},
            )

    def test_bdp_official_launcher_and_sync(self) -> None:
        """Resmi GİB BDP tespiti, dizin yolları ve XML aktarımı testi."""
        from zirvepardus.bdp.launcher import find_ebyn_dir, find_official_bdp, get_ebyn_paths, export_xml_to_ebyn

        ebyn_dir = find_ebyn_dir()
        self.assertIsNotNone(ebyn_dir)
        self.assertTrue((ebyn_dir / "beydef.jar").exists())

        official_bdp = find_official_bdp()
        self.assertIsNotNone(official_bdp)
        self.assertTrue(os.path.isfile(official_bdp))

        paths = get_ebyn_paths()
        self.assertTrue(paths["beyannameler"].is_dir())
        self.assertTrue(paths["paketler"].is_dir())

        target = export_xml_to_ebyn("<test>XML</test>", "test_sync.xml")
        self.assertIsNotNone(target)
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_text(encoding="utf-8"), "<test>XML</test>")
        target.unlink(missing_ok=True)

    def test_find_ebyn_dir_skips_install_without_declaration_catalog(self) -> None:
        from zirvepardus.bdp import launcher

        with tempfile.TemporaryDirectory() as missing_catalog_dir:
            missing_catalog = Path(missing_catalog_dir)
            (missing_catalog / "beydef.jar").touch()

            with patch.dict(os.environ, {"GIB_BDP_DIR": str(missing_catalog)}):
                resolved = launcher.find_ebyn_dir()

        self.assertNotEqual(resolved, missing_catalog)
        self.assertIsNotNone(resolved)
        self.assertTrue((resolved / "gecerliBeyannameler.xml").is_file())

    def test_find_official_bdp_falls_back_from_env_script_without_catalog(self) -> None:
        from zirvepardus.bdp import launcher

        bundled_dir = Path(__file__).resolve().parents[1] / "ebyn"
        with tempfile.TemporaryDirectory() as incomplete_dir:
            incomplete_script = Path(incomplete_dir) / "bdp.sh"
            incomplete_script.touch()
            incomplete_script.chmod(0o755)

            with (
                patch.dict(os.environ, {"GIB_BDP_PATH": str(incomplete_script)}),
                patch.object(launcher, "find_ebyn_dir", return_value=bundled_dir),
                patch.object(launcher.os, "chmod"),
            ):
                resolved = launcher.find_official_bdp()

        self.assertEqual(resolved, bundled_dir / "bdp.sh")

    def test_official_launcher_inherits_terminal_errors(self) -> None:
        """Resmi BDP'nin katalog yükleme hatalarını terminale aktar."""
        from zirvepardus.bdp import launcher

        process = object()
        with tempfile.TemporaryDirectory() as runtime_dir:
            runtime = Path(runtime_dir)
            (runtime / launcher._BDP_CATALOG_FILE).touch()
            with (
                patch.object(launcher, "_BDP_RUNTIME_DIR", runtime),
                patch.object(launcher, "find_official_bdp", return_value=Path("/tmp/ebyn/bdp.sh")),
                patch.object(launcher, "get_ebyn_paths", return_value={}),
                patch.object(launcher.subprocess, "Popen", return_value=process) as popen,
            ):
                result = launcher.launch_official_bdp()

        self.assertIs(result, process)
        self.assertNotIn("stdout", popen.call_args.kwargs)
        self.assertNotIn("stderr", popen.call_args.kwargs)

    def test_official_launcher_does_not_open_with_missing_runtime_catalog(self) -> None:
        from zirvepardus.bdp import launcher

        with tempfile.TemporaryDirectory() as runtime_dir:
            with (
                patch.object(launcher, "_BDP_RUNTIME_DIR", Path(runtime_dir)),
                patch.object(launcher, "find_official_bdp", return_value=Path("/tmp/ebyn/bdp.sh")),
                patch.object(launcher.subprocess, "Popen") as popen,
            ):
                result = launcher.launch_official_bdp()

        self.assertIsNone(result)
        popen.assert_not_called()

    def test_simulator_flag_starts_python_entrypoint(self) -> None:
        from zirvepardus.bdp import app as bdp_app
        from zirvepardus.bdp.launcher import launch_bdp

        with patch.object(bdp_app, "main", return_value=0) as sim_main:
            result = launch_bdp(args=["--sim"])

        self.assertEqual(result, 0)
        sim_main.assert_called_once_with(["--sim"])

    def test_bdp_entrypoint_selects_official_or_simulator_mode(self) -> None:
        import bdp_main

        with patch.object(bdp_main, "launch_bdp", return_value=0) as launch:
            self.assertEqual(bdp_main.main([]), 0)
            launch.assert_called_once_with(
                prefer_official=True,
                force_simulator=False,
                allow_simulator_fallback=False,
            )

            launch.reset_mock()
            self.assertEqual(bdp_main.main(["--sim"]), 0)
            launch.assert_called_once_with(
                prefer_official=True,
                force_simulator=True,
                allow_simulator_fallback=False,
            )

            launch.reset_mock()
            self.assertEqual(bdp_main.main(["--simulator"]), 0)
            launch.assert_called_once_with(
                prefer_official=True,
                force_simulator=True,
                allow_simulator_fallback=False,
            )

    def test_bdp_entrypoint_does_not_silently_fall_back_to_simulator(self) -> None:
        import bdp_main
        from zirvepardus.bdp import app as bdp_app
        from zirvepardus.bdp import launcher

        with (
            patch.object(launcher, "find_official_bdp", return_value=None),
            patch.object(bdp_app, "main") as sim_main,
        ):
            result = bdp_main.main([])

        self.assertEqual(result, 1)
        sim_main.assert_not_called()

    def test_official_bdp_check_reports_missing_catalog_and_launcher(self) -> None:
        from zirvepardus.bdp import launcher

        with tempfile.TemporaryDirectory() as runtime_dir:
            with (
                patch.object(launcher, "_BDP_RUNTIME_DIR", Path(runtime_dir)),
                patch.object(launcher, "find_official_bdp", return_value=None),
            ):
                ready, diagnostics = launcher.check_official_bdp()

        self.assertFalse(ready)
        report = "\n".join(diagnostics)
        self.assertIn("gecerliBeyannameler.xml", report)
        self.assertIn("başlatıcısı bulunamadı", report)

    def test_bdp_check_option_prints_status_without_launching(self) -> None:
        import bdp_main

        with (
            patch.object(bdp_main, "check_official_bdp", return_value=(False, ["EKSİK: katalog"])) as check,
            patch.object(bdp_main, "launch_bdp") as launch,
            patch("builtins.print") as print_output,
        ):
            result = bdp_main.main(["--check"])

        self.assertEqual(result, 1)
        check.assert_called_once_with()
        print_output.assert_called_once_with("EKSİK: katalog")
        launch.assert_not_called()

    def test_bdp_check_and_simulator_options_are_mutually_exclusive(self) -> None:
        import bdp_main

        with (
            patch.object(bdp_main, "check_official_bdp") as check,
            patch.object(bdp_main, "launch_bdp") as launch,
            patch("sys.stderr"),
        ):
            with self.assertRaises(SystemExit) as exit_error:
                bdp_main.main(["--check", "--sim"])

        self.assertEqual(exit_error.exception.code, 2)
        check.assert_not_called()
        launch.assert_not_called()

    def test_embedded_bdp_launcher_keeps_legacy_simulator_fallback(self) -> None:
        from zirvepardus.bdp import app as bdp_app
        from zirvepardus.bdp import launcher

        with (
            patch.object(launcher, "find_official_bdp", return_value=None),
            patch.object(bdp_app, "main", return_value=0) as sim_main,
        ):
            result = launcher.launch_bdp()

        self.assertEqual(result, 0)
        sim_main.assert_called_once_with([])


if __name__ == "__main__":
    unittest.main()
