#!/usr/bin/env python3
"""Reproduce the frozen development-only reranking suite in a new directory."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from group_memory.common import ROOT, now, sha256, upstream_commit, write_json
from manage_mlx_server import health


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir",type=Path,required=True)
    p.add_argument("--baseline-reference",type=Path,default=ROOT/"results/dev128_20261116")
    args=p.parse_args();run=args.run_dir.resolve();ref=args.baseline_reference.resolve()
    validation=json.loads((ref/"analysis/validation.json").read_text())
    for name,digest in validation["baseline_code_sha256"].items():assert sha256(ROOT/name)==digest,name
    run.mkdir(parents=True,exist_ok=False)
    for dest,source in {"baseline_config.json":ref/"baseline_config.json","split_ids.json":ref/"split_ids.json","method_config.json":ROOT/"configs/soft_rerank_v1.json"}.items():shutil.copyfile(source,run/dest)
    method=json.loads((run/"method_config.json").read_text());assert method["split"]=="dev"
    manifest={"started_at":now(),"status":"running","split":"dev","questions":128,"upstream_commit":upstream_commit(),
              "baseline_reference":str(ref),"variants":method["variants"],"inputs_sha256":{f.name:sha256(f) for f in run.glob("*.json")},
              "source_sha256":{name:sha256(ROOT/name) for name in ["src/group_memory/soft_rerank.py","scripts/run_soft_retrieval.py","scripts/run_soft_qa.py","scripts/check_soft_inputs.py","scripts/run_soft_suite.py"]},"stages":[]}
    write_json(run/"run_manifest.json",manifest)
    def stage(phase,variant,command):
        item={"phase":phase,"variant":variant,"command":command,"started_at":now()};manifest["stages"].append(item);write_json(run/"run_manifest.json",manifest)
        print(phase,variant,flush=True)
        cmd=[str(ROOT/".venv-mlx/bin/python"),"scripts/measure_command.py","--output",str(run/f"{variant}_{phase}_resources.json"),"--log",str(run/f"{variant}_{phase}.log"),"--",*command]
        result=subprocess.run(cmd,cwd=ROOT);item.update(finished_at=now(),return_code=result.returncode)
        if result.returncode:
            manifest["status"]="failed";write_json(run/"run_manifest.json",manifest);raise SystemExit(result.returncode)
        write_json(run/"run_manifest.json",manifest)
    for variant in method["variants"]:
        stage("retrieval",variant,[str(ROOT/".venv/bin/python"),"scripts/run_soft_retrieval.py","--run-dir",str(run),"--variant",variant])
    subprocess.run([str(ROOT/".venv-mlx/bin/python"),"scripts/check_soft_inputs.py","--run-dir",str(run)],cwd=ROOT,check=True)
    server=health();qa=json.loads((run/"baseline_config.json").read_text())["qa"]
    assert server and server.get("ready"),"Start this project's local MLX server before QA"
    assert server["revision"]==qa["model_revision"] and {qa["agent_model"],qa["judge_model"]}=={server["model"]},"Served model must match the frozen baseline revision"
    write_json(run/"server_health_at_qa_start.json",server)
    for variant in ["full","fusion","no_person","no_group","no_scope"]:
        stage("qa",variant,[str(ROOT/".venv/bin/python"),"scripts/run_soft_qa.py","--run-dir",str(run),"--variant",variant])
    manifest.update(status="complete",finished_at=now());write_json(run/"run_manifest.json",manifest)
    print("All development conditions complete",flush=True)


if __name__=="__main__":main()
