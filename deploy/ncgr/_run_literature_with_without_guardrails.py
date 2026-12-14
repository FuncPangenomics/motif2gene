import os
import time

import paramiko


REMOTE = "/home/tvemuri/Motif2Gene"
RUNS = [
    "YPETHANOL_meme_n1000_evt005",
    "YPACETATE_meme_n1000_evt005",
]


def connect_with_retry(password: str, retries: int = 3):
    last_exc = None
    for _ in range(retries):
        try:
            c = paramiko.SSHClient()
            c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            c.connect(
                "skylight.ncgr.org",
                42935,
                "tvemuri",
                password=password,
                timeout=60,
                allow_agent=False,
                look_for_keys=False,
            )
            return c
        except Exception as exc:
            last_exc = exc
            time.sleep(2)
    raise last_exc


def main():
    pwd = os.environ["NCGR_SSH_PASSWORD"]
    groq_key = os.environ.get("GROQ_API_KEY", "")
    groq_model = os.environ.get("M2G_GROQ_MODEL", "llama-3.1-8b-instant")
    citation_hard_fail = os.environ.get("M2G_CITATION_HARD_FAIL", "true")
    c = connect_with_retry(pwd)

    s = c.open_sftp()
    s.put(
        r"c:/Users/sriha/OneDrive/Documents/DIS_SPRING/motif2gene/llm_literature.py",
        f"{REMOTE}/motif2gene/llm_literature.py",
    )
    s.close()

    py = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
    for run in RUNS:
        run_path = f"{REMOTE}/data/output/{run}"
        cmd = (
            f"cd {REMOTE} && "
            f"export GROQ_API_KEY='{groq_key}' M2G_GROQ_MODEL='{groq_model}' "
            f"M2G_CITATION_HARD_FAIL='{citation_hard_fail}' && "
            f"{py} - <<'PY'\n"
            "from motif2gene.llm_literature import generate_literature_report_for_csv\n"
            "import time\n"
            f"run_path = '{run_path}'\n"
            f"run_name = '{run}'\n"
            "# With guardrails\n"
            "generate_literature_report_for_csv(\n"
            "    run_path,\n"
            "    run_name=run_name + ' [TF with guardrails]',\n"
            "    csv_name='TF_Closest_Genes_Report.csv',\n"
            "    out_name='literature_report_tf_guardrails.md',\n"
            "    provider='groq',\n"
            "    max_tokens=1200,\n"
            "    verify_citations=True,\n"
            "    hard_fail=True,\n"
            ")\n"
            "time.sleep(8)\n"
            "generate_literature_report_for_csv(\n"
            "    run_path,\n"
            "    run_name=run_name + ' [FIMO Q001 with guardrails]',\n"
            "    csv_name='FIMO_Q001_Closest_Genes_Report.csv',\n"
            "    out_name='literature_report_fimo_q001_guardrails.md',\n"
            "    provider='groq',\n"
            "    max_tokens=1200,\n"
            "    verify_citations=True,\n"
            "    hard_fail=True,\n"
            ")\n"
            "time.sleep(8)\n"
            "# Without guardrails\n"
            "generate_literature_report_for_csv(\n"
            "    run_path,\n"
            "    run_name=run_name + ' [TF no guardrails]',\n"
            "    csv_name='TF_Closest_Genes_Report.csv',\n"
            "    out_name='literature_report_tf_no_guardrails.md',\n"
            "    provider='groq',\n"
            "    max_tokens=1200,\n"
            "    verify_citations=False,\n"
            "    hard_fail=False,\n"
            ")\n"
            "time.sleep(8)\n"
            "generate_literature_report_for_csv(\n"
            "    run_path,\n"
            "    run_name=run_name + ' [FIMO Q001 no guardrails]',\n"
            "    csv_name='FIMO_Q001_Closest_Genes_Report.csv',\n"
            "    out_name='literature_report_fimo_q001_no_guardrails.md',\n"
            "    provider='groq',\n"
            "    max_tokens=1200,\n"
            "    verify_citations=False,\n"
            "    hard_fail=False,\n"
            ")\n"
            "print('ok')\n"
            "PY"
        )
        print(f"=== {run} ===")
        _, o, e = c.exec_command(cmd, timeout=7200)
        out = o.read().decode()
        err = e.read().decode()
        print(out)
        if err.strip():
            print(err)
        chk = (
            f"ls -lh {run_path}/literature_report_*guardrails.md "
            f"{run_path}/*citation_verification.md 2>/dev/null || true"
        )
        _, o2, _ = c.exec_command(chk, timeout=60)
        print(o2.read().decode())

    c.close()


if __name__ == "__main__":
    main()
