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
sftp = c.open_sftp()
for name in ("run_streamlit_ncgr.sh",):
    sftp.put(
        os.path.join(os.path.dirname(__file__), name),
        f"{REMOTE}/deploy/ncgr/{name}",
    )
sftp.close()

cmds = [
    f"ls -la {REMOTE}/deploy/ncgr/run_streamlit_ncgr.sh {REMOTE}/app.py",
    f"bash -x {REMOTE}/deploy/ncgr/run_streamlit_ncgr.sh 2>&1 | head -40",
]
for cmd in cmds:
    print("===", cmd[:80], "===")
    _, o, e = c.exec_command(cmd, timeout=90)
    print(o.read().decode())
    err = e.read().decode()
    if err:
        print("stderr:", err)
c.close()
