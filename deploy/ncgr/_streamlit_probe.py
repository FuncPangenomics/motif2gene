import os
import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
PY = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(
    "skylight.ncgr.org",
    42935,
    "tvemuri",
    password=os.environ["NCGR_SSH_PASSWORD"],
    timeout=60,
    allow_agent=False,
    look_for_keys=False,
)
cmd = f"""
which setsid nohup
cd {REMOTE}
export PIPELINE_OUTPUT={REMOTE}/data/output PIPELINE_DATA={REMOTE}/data
export PATH=/home/jm/sw/miniconda3/envs/memesuite/bin:/home/tvemuri/.local/bin:/usr/bin:/bin
echo probe_start > {REMOTE}/data/streamlit.log
timeout 12 {PY} -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1 --server.headless true >>{REMOTE}/data/streamlit.log 2>&1 || true
echo probe_done >> {REMOTE}/data/streamlit.log
wc -l {REMOTE}/data/streamlit.log
tail -30 {REMOTE}/data/streamlit.log
"""
_, o, e = c.exec_command(cmd, timeout=60)
print(o.read().decode())
if e.read().decode().strip():
    print("stderr:", e.read())
c.close()
