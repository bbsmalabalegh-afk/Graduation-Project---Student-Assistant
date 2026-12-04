"""يتأكد إن موديل بسملة الحقيقي (student_model.pkl) بيتحمل ويدي نتايج منطقية.
محتاج xgboost متسطب — لو مش متسطب الاختبار بيتخطى."""
import unittest

try:
    import xgboost  # noqa: F401
except ImportError as e:
    raise unittest.SkipTest(f"xgboost not installed: {e}")

from backend.ml import predictor as ml  # noqa: E402
from tests.test_core import BAD, GOOD  # noqa: E402


class RealModelTests(unittest.TestCase):
    def test_real_model_loads_and_ranks(self):
        p = ml.load_predictor()
        good, bad = p.predict(GOOD), p.predict(BAD)
        print("GOOD:", good.to_dict())
        print("BAD :", bad.to_dict())
        self.assertAlmostEqual(sum(good.probabilities.values()), 1.0, places=2)
        self.assertLess(good.risk_probability, bad.risk_probability)
        self.assertEqual(bad.risk_level, "High")

    def test_scaler_json_matches_training_data(self):
        """scaler.json لازم يطابق الـ scaler اللي بيتبني من train.csv بالظبط."""
        try:
            fresh = ml.build_scaler_from_training_data()
        except ImportError as e:
            self.skipTest(f"pandas/sklearn not installed: {e}")
        js = ml.JsonScaler.load(ml.config.SCALER_JSON)
        for rec in (GOOD, BAD):
            x = ml.record_to_vector(rec)
            self.assertTrue(abs(fresh.transform(x) - js.transform(x)).max() < 1e-9)


if __name__ == "__main__":
    unittest.main()
