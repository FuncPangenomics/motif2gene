import os
import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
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
# Short SSH session: start detached, then verify in same channel after sleep.
PY = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
# Keep SSH session open briefly after nohup so the child fully detaches.
cmd = (
    f"mkdir -p {REMOTE}/data {REMOTE}/data/output; "
    f"fuser -k 8501/tcp 2>/dev/null || true; "
    f"cd {REMOTE}; "
    f"export PIPELINE_OUTPUT={REMOTE}/data/output PIPELINE_DATA={REMOTE}/data; "
    f"export PATH=/home/jm/sw/miniconda3/envs/memesuite/bin:/home/tvemuri/.local/bin:/usr/bin:/bin; "
    f": > {REMOTE}/data/streamlit.log; "
    f"nohup {PY} -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1 --server.headless true "
    f">>{REMOTE}/data/streamlit.log 2>&1 </dev/null & "
    f"sleep 6; "
    f"pgrep -af '[s]treamlit run app.py' || echo no_process; "
    f"ss -tln | grep 8501 || echo port_down; "
    f"tail -25 {REMOTE}/data/streamlit.log"
)
_, o, e = c.exec_command(cmd, timeout=90)
out = o.read().decode()
err = e.read().decode()
code = o.channel.recv_exit_status()
print(out or "(no stdout)")
if err.strip():
    print("stderr:", err)
print("exit_code=", code)
c.close()
print("\nTunnel from laptop:")
print("ssh -p 42935 -L 8501:localhost:8501 tvemuri@skylight.ncgr.org")
print("Open http://localhost:8501")
