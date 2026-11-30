import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from ssrf_analysis.session_data import (
    SessionDataError,
    SessionDataWriter,
    load_npz_numeric,
    validate_session_id,
)
from ssrf_analysis.operator_waveform import build_operator_waveform_plan
from ssrf_analysis.waveform_planner import FitSnapshot, build_waveform_plan
from ssrf_analysis.waveform_stager import WaveformStager, WAVEFORM_STAGE_REQUEST_PV


class FakePlan:
    waveform_points = 8192
    control_points = 84
    period_s = 0.01

    f_peak_mhz = np.linspace(
        32.63,
        32.65,
        41,
    )

    f_shoulder_mhz = np.linspace(
        32.68,
        32.72,
        41,
    )

    peak_weights = np.linspace(
        1.0,
        2.0,
        41,
    )

    shoulder_weights = np.linspace(
        2.0,
        1.0,
        41,
    )

    control_time_s = np.linspace(
        0.0,
        0.01,
        control_points,
        endpoint=False,
    )

    control_offset_mhz = np.linspace(
        -0.7,
        0.7,
        control_points,
    )

    normalized_samples = np.linspace(
        -1.0,
        1.0,
        waveform_points,
    )

    physical_voltage_v = np.linspace(
        -0.7,
        0.7,
        waveform_points,
    )


class TestSessionDataWriter(
    unittest.TestCase
):

    def test_safe_session_id(
        self
    ):
        self.assertEqual(
            validate_session_id(
                "ssrf-20260925T150000Z-abcd1234"
            ),
            "ssrf-20260925T150000Z-abcd1234",
        )

        for bad in (
            "",
            "..",
            "../escape",
            "a/b",
            "a b",
        ):
            with self.assertRaises(
                ValueError
            ):
                validate_session_id(
                    bad
                )

    def test_write_waveform_product(
        self
    ):
        with tempfile.TemporaryDirectory() as tmp:
            writer = SessionDataWriter(
                root=tmp
            )

            path = writer.write_waveform_data(
                session_id="session-1",
                plan=FakePlan(),
            )

            self.assertTrue(
                path.is_file()
            )

            data = load_npz_numeric(
                path
            )

            self.assertEqual(
                data[
                    "normalized_samples"
                ].size,
                8192,
            )

            self.assertEqual(
                data[
                    "physical_voltage_v"
                ].size,
                8192,
            )

            # The legacy/pre-resampling control trajectory
            # is intentionally shorter than the final ARB.
            self.assertEqual(
                data[
                    "control_time_s"
                ].size,
                84,
            )

            self.assertEqual(
                data[
                    "control_offset_mhz"
                ].size,
                84,
            )

            self.assertEqual(
                data[
                    "f_peak_mhz"
                ].size,
                41,
            )

    def test_write_fit_product(
        self
    ):
        with tempfile.TemporaryDirectory() as tmp:
            writer = SessionDataWriter(
                root=tmp
            )

            frequencies = np.linspace(
                32.60,
                32.75,
                101,
            )

            path = writer.write_fit_data(
                session_id="session-1",
                message={
                    "freqs_mhz": frequencies,
                    "data": np.ones(101),
                    "total_fit": np.ones(101) * 0.9,
                    "raw": np.arange(150),
                },
            )

            self.assertTrue(
                path.is_file()
            )

            data = load_npz_numeric(
                path
            )

            self.assertEqual(
                data["freqs_mhz"].size,
                101,
            )

            self.assertEqual(
                data["data"].size,
                101,
            )

            self.assertEqual(
                data["total_fit"].size,
                101,
            )

            self.assertEqual(
                data["raw"].size,
                150,
            )

    def test_invalid_waveform_period_rejected(self):
        for period in (0.0, -0.01, np.nan, np.inf, None):
            with self.subTest(period=period), tempfile.TemporaryDirectory() as tmp:
                plan = FakePlan()
                plan.period_s = period
                with self.assertRaises(SessionDataError):
                    SessionDataWriter(root=tmp).write_waveform_data(
                        session_id="invalid-period", plan=plan,
                    )
                self.assertFalse((Path(tmp) / "invalid-period").exists())

    def test_absent_fit_arrays_create_no_file(
        self
    ):
        with tempfile.TemporaryDirectory() as tmp:
            writer = SessionDataWriter(
                root=tmp
            )

            path = writer.write_fit_data(
                session_id="session-1",
                message={
                    "freqs_mhz": None,
                    "data": None,
                    "raw": None,
                },
            )

            self.assertIsNone(
                path
            )

            self.assertFalse(
                (
                    Path(tmp)
                    / "session-1"
                    / "fit_data.npz"
                ).exists()
            )

    def test_mismatched_fit_arrays_rejected(
        self
    ):
        with tempfile.TemporaryDirectory() as tmp:
            writer = SessionDataWriter(
                root=tmp
            )

            with self.assertRaises(
                SessionDataError
            ):
                writer.write_fit_data(
                    session_id="session-1",
                    message={
                        "freqs_mhz": np.zeros(10),
                        "data": np.zeros(9),
                    },
                )

    def test_mismatched_control_trajectory_rejected(
        self
    ):
        class BadPlan(FakePlan):
            control_offset_mhz = np.linspace(
                -0.7,
                0.7,
                83,
            )

        with tempfile.TemporaryDirectory() as tmp:
            writer = SessionDataWriter(
                root=tmp
            )

            with self.assertRaises(
                SessionDataError
            ):
                writer.write_waveform_data(
                    session_id="session-1",
                    plan=BadPlan(),
                )

    def test_nonfinite_data_rejected(
        self
    ):
        with tempfile.TemporaryDirectory() as tmp:
            writer = SessionDataWriter(
                root=tmp
            )

            with self.assertRaises(
                SessionDataError
            ):
                writer.write_fit_data(
                    session_id="session-1",
                    message={
                        "freqs_mhz": np.array(
                            [1.0, np.nan]
                        )
                    },
                )

    def test_write_all_products(
        self
    ):
        with tempfile.TemporaryDirectory() as tmp:
            writer = SessionDataWriter(
                root=tmp
            )

            products = writer.write_products(
                session_id="session-1",
                message={
                    "freqs_mhz": np.arange(
                        10,
                        dtype=float,
                    ),
                    "data": np.arange(
                        10,
                        dtype=float,
                    ),
                },
                plan=FakePlan(),
            )

            self.assertEqual(
                products.session_id,
                "session-1",
            )

            self.assertTrue(
                Path(
                    products.fit_data_path
                ).is_file()
            )

            self.assertTrue(
                Path(
                    products.waveform_data_path
                ).is_file()
            )


class TestGeneratedWaveformArchive(unittest.IsolatedAsyncioTestCase):
    async def test_saved_waveform_matches_staged_samples_in_both_modes(self):
        manifest = json.loads((
            Path(__file__).parent / "fixtures" / "ssrf_waveform_legacy_reference.json"
        ).read_text())
        for material, fixture in manifest["materials"].items():
            snapshot = FitSnapshot.from_message({
                "material": fixture["wire_material"], "model": fixture["model"],
                "constants_good": True, "constants": fixture["constants"],
            })
            for case in manifest["cases"]:
                plans = {
                    "fit": build_waveform_plan(
                        snapshot, case=case, polarization=0.30,
                        high_polarization=0.30, v_edge_v=0.5,
                    ),
                    "operator": build_operator_waveform_plan(
                        material=material, case=case, polarization=0.30,
                    ),
                }
                for mode, plan in plans.items():
                    with self.subTest(material=material, case=case, mode=mode), \
                            tempfile.TemporaryDirectory() as tmp:
                        writes = []
                        # The actual stager uses this in-memory sink; no EPICS access.
                        stager = WaveformStager(write=lambda pv, values: writes.append((pv, values)))
                        products = SessionDataWriter(root=tmp).write_products(
                            session_id="generated-burn", message={}, plan=plan,
                        )
                        await stager.stage(plan)
                        saved = load_npz_numeric(products.waveform_data_path)
                        self.assertEqual(len(writes), 1)
                        self.assertEqual(writes[0][0], WAVEFORM_STAGE_REQUEST_PV)
                        np.testing.assert_array_equal(saved["normalized_samples"], writes[0][1])
                        np.testing.assert_array_equal(saved["physical_voltage_v"], plan.physical_voltage_v)
                        np.testing.assert_array_equal(saved["control_time_s"], plan.control_time_s)
                        self.assertEqual(saved["sample_time_s"].size, 8192)
                        self.assertEqual(saved["period_s"].tolist(), [plan.period_s])
                        np.testing.assert_allclose(
                            saved["sample_time_s"], np.arange(8192) * plan.period_s / 8192,
                            rtol=0, atol=1e-17,
                        )
                        self.assertLess(saved["sample_time_s"][-1], plan.period_s)
                        self.assertEqual(Path(products.waveform_data_path).name, "waveform_data.npz")


if __name__ == "__main__":
    unittest.main(
        verbosity=2
    )
