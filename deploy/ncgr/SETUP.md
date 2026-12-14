# Motif2Gene on NCGR — setup index

| Audience | Document |
|----------|----------|
| **Users on the server** (how to run) | [`NCGR_RUN.md`](NCGR_RUN.md) |
| **Maintainers** (upload, staging, verify) | [`NCGR_DEPLOY.md`](NCGR_DEPLOY.md) |

Push the run guide to the server:

```powershell
$env:NCGR_SSH_PASSWORD = '...'
python deploy/ncgr/push_ncgr_playbook.py
```

Legacy Docker-on-NCGR notes remain in git history; **skylight** uses native `run_on_ncgr_native.sh` only.
