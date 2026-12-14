# Active Gen II Admin on loopback

Internal pilot for a separately migrated Saved Run. Use only a trusted working copy.
The ordinary server, the ordinary inspection API and Viewer stay separate.
Start from the repository root with the locked Python environment, Node 22 and a clean checkout.

```sh
npm --prefix web ci --ignore-scripts
VITE_API_BASE_URL='' npm --prefix web run build
PYTHONPATH=src:. SQUASH_GEN2_READ_V2=1 python -m beta_engine.experiment_gen2.internal serve "$DB" --run "$RUN" --branch "$BRANCH" --port 8012 --web
```

Open the printed address in the local browser. Only the exact Run, Branch and active query
select the pilot. The dedicated loopback process serves the built client and API together.
No forwarding proxy or remote debugger is needed. The ordinary Admin screens outside this
pilot still require the stock application and its own database. Use the regular API-only
launch without `--web` for existing nonbrowser clients.

A status label distinguishes the active window from complete Edition evidence. Neither
performs full replay. After a failed command inspect Saved and Working Draft before retrying.
A stopped read can drain on the server. Serial mode requires waiting for verification.
Manual Save creates a new revision. After restoring to a new file stop the original server
and start a new process on the restored copy.
