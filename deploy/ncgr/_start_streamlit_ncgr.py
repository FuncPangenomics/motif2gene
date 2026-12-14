"""Upload NCGR Streamlit scripts, fix deps, start server, verify."""
import os
import sys
import time
import paramiko

HOST, PORT, USER = "skylight.ncgr.org", 42935, "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
HERE = os.path.dirname(os.path.abspath(__file__))
PY = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"


def main() -> int:
    pwd = os.environ.get("NCGR_SSH_PASSWORD")
    if not pwd:
        print("Set NCGR_SSH_PASSWORD in your environment first.", file=sys.stderr)
        return 1

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        HOST,
        port=PORT,
        username=USER,
        password=pwd,
        timeout=60,
        allow_agent=False,
        look_for_keys=False,
    )

    sftp = c.open_sftp()
    for name in ("fix_streamlit_deps_ncgr.sh", "run_streamlit_ncgr.sh"):
        sftp.put(os.path.join(HERE, name), f"{REMOTE}/deploy/ncgr/{name}")
    sftp.close()

    cmd = f"""
set -e
chmod +x {REMOTE}/deploy/ncgr/*.sh
bash {REMOTE}/deploy/ncgr/fix_streamlit_deps_ncgr.sh
pkill -f 'memesuite/bin/python3 -m streamlit run' 2>/dev/null || true
mkdir -p {REMOTE}/data
cd {REMOTE}
nohup bash deploy/ncgr/run_streamlit_ncgr.sh >>{REMOTE}/data/streamlit.log 2>&1 &
sleep 6
{PY} -c 'import numpy,pandas,streamlit,plotly,networkx; print("imports_ok")'
ss -tln 2>/dev/null | grep ':8501' || netstat -tln 2>/dev/null | grep ':8501' || echo port_not_listening
tail -25 {REMOTE}/data/streamlit.log 2>/dev/null || true
""".strip()
    print("=== Running on NCGR ===")
    _, stdout, stderr = c.exec_command(cmd, timeout=600)
    out = stdout.read().decode()
    err = stderr.read().decode()
    code = stdout.channel.recv_exit_status()
    print(out)
    if err.strip():
        print("--- stderr ---")
        print(err)
    print(f"exit_code={code}")
    c.close()

    if code == 0 and "imports_ok" in out and ":8501" in out:
        print("\n=== Next on your laptop ===")
        print(f"ssh -p {PORT} -L 8501:localhost:8501 {USER}@{HOST}")
        print("Then open http://localhost:8501")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
