import os
import sys
import paramiko

pwd = os.environ.get("NCGR_SSH_PASSWORD")
if not pwd:
    sys.exit("Set NCGR_SSH_PASSWORD")
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(
    "skylight.ncgr.org",
    42935,
    "tvemuri",
    password=pwd,
    timeout=60,
    allow_agent=False,
    look_for_keys=False,
)
cmd = (
    "fuser -k 8501/tcp 2>/dev/null || true; "
    "pkill -f 'memesuite/bin/python3 -m streamlit run' 2>/dev/null || true; "
    "sleep 2; "
    "pgrep -af 'memesuite/bin/python3 -m streamlit' || echo no_streamlit; "
    "ss -tln | grep 8501 || echo port_8501_free"
)
_, o, e = c.exec_command(cmd, timeout=30)
print(o.read().decode())
if e.read().decode().strip():
    print(e.read().decode())
c.close()
