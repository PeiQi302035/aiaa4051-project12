# Project 12 onsite materials

- [Offline HTML](demo/index.html) · [Nine-page backup PDF](demo/DEFENSE_BACKUP.pdf)
- [Three-person English script](OFFLINE_DEFENSE_SCRIPT.md) · [Running order](DEFENSE_ROUTE.md) · [Poster speaker notes](POSTER_SPEAKER_NOTES.md)

Open the downloaded HTML in a browser. Press **P** for presentation mode and use the arrow keys. Rehearse the named speaker order and jump directly from Cases to Conclusion. Dev Replay is reserved for Q&A.

## Rebuild and check

From the repository root, use the saved outputs to rebuild the HTML and run the offline browser check:

```bash
.venv/bin/python -B reports/defense_20261120/build_demo.py
node reports/defense_20261120/verify_demo.cjs
```

The check uses Chrome and Playwright. Set `P12_PLAYWRIGHT` to the installed Playwright package and `P12_CHROME` to the Chrome executable if necessary. The check opens the HTML and backup PDF in an offline browser context. Pass `--pdf` to rebuild the backup.

[Paired results and evidence](../reports/README.md) · [Reproduction guide](../docs/REPRODUCTION.md)
