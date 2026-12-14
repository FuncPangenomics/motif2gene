import os
import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
pwd = os.environ["NCGR_SSH_PASSWORD"]
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("skylight.ncgr.org", 42935, "tvemuri", password=pwd, timeout=60, allow_agent=False, look_for_keys=False)
cmd = (
    f"pgrep -af run_pipeline || echo no_pipeline; "
    f"ls -lt {REMOTE}/logs/*.log 2>/dev/null | head -3; "
    f"tail -15 {REMOTE}/logs/demo_live.log 2>/dev/null || "
    f"tail -15 {REMOTE}/logs/YPETHANOL_demo_*.log 2>/dev/null | tail -15; "
    f"ls -d {REMOTE}/data/output/YPETHANOL_demo_* 2>/dev/null; "
    f"test -f {REMOTE}/data/output/YPETHANOL_top200_FR_ncgr_native/run_summary.json && "
    f"cat {REMOTE}/data/output/YPETHANOL_top200_FR_ncgr_native/run_summary.json"
)
_, o, _ = c.exec_command(cmd, timeout=120)
print(o.read().decode())
c.close()
