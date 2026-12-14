import os
import paramiko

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
PY = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
REMOTE = "/home/tvemuri/Motif2Gene"
cmd = f"""
export PATH=/home/jm/sw/miniconda3/envs/memesuite/bin:/home/tvemuri/.local/bin:/usr/bin:/bin
{PY} -c 'import numpy,pandas,streamlit; print("imports_ok", numpy.__version__)'
pgrep -af '[s]treamlit run app.py' || echo no_streamlit_process
ss -tln 2>/dev/null | grep ':8501' || echo port_8501_down
tail -30 {REMOTE}/data/streamlit.log 2>/dev/null || echo no_log
"""
_, o, e = c.exec_command(cmd, timeout=60)
print(o.read().decode())
err = e.read().decode()
if err:
    print(err)
c.close()
