"""Start demo CLI run on NCGR."""
import os
import sys
from datetime import datetime
import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
RUN = "YPETHANOL_demo_" + datetime.now().strftime("%Y%m%d_%H%M")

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

_, o, _ = c.exec_command(
    f"ls -1 {REMOTE}/data/output/ 2>/dev/null | tail -10; "
    f"pgrep -af run_pipeline.py || echo no_pipeline_running",
    timeout=30,
)
print("=== Existing outputs ===")
print(o.read().decode())

start = (
    f"cd {REMOTE} && chmod +x deploy/ncgr/run_on_ncgr_native.sh && "
    f"mkdir -p logs && "
    f"nohup ./deploy/ncgr/run_on_ncgr_native.sh {RUN} YPETHANOL_top200_FR.fa "
    f"> logs/{RUN}.log 2>&1 </dev/null & echo RUN={RUN}"
)
_, o, _ = c.exec_command(start, timeout=30)
print("=== Started ===")
print(o.read().decode())
c.close()
print(f"tail -f {REMOTE}/logs/{RUN}.log")
