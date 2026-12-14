import os
import paramiko

HOST, PORT, USER = "skylight.ncgr.org", 42935, "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
LOCAL_FIX = os.path.join(os.path.dirname(__file__), "fix_streamlit_deps_ncgr.sh")

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(
    HOST,
    port=PORT,
    username=USER,
    password=os.environ["NCGR_SSH_PASSWORD"],
    timeout=60,
    allow_agent=False,
    look_for_keys=False,
)
sftp = c.open_sftp()
sftp.put(LOCAL_FIX, f"{REMOTE}/deploy/ncgr/fix_streamlit_deps_ncgr.sh")
sftp.close()
_, o, e = c.exec_command(
    f"chmod +x {REMOTE}/deploy/ncgr/fix_streamlit_deps_ncgr.sh && bash {REMOTE}/deploy/ncgr/fix_streamlit_deps_ncgr.sh",
    timeout=300,
)
print(o.read().decode())
err = e.read().decode()
if err:
    print(err)
print("exit", _.recv_exit_status())
c.close()
