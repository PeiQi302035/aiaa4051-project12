import importlib.util
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.common import ROOT, questions_for, search_query, sha256
from group_memory.retrieval import BM25Retriever


class BaselineProtocolTests(unittest.TestCase):
    def test_source_files_match_recorded_checksums(self):
        inventory = json.loads((ROOT / "data/manifest.json").read_text())
        self.assertEqual(sum(d["questions"] for d in inventory["domains"].values()), 715)
        self.assertEqual(sum(d["messages"] for d in inventory["domains"].values()), 120000)
        for source in inventory["source_files"]:
            self.assertEqual(sha256(ROOT / source["path"]), source["sha256"])

    def test_splits_are_disjoint_complete_and_namespaced(self):
        splits = json.loads((ROOT / "data/splits/split_ids.json").read_text())["splits"]
        dev, evaluation = set(splits["dev"]), set(splits["eval"])
        expected = {q["uid"] for d in ["Finance", "Technology"] for q in questions_for(d)}
        self.assertFalse(dev & evaluation)
        self.assertEqual(dev | evaluation, expected)
        self.assertEqual(len(dev) + len(evaluation), 427)

    def test_queries_ignore_gold_answers_and_category_labels(self):
        q = {"question": "What is my deadline?", "asking_user_id": "User_7", "answer": "SECRET_A", "question_type": "user_implicit"}
        before = search_query(q)
        q.update(answer="SECRET_B", question_type="temporal")
        self.assertEqual(before, search_query(q))
        self.assertEqual(before, "User_7 What is my deadline?")

    def test_bm25_indexes_content_only_with_official_tie_order(self):
        # Metadata and synthetic decision/noise labels must not affect baseline retrieval.
        messages = [
            {"content": "release date changed", "author": "User_1", "is_noise": True},
            {"content": "release date changed", "author": "User_7", "is_noise": False},
            {"content": "different content", "author": "User_2"},
        ]
        hits = BM25Retriever(messages).retrieve("release", 3)
        scores = dict(hits)
        self.assertEqual(scores[0], scores[1])
        order = [i for i, _ in hits]
        self.assertLess(order.index(0), order.index(1))

    def test_qa_prompt_matches_official_format_without_gold(self):
        spec = importlib.util.spec_from_file_location("local_qa", ROOT / "scripts/run_qa.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        record = {"question": "What is my deadline?", "asking_user_id": "User_7", "retrieved": [{"formatted_passage": "message"}], "gold_answer": "SECRET", "question_type": "user_implicit"}
        prompt = module.make_agent_prompt(record)
        self.assertEqual(prompt, "Asking user: User_7\n\nQuestion:\nWhat is my deadline?\n\nRetrieved passages:\n[1] message\n\nAnswer the question using the retrieved passages.")
        self.assertNotIn("SECRET", prompt)
        self.assertNotIn("user_implicit", prompt)


if __name__ == "__main__":
    unittest.main()
