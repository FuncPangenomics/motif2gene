import os
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(
    "skylight.ncgr.org",
    port=42935,
    username="tvemuri",
    password=os.environ["NCGR_SSH_PASSWORD"],
    timeout=60,
    allow_agent=False,
    look_for_keys=False,
)
PY = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
cmds = [
    "export PATH=/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:/home/tvemuri/.local/bin:/usr/bin:/bin",
    "cd /home/tvemuri/Motif2Gene",
    "echo '--- CPU ---'; grep -m1 'model name' /proc/cpuinfo 2>/dev/null || true",
    f"echo '--- streamlit ---'; {PY} -m streamlit version 2>&1",
    f"echo '--- numpy (conda) ---'; {PY} -c 'import numpy; print(numpy.__version__, numpy.__file__)' 2>&1",
    f"echo '--- pandas (conda) ---'; {PY} -c 'import pandas; print(pandas.__version__)' 2>&1",
    f"echo '--- streamlit import ---'; {PY} -c 'import streamlit; print(streamlit.__file__)' 2>&1",
    f"echo '--- full UI imports ---'; {PY} -c 'import streamlit,pandas,plotly,networkx; print(\"imports_ok\")' 2>&1",
    f"echo '--- pipeline_core ---'; {PY} -c 'import motif2gene.pipeline_core; print(\"pipeline_core_ok\")' 2>&1",
    f"echo '--- no user site ---'; PYTHONNOUSERSITE=1 {PY} -c 'import numpy,pandas,streamlit; print(\"nousersite_ok\", numpy.__version__)' 2>&1",
    f"echo '--- conda list numpy ---'; /home/jm/sw/miniconda3/bin/conda list -n memesuite numpy pandas streamlit 2>&1 | head -20",
    "echo '--- port 8501 ---'; ss -tln 2>/dev/null | grep ':8501' || echo port_8501_not_listening",
]
_, o, e = c.exec_command(" && ".join(cmds), timeout=90)
print(o.read().decode())
print(e.read().decode())
c.close()
