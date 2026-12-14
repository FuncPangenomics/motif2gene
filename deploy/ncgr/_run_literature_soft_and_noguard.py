import os
import time

import paramiko


REMOTE = "/home/tvemuri/Motif2Gene"
RUNS = [
    "YPETHANOL_meme_n1000_evt005",
    "YPACETATE_meme_n1000_evt005",
]


def connect(password: str):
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


def main():
    pwd = os.environ["NCGR_SSH_PASSWORD"]
    groq_key = os.environ.get("GROQ_API_KEY", "")
    groq_model = os.environ.get("M2G_GROQ_MODEL", "llama-3.1-8b-instant")
    c = connect(pwd)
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
            f"export GROQ_API_KEY='{groq_key}' M2G_GROQ_MODEL='{groq_model}' && "
            f"{py} - <<'PY'\n"
            "from motif2gene.llm_literature import generate_literature_report_for_csv\n"
            "import time\n"
            f"run_path = '{run_path}'\n"
            f"run_name = '{run}'\n"
            "jobs = [\n"
            "  ('TF_Closest_Genes_Report.csv', 'literature_report_tf_guardrails_soft.md', True, False),\n"
            "  ('FIMO_Q001_Closest_Genes_Report.csv', 'literature_report_fimo_q001_guardrails_soft.md', True, False),\n"
            "  ('TF_Closest_Genes_Report.csv', 'literature_report_tf_no_guardrails.md', False, False),\n"
            "  ('FIMO_Q001_Closest_Genes_Report.csv', 'literature_report_fimo_q001_no_guardrails.md', False, False),\n"
            "]\n"
            "for csv_name, out_name, verify, hard_fail in jobs:\n"
            "    try:\n"
            "        generate_literature_report_for_csv(\n"
            "            run_path,\n"
            "            run_name=run_name + ' ' + out_name,\n"
            "            csv_name=csv_name,\n"
            "            out_name=out_name,\n"
            "            provider='groq',\n"
            "            max_tokens=900,\n"
            "            verify_citations=verify,\n"
            "            hard_fail=hard_fail,\n"
            "        )\n"
            "        print('ok', out_name)\n"
            "    except Exception as exc:\n"
            "        print('fail', out_name, str(exc))\n"
            "    time.sleep(8)\n"
            "PY"
        )
        print(f"=== {run} ===")
        _, o, e = c.exec_command(cmd, timeout=7200)
        print(o.read().decode())
        err = e.read().decode()
        if err.strip():
            print(err)
        chk = (
            f"ls -lh {run_path}/literature_report_*soft.md "
            f"{run_path}/literature_report_*no_guardrails.md "
            f"{run_path}/*citation_verification.md 2>/dev/null || true"
        )
        _, o2, _ = c.exec_command(chk, timeout=60)
        print(o2.read().decode())

    c.close()


if __name__ == "__main__":
    main()
