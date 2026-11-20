import copy
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from run_soft_qa import pair_key, request_seed


class ExactInputCacheTests(unittest.TestCase):
    def setUp(self):
        self.config={"agent_model":"model","judge_model":"model","enable_thinking":False,"agent_max_tokens":512,
                     "judge_max_tokens":256,"model_revision":"revision","seed":42}
        self.row={"uid":"Finance/temporal/example","question":"When?","asking_user_id":"User_7",
                  "retrieved":[{"formatted_passage":"first"},{"formatted_passage":"second"}]}

    def key(self,row=None,config=None,gold="date"):
        return pair_key(row or self.row,gold,config or self.config,"agent prompt","judge prompt")

    def test_scores_and_method_labels_are_not_model_inputs(self):
        row=copy.deepcopy(self.row);row["method"]="ablation";row["retrieved"][0]["score"]=0.1
        self.assertEqual(self.key(),self.key(row=row))

    def test_order_is_part_of_exact_input(self):
        row=copy.deepcopy(self.row);row["retrieved"].reverse()
        self.assertNotEqual(self.key(),self.key(row=row))

    def test_revision_budget_seed_and_judge_reference_invalidate_cache(self):
        for key,value in [("model_revision","other"),("agent_max_tokens",1024),("seed",43)]:
            config={**self.config,key:value}
            self.assertNotEqual(self.key(),self.key(config=config))
        self.assertNotEqual(self.key(),self.key(gold="changed reference"))

    def test_seeds_match_known_baseline_schedule(self):
        # These seed values were recorded for this UID in the frozen BM25 run.
        uid = "Finance/abstention/abstention_2"
        self.assertEqual(request_seed(42, uid, "agent"), 1617338254)
        self.assertEqual(request_seed(42, uid, "judge"), 995614297)
        self.assertNotEqual(request_seed(42,"Finance/temporal/example","agent"),request_seed(42,"Finance/temporal/example","judge"))


if __name__=="__main__":unittest.main()
