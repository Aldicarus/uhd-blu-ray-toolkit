"""
El log de CMv4.0 describe el MKV que sale, no otro.

Tres líneas del upgrade de Spider-Man: Brand New Day (2026-12-11), un disco
P7 MEL con un bin P7 MEL de confianza, contaban un resultado que no era el
que salió (un P8.1 CMv4.0 correcto):

- la Fase B: «source P7 FEL → merge … preservando la FEL. Resultado: P7 FEL
  CMv4.0». Su `🎯 Resultado` salía de una cascada propia de workflow ×
  target_type que repetía la matriz a mano —y usaba el texto del FEL para el
  MEL—. Hoy es el mismo texto que la Fase F anuncia en su `📋 Plan`, leído
  de `cmv40_strategy`;
- la Fase F: «Profile source: P7 MEL (se conserva en el output)», cuando el
  RPU del merge se convierte a Profile 8.1 dos líneas después;
- la Fase H: «Profile 8 ()», con el paréntesis de la capa vacío en todo RPU
  sin capa de mejora.

Los tests ejecutan las fases con los binarios falsos (`cmv40_harness`).
"""
import sys
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
for _p in (str(APP_DIR), str(APP_DIR / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from cmv40_harness import (  # noqa: E402
    PhaseTestCase, RpuProps, make_session, write_artifacts,
)
from models import DoviInfo  # noqa: E402
from aislamiento import directorios_aislados  # noqa: E402

_DESHACER = None


def setUpModule():
    # La Fase H deja hecho el análisis de «Consultar / Editar MKV» y lo
    # escribe en `/config`: ver `aislamiento`.
    global _DESHACER
    _, _DESHACER = directorios_aislados("cmv40_log_sale_test_")


def tearDownModule():
    _DESHACER()

FRAMES = 1000

SRC_FEL = RpuProps(profile=7, el_type="FEL", cm_version="v2.9", frames=FRAMES)
SRC_MEL = RpuProps(profile=7, el_type="MEL", cm_version="v2.9", frames=FRAMES)
SRC_P8 = RpuProps(profile=8, el_type="", cm_version="v2.9", frames=FRAMES)
TGT_P7_FEL = RpuProps(profile=7, el_type="FEL", cm_version="v4.0",
                      frames=FRAMES, has_l8=True)
TGT_P7_MEL = RpuProps(profile=7, el_type="MEL", cm_version="v4.0",
                      frames=FRAMES, has_l8=True)
TGT_P8 = RpuProps(profile=8, el_type="", cm_version="v4.0",
                  frames=FRAMES, has_l8=True)
INJ_P8 = RpuProps(profile=8, el_type="", cm_version="v4.0",
                  frames=FRAMES, has_l8=True)

WORKFLOW_DEL_SOURCE = {"FEL": "p7_fel", "MEL": "p7_mel", "": "p8"}


def _dv_del_source(props: RpuProps) -> DoviInfo:
    """El DoviInfo que la Fase A habría dejado para ese source, con los
    niveles que el bin falso repite: así los gates pasan y la Fase B va por
    la rama de confianza."""
    return DoviInfo(profile=props.profile, el_type=props.el_type,
                    cm_version="v2.9", rpu_present=True,
                    l1_max_cll=1000.6, l6_max_cll=1000,
                    l5_top=138, l5_bottom=138, l5_left=0, l5_right=0)


class TestLaFaseBCuentaLaRutaDelPlan(PhaseTestCase):
    """El `🎯 Resultado` de la Fase B y el `📋 Plan` de la Fase F tienen que
    decir lo mismo: los dos describen la ruta que la confianza deja
    decidida."""

    async def _analizar(self, source: RpuProps, bin_: RpuProps):
        from phases.cmv40_pipeline import _analyze_target_rpu
        rpu = self.wd / "RPU_target.bin"
        rpu.write_bytes(b"\x00" * 64)
        self.tb.define_rpu("RPU_target.bin", **bin_.as_dict())
        s = make_session(self.wd, target_type="", target_trust_ok=False,
                         source_workflow=WORKFLOW_DEL_SOURCE[source.el_type],
                         source_dv_info=_dv_del_source(source),
                         target_trust_gates={})
        await _analyze_target_rpu(s, rpu, self.log)
        return s

    def _resultado(self) -> str:
        [linea] = [l for l in self.log.lines if "🎯 Resultado" in l]
        return linea

    async def test_disco_mel_con_bin_mel_no_dice_fel(self):
        """El caso de Spider-Man: Brand New Day."""
        s = await self._analizar(SRC_MEL, TGT_P7_MEL)
        self.assertEqual(s.target_type, "trusted_p7_mel_final")
        self.assertTrue(s.target_trust_ok, s.target_trust_gates)
        linea = self._resultado()
        self.assertNotIn("FEL", linea)
        self.assertIn("P8.1", linea)

    async def test_en_cada_combinacion_dice_lo_que_dira_la_fase_f(self):
        from i18n import t as tr
        from phases.cmv40_strategy import resolve_plan
        for source in (SRC_FEL, SRC_MEL, SRC_P8):
            for bin_ in (TGT_P7_FEL, TGT_P7_MEL, TGT_P8):
                with self.subTest(source=source.el_type or "P8",
                                  bin=bin_.el_type or "P8"):
                    self.log.lines.clear()
                    s = await self._analizar(source, bin_)
                    self.assertTrue(s.target_trust_ok, s.target_trust_gates)
                    plan = resolve_plan(s).inject
                    self.assertIn(tr(plan.plan_key), self._resultado())
                    self.assertIn(tr(plan.plan_key), plan.plan_text)


class TestLaFaseFNoAtribuyeAlMkvElPerfilDelMerge(PhaseTestCase):

    async def test_disco_mel_el_mkv_sale_p8_y_el_log_no_dice_otra_cosa(self):
        from phases.cmv40_pipeline import run_phase_f_inject
        self.tb.define_rpu("RPU_source.bin", **SRC_MEL.as_dict())
        self.tb.define_rpu("RPU_target.bin", **TGT_P7_MEL.as_dict())
        write_artifacts(self.wd, "RPU_source.bin", props=SRC_MEL)
        write_artifacts(self.wd, "RPU_target.bin", props=TGT_P7_MEL)
        write_artifacts(self.wd, "BL.hevc", props=SRC_MEL)
        s = make_session(self.wd, source_workflow="p7_mel",
                         target_type="trusted_p7_mel_final",
                         target_trust_ok=True, target_trust_gates={})
        await run_phase_f_inject(s, self.log)

        self.assertEqual(self.tb.props_of(self.wd / "BL_injected.hevc").profile, 8)
        [linea] = [l for l in self.log.lines if "Frame counts OK" in l]
        self.assertIn("P7 MEL", linea)
        self.assertNotIn("output", linea,
                         "el P7 MEL es del RPU del merge; el MKV sale P8.1")


class TestUnRpuSinCapaNoLlevaParentesisVacio(PhaseTestCase):

    async def test_fase_h_de_una_salida_single_layer(self):
        from phases.cmv40_pipeline import run_phase_h_validate
        self.tb.define_rpu("RPU_source.bin", **SRC_MEL.as_dict())
        self.tb.define_rpu("RPU_target.bin", **TGT_P7_MEL.as_dict())
        write_artifacts(self.wd, "RPU_source.bin", props=SRC_MEL)
        write_artifacts(self.wd, "RPU_target.bin", props=TGT_P7_MEL)
        write_artifacts(self.wd, "BL_injected.hevc", props=INJ_P8)
        s = make_session(self.wd, source_workflow="p7_mel",
                         target_type="trusted_p7_mel_final",
                         target_trust_ok=True, target_trust_gates={})
        self.tb.define_media(Path(s.source_mkv_path).name,
                             duration=7200.0, frames=FRAMES)
        write_artifacts(self.wd, "source.mkv")
        tmp = self.output_dir / f"{s.output_mkv_name}.tmp"
        write_artifacts(self.output_dir, tmp.name, props=INJ_P8)
        self.tb.define_media(tmp.name, duration=7200.0, frames=FRAMES)

        await run_phase_h_validate(s, self.log)

        texto = "\n".join(self.log.lines)
        self.assertNotIn("()", texto)
        self.assertIn("RPU del MKV final: Profile 8, CM v4.0", texto)
        self.assertIn("Profile 8, CM v4.0", " ".join(
            l for l in self.log.lines if "✓ Validación DV OK" in l))

    async def test_fase_a_de_un_disco_p8(self):
        from phases.cmv40_pipeline import run_phase_a_analyze_source
        s = make_session(self.wd, source_workflow="", target_type="")
        mkv = Path(s.source_mkv_path)
        write_artifacts(self.wd, mkv.name, props=SRC_P8)
        self.tb.define_media(mkv.name, duration=7200.0, frames=FRAMES)
        self.tb.define_rpu("RPU_source.bin", **SRC_P8.as_dict())

        await run_phase_a_analyze_source(s, log_callback=self.log)

        self.assertEqual(s.source_workflow, "p8")
        [linea] = [l for l in self.log.lines if "RPU analizado" in l]
        self.assertIn("Profile 8, CM v2.9", linea)
        self.assertNotIn("()", linea)


class TestLaCapa(unittest.TestCase):

    def test_con_y_sin_capa_de_mejora(self):
        from phases.cmv40_pipeline import _capa
        self.assertEqual(_capa("MEL"), " (MEL)")
        self.assertEqual(_capa(""), "")
        self.assertEqual(_capa(None), "")


if __name__ == "__main__":
    unittest.main()
