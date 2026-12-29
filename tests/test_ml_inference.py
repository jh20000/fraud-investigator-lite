import unittest

import numpy as np
import pandas as pd

from ml_scorer import ASSETS, load_schema, load_model, predict_scores, get_ml_score, explain_score


class InferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = pd.read_csv(ASSETS / "demo_transactions.csv")
        cls.labels = pd.read_csv(ASSETS / "demo_labels.csv").set_index("trans_num")
        cls.schema = load_schema()

    def test_exact_model_predictions(self):
        scores = predict_scores(self.samples)
        cutoff = self.schema["threshold"]
        expected = self.labels.loc[self.samples.trans_num, "pred"].to_numpy()
        np.testing.assert_array_equal((scores >= cutoff).astype(int), expected)
        self.assertEqual(len(scores), 12)
        self.assertTrue(np.isfinite(scores).all())
        self.assertTrue(((scores >= 0) & (scores <= 1)).all())

    def test_single_transaction_and_extraneous_label(self):
        row = self.samples.iloc[0].to_dict()
        expected = get_ml_score(row)
        row.update(actual_fraud=1, ml_fraud_score=0.123456)
        self.assertAlmostEqual(get_ml_score(row), expected, places=10)

    def test_required_feature(self):
        with self.assertRaises(ValueError):
            predict_scores(self.samples.drop(columns=["amt"]))

    def test_contribution_shape(self):
        result = explain_score(self.samples)
        self.assertEqual(result.shape, (12, 16))
        self.assertEqual(list(result.columns), load_model().feature_name())


if __name__ == "__main__":
    unittest.main()
