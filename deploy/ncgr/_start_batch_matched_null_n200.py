"""Upload the 200 matched-null FASTAs and start the NCGR batch in its own folder."""
from __future__ import annotations

import os
import tarfile
from pathlib import Path

import paramiko

HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
REMOTE_DIR = f"{REMOTE}/data/matched_null_n200"
ROOT = Path(__file__).resolve().parents[2]
LOCAL_DIR = ROOT / "matched_null_windows" / "n200_sets"
SCRIPT = Path(__file__).resolve().parent / "run_batch_matched_null_n200_native.sh"
REMOTE_SCRIPT = f"{REMOTE}/deploy/ncgr/run_batch_matched_null_n200_native.sh"
BATCH_LOG = f"{REMOTE_DIR}/batch.log"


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

    fastas = sorted(LOCAL_DIR.glob("set*.fa"))
    if len(fastas) != 200:
        raise SystemExit(f"expected 200 FASTAs in {LOCAL_DIR}, found {len(fastas)}")

    archive = LOCAL_DIR / "_upload_n200.tgz"
    with tarfile.open(archive, "w:gz") as tar:
        for fasta in fastas:
            tar.add(fasta, arcname=fasta.name)
    print(f"archive {archive.name} {archive.stat().st_size} bytes")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        HOST,
        PORT,
        USER,
        password=password,
        timeout=90,
        banner_timeout=90,
        auth_timeout=90,
        allow_agent=False,
        look_for_keys=False,
    )

    def run(command: str, timeout: int = 120) -> str:
        _, stdout, stderr = client.exec_command(command, timeout=timeout)
        stdout.channel.settimeout(timeout)
        try:
            stdout.channel.recv_exit_status()
            text = stdout.read().decode() + stderr.read().decode()
        except (TimeoutError, OSError) as exc:
            text = f"(command still running or channel closed: {exc})"
        print(text)
        return text

    probe = run(
        "nproc; uptime; df -h /home/tvemuri | tail -1; "
        "test -f /home/jm/meme/bin/meme && echo MEME_OK; "
        "test -f /home/jm/meme/motif_databases/JASPAR/JASPAR2020_CORE_fungi_redundant.meme && echo JASPAR_OK; "
        "test -f /home/tvemuri/Motif2Gene/data/references/Yeast/meta.json && echo META_OK; "
        "pgrep -af 'run_batch_matched_null_n200|meme ' | head -20 || true"
    )
    if args.status or "run_batch_matched_null_n200_native.sh" in probe:
        run(
            f"echo '---- running ----'; pgrep -af run_batch_matched_null_n200 || echo NOT_FOUND; "
            f"echo '---- meme ----'; pgrep -af '/home/jm/meme/bin/meme' || echo NO_MEME; "
            f"echo '---- outputs ----'; "
            f"find {REMOTE_DIR}/output -name run_summary.json 2>/dev/null | wc -l; "
            f"echo '---- batch log ----'; tail -n 40 {BATCH_LOG} 2>/dev/null || echo NO_LOG"
        )
        if args.status or "run_batch_matched_null_n200_native.sh" in probe:
            print("Not starting a second copy.")
            client.close()
            archive.unlink(missing_ok=True)
            return

    run(f"mkdir -p {REMOTE_DIR}/input {REMOTE_DIR}/output {REMOTE_DIR}/logs {REMOTE}/deploy/ncgr")
    sftp = client.open_sftp()
    print("uploading archive")
    sftp.put(str(archive), f"{REMOTE_DIR}/input_n200.tgz")
    print("uploading batch script")
    sftp.put(str(SCRIPT), REMOTE_SCRIPT)
    sftp.close()
    archive.unlink(missing_ok=True)

    run(
        f"tar -xzf {REMOTE_DIR}/input_n200.tgz -C {REMOTE_DIR}/input && "
        f"rm -f {REMOTE_DIR}/input_n200.tgz && "
        f"find {REMOTE_DIR}/input -name 'set*.fa' | wc -l && "
        f"sed -i 's/\\r$//' {REMOTE_SCRIPT} && chmod +x {REMOTE_SCRIPT}"
    )

    launch = (
        f"cd {REMOTE} && "
        f"setsid env MAX_JOBS=2 {REMOTE_SCRIPT} > {BATCH_LOG} 2>&1 < /dev/null & "
        f"echo STARTED_PID=$!; exit 0"
    )
    run(launch, timeout=30)
    run(
        f"sleep 3; pgrep -af run_batch_matched_null_n200_native || echo NOT_FOUND; "
        f"echo '---- batch log ----'; tail -n 30 {BATCH_LOG} || true"
    )
    client.close()
    print(f"remote folder: {REMOTE_DIR}")
    print(f"monitor: {BATCH_LOG}")


if __name__ == "__main__":
    main()
