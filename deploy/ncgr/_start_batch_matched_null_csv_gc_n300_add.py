"""Upload sets 201-500 and queue the NCGR batch after the first 200 finishes."""
from __future__ import annotations

import os
import tarfile
from pathlib import Path

import paramiko

HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
REMOTE_DIR = f"{REMOTE}/data/matched_null_csv_gc_n300_add"
ROOT = Path(__file__).resolve().parents[2]
LOCAL_DIR = ROOT / "matched_null_windows" / "csv_gc_n1000"
SCRIPT = Path(__file__).resolve().parent / "run_batch_matched_null_csv_gc_n300_add_native.sh"
REMOTE_SCRIPT = f"{REMOTE}/deploy/ncgr/run_batch_matched_null_csv_gc_n300_add_native.sh"
BATCH_LOG = f"{REMOTE_DIR}/batch.log"
WAIT_LOG = f"{REMOTE_DIR}/wait_then_start.log"
EXPECTED = 300
START, END = 201, 500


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
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    password = os.environ.get("NCGR_SSH_PASSWORD")
    if not password:
        raise SystemExit("Set NCGR_SSH_PASSWORD in the environment before running.")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        HOST, PORT, USER, password=password, timeout=90,
        banner_timeout=90, auth_timeout=90, allow_agent=False, look_for_keys=False,
    )

    def run(command: str, timeout: int = 180) -> str:
        _, stdout, stderr = client.exec_command(command, timeout=timeout)
        stdout.channel.settimeout(timeout)
        try:
            stdout.channel.recv_exit_status()
            text = stdout.read().decode() + stderr.read().decode()
        except (TimeoutError, OSError) as exc:
            text = f"(command still running or channel closed: {exc})"
        print(text)
        return text

    if args.status:
        run(
            f"echo '---- waiter/batch ----'; "
            f"pgrep -af 'wait_then_start_csv_gc_n300|run_batch_matched_null_csv_gc_n300_add' || echo NOT_FOUND; "
            f"echo '---- n200 outputs ----'; "
            f"find {REMOTE}/data/matched_null_csv_gc_n200/output -name run_summary.json 2>/dev/null | wc -l; "
            f"echo '---- n300 outputs ----'; "
            f"find {REMOTE_DIR}/output -name run_summary.json 2>/dev/null | wc -l; "
            f"echo '---- wait log ----'; tail -n 20 {WAIT_LOG} 2>/dev/null || echo NO_WAIT_LOG; "
            f"echo '---- batch log ----'; tail -n 20 {BATCH_LOG} 2>/dev/null || echo NO_BATCH_LOG"
        )
        client.close()
        return

    fastas = [
        LOCAL_DIR / f"set{index:04d}_seed{index}.fa"
        for index in range(START, END + 1)
    ]
    missing = [str(path) for path in fastas if not path.is_file()]
    if missing:
        raise SystemExit(f"missing {len(missing)} FASTAs, e.g. {missing[0]}")
    if len(fastas) != EXPECTED:
        raise SystemExit(f"expected {EXPECTED} FASTAs")

    archive = LOCAL_DIR / "_upload_csv_gc_n300_add.tgz"
    with tarfile.open(archive, "w:gz") as tar:
        for fasta in fastas:
            tar.add(fasta, arcname=fasta.name)
    print(f"archive {archive.name} {archive.stat().st_size} bytes")

    probe = run(
        "ps -eo args | grep -E '[w]ait_then_start_csv_gc_n300|[r]un_batch_matched_null_csv_gc_n300_add_native' || true"
    )
    if "run_batch_matched_null_csv_gc_n300_add_native.sh" in probe or "wait_then_start_csv_gc_n300.sh" in probe:
        print("Add-on batch or waiter already running. Not starting a second copy.")
        client.close()
        archive.unlink(missing_ok=True)
        return

    run(f"mkdir -p {REMOTE_DIR}/input {REMOTE_DIR}/output {REMOTE_DIR}/logs {REMOTE}/deploy/ncgr")
    sftp = client.open_sftp()
    print("uploading archive")
    sftp.put(str(archive), f"{REMOTE_DIR}/input_n300_add.tgz")
    print("uploading batch script")
    sftp.put(str(SCRIPT), REMOTE_SCRIPT)
    sftp.close()
    archive.unlink(missing_ok=True)

    run(
        f"tar -xzf {REMOTE_DIR}/input_n300_add.tgz -C {REMOTE_DIR}/input && "
        f"rm -f {REMOTE_DIR}/input_n300_add.tgz && "
        f"find {REMOTE_DIR}/input -name 'set*.fa' | wc -l && "
        f"sed -i 's/\\r$//' {REMOTE_SCRIPT} && chmod +x {REMOTE_SCRIPT}"
    )

    # Wait for the first 200 batch to finish so both do not share the 2-CPU node.
    waiter = f"{REMOTE_DIR}/wait_then_start_csv_gc_n300.sh"
    waiter_body = f"""#!/usr/bin/env bash
set -u
echo "waiter start $(date -Is)" 
while pgrep -f run_batch_matched_null_csv_gc_n200_native >/dev/null 2>&1; do
  done=$(find {REMOTE}/data/matched_null_csv_gc_n200/output -name run_summary.json 2>/dev/null | wc -l)
  echo "$(date -Is) waiting for n200 batch; completed=$done/200"
  sleep 60
done
done=$(find {REMOTE}/data/matched_null_csv_gc_n200/output -name run_summary.json 2>/dev/null | wc -l)
echo "$(date -Is) n200 batch gone; completed=$done/200; starting n300_add"
cd {REMOTE}
setsid env MAX_JOBS=2 {REMOTE_SCRIPT} > {BATCH_LOG} 2>&1 < /dev/null &
echo STARTED_PID=$!
echo "waiter end $(date -Is)"
"""
    sftp = client.open_sftp()
    with sftp.file(waiter, "w") as handle:
        handle.write(waiter_body.replace("\r\n", "\n"))
    sftp.close()

    run(
        f"sed -i 's/\\r$//' {waiter} && chmod +x {waiter} && "
        f"cd {REMOTE} && setsid {waiter} > {WAIT_LOG} 2>&1 < /dev/null & "
        f"echo WAITER_PID=$!; exit 0"
    )
    run(
        f"sleep 2; pgrep -af wait_then_start_csv_gc_n300 || echo WAITER_NOT_FOUND; "
        f"echo '---- wait log ----'; tail -n 15 {WAIT_LOG} || true; "
        f"echo '---- n200 progress ----'; "
        f"find {REMOTE}/data/matched_null_csv_gc_n200/output -name run_summary.json 2>/dev/null | wc -l"
    )
    client.close()
    print(f"remote folder: {REMOTE_DIR}")
    print(f"waiter log: {WAIT_LOG}")
    print(f"batch log (after n200 ends): {BATCH_LOG}")


if __name__ == "__main__":
    main()
