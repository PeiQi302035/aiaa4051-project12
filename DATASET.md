# Dataset access

**GroupMemBench (Benchmarking LLM Agent Memory in Multi-Party Conversations)** supplies the synthetic dialogue corpus and the typed evaluation questions. The benchmark authors release the dialogue and question files under CC BY 4.0.

- [Official benchmark repository and download instructions](https://github.com/UCSB-NLP-Chang/GroupMemBench)
- [Exact benchmark snapshot used for this project](https://github.com/UCSB-NLP-Chang/GroupMemBench/tree/461f00c3e8a1a4a3a2ed5814b729014502c4702f)
- [Conversation data on Hugging Face](https://huggingface.co/datasets/kimperyang/GroupMemBench)

The project uses Finance and Technology for the 128-question development split and 299-question held-out split. Healthcare supplies the separate 130-question transfer check. The frozen question IDs are in [split_ids.json](data/splits/split_ids.json) and [Healthcare selection_uids.json](results/healthcare_date_validation_20261121/selection_uids.json). The [data manifest](data/manifest.json) lists source paths and SHA-256 checksums.

From the archive root, run `bash scripts/fetch_upstream.sh` to get the pinned release under `vendor/GroupMemBench`. Then follow the setup in the [project README](README.md#run-the-tests). The upstream conversation files are in `data/final/` and the typed evaluation questions are in `questions/`, relative to the upstream checkout. The archive includes the split manifests and saved experimental records for inspection. The public benchmark itself is provided through the links above.
