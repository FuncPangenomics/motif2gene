import os
import paramiko


REMOTE = "/home/tvemuri/Motif2Gene"
OUT = f"{REMOTE}/data/output/YPETHANOL_meme_n1000_evt005"
LOG = f"{OUT}/meme_stderr.log"
CMD = (
    f"mkdir -p {OUT} && "
    f"/home/jm/meme/bin/meme {REMOTE}/data/input/regions/YPETHANOL_top200_FR.fa "
    f"-dna -mod zoops -nmotifs 1000 -evt 0.05 -minw 6 -maxw 20 -oc {OUT}/meme_output "
    f"2> {LOG}"
)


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

    _, o, e = c.exec_command(CMD, timeout=3600)
    stdout = o.read().decode()
    stderr = e.read().decode()
    code = o.channel.recv_exit_status()
    print(stdout)
    if stderr.strip():
        print(stderr)

    check_cmd = (
        f"test -f {OUT}/meme_output/meme.txt && echo meme_txt_ok || echo meme_txt_missing; "
        f"test -f {OUT}/meme_output/meme.xml && echo meme_xml_ok || echo meme_xml_missing; "
        f"grep -c '^MOTIF ' {OUT}/meme_output/meme.txt 2>/dev/null || true; "
        f"ls -lh {OUT}/meme_output/meme.txt {OUT}/meme_output/meme.xml 2>/dev/null || true"
    )
    _, o2, _ = c.exec_command(check_cmd, timeout=60)
    print(o2.read().decode())
    print(f"exit_code={code}")
    c.close()


if __name__ == "__main__":
    main()
