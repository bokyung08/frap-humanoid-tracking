import csv
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PublicationTests(unittest.TestCase):
    def test_balanced_aggregate_table(self):
        with (ROOT / 'results/retained34_summary.csv').open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 14)
        self.assertEqual({row['method'] for row in rows}, {'Baseline', 'FRAP'})
        self.assertTrue(all(int(row['training_seeds']) == 3 and int(row['clips']) == 34 for row in rows))
        self.assertTrue(all(float(row['sample_sd']) >= 0 for row in rows))

    def test_reported_torso_values(self):
        with (ROOT / 'results/retained34_summary.csv').open(encoding='utf-8', newline='') as stream:
            rows = {(row['metric'], row['method']): row for row in csv.DictReader(stream)}
        self.assertAlmostEqual(float(rows['anchor_cm', 'Baseline']['mean']), 66.53829989443061)
        self.assertAlmostEqual(float(rows['anchor_cm', 'FRAP']['mean']), 20.84, places=2)

    def test_no_raw_motion_or_model(self):
        forbidden = {'.npz', '.pt', '.onnx', '.bvh', '.fbx', '.pkl', '.ckpt'}
        self.assertFalse(any(path.suffix.lower() in forbidden for path in ROOT.rglob('*') if '.git' not in path.parts))

    def test_no_course_document(self):
        self.assertFalse(any(re.match(r'^\d{6}_', path.name) or path.suffix in {'.docx', '.pdf', '.hwp'}
                             for path in ROOT.rglob('*') if '.git' not in path.parts))


if __name__ == '__main__':
    unittest.main(verbosity=2)
