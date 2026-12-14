"""Stop the matched-null batch and print one failure log. Does not print secrets."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

HOST, PORT, USER = "skylight.ncgr.org", 42935, "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(__file__).resolve().parents[2]


def load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> None:
    load_dotenv()
    password = os.environ["NCGR_SSH_PASSWORD"]
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        HOST, PORT, USER, password=password, timeout=90,
        banner_timeout=90, auth_timeout=90, allow_agent=False, look_for_keys=False,
    )
    script = Path(__file__).resolve().parent / "run_batch_matched_null_n200_native.sh"
    remote_script = f"{REMOTE}/deploy/ncgr/run_batch_matched_null_n200_native.sh"
    sftp = client.open_sftp()
    sftp.put(str(script), remote_script)
    sftp.close()
    command = (
        f"sed -i 's/\\r$//' {remote_script} && chmod +x {remote_script} && "
        f"cd {REMOTE} && ONLY_FASTA=set0001_seed1.fa MAX_JOBS=1 {remote_script}; "
        f"echo EXIT:$?; "
        f"test -f {REMOTE}/data/matched_null_n200/output/set0001_seed1/TF_Closest_Genes_Report.csv && echo CSV_OK || echo CSV_MISSING; "
        f"grep -E 'tf_matches|motifs_discovered|aligned_regions|regions_with_overlap|total_input' {REMOTE}/data/matched_null_n200/output/set0001_seed1/run_summary.json || true; "
        f"echo '---- log tail ----'; tail -n 30 {REMOTE}/data/matched_null_n200/logs/set0001_seed1.log"
    )
    _, stdout, stderr = client.exec_command(command, timeout=1200)
    stdout.channel.recv_exit_status()
    print(stdout.read().decode())
    err = stderr.read().decode().strip()
    if err:
        print(err)
    client.close()


if __name__ == "__main__":
    main()
