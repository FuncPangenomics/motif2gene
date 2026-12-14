import os

import paramiko


REMOTE = "/home/tvemuri/Motif2Gene"
RUNS = [
    "YPETHANOL_meme_n1000_evt005",
    "YPACETATE_meme_n1000_evt005",
]


def main():
    pwd = os.environ["NCGR_SSH_PASSWORD"]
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
            f"cd {REMOTE} && {py} - <<'PY'\n"
            "from motif2gene.llm_literature import generate_literature_report_for_csv\n"
            f"run_path = '{run_path}'\n"
            f"run_name = '{run}'\n"
            "t1, p1 = generate_literature_report_for_csv(\n"
            "    run_path,\n"
            "    run_name=run_name + ' [TF] ',\n"
            "    csv_name='TF_Closest_Genes_Report.csv',\n"
            "    out_name='literature_report_tf.md',\n"
            ")\n"
            "t2, p2 = generate_literature_report_for_csv(\n"
            "    run_path,\n"
            "    run_name=run_name + ' [FIMO Q001] ',\n"
            "    csv_name='FIMO_Q001_Closest_Genes_Report.csv',\n"
            "    out_name='literature_report_fimo_q001.md',\n"
            ")\n"
            "print(p1)\n"
            "print(p2)\n"
            "PY"
        )
        print(f"=== {run} ===")
        _, o, e = c.exec_command(cmd, timeout=3600)
        out = o.read().decode()
        err = e.read().decode()
        print(out)
        if err.strip():
            print(err)

        check_cmd = (
            f"ls -lh {run_path}/literature_report_tf.md "
            f"{run_path}/literature_report_fimo_q001.md"
        )
        _, o2, e2 = c.exec_command(check_cmd, timeout=30)
        print(o2.read().decode())
        err2 = e2.read().decode()
        if err2.strip():
            print(err2)

    c.close()


if __name__ == "__main__":
    main()
