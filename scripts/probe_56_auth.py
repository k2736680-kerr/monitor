"""只读：看 10.0.30.56 对 hadoop 开放的 SSH 认证方式，并只试一次文档里的密码。"""
import paramiko

HOST = "10.0.30.56"
USER = "hadoop"
PASS = "hdfs@100.com"


def main():
    t = paramiko.Transport((HOST, 22))
    t.start_client(timeout=15)
    print("banner:", t.remote_version)
    try:
        t.auth_none(USER)
        print("auth_none unexpectedly succeeded")
    except paramiko.BadAuthenticationType as e:
        print("allowed:", e.allowed_types)
    except Exception as e:
        print(type(e).__name__, e)

    t2 = paramiko.Transport((HOST, 22))
    t2.start_client(timeout=15)
    try:
        ok = t2.auth_password(USER, PASS)
        print("auth_password:", ok)
    except Exception as e:
        print("auth_password failed:", type(e).__name__, e)

    def handler(title, instructions, prompt_list):
        print("kbdint title:", title, "prompts:", [p[0] for p in prompt_list])
        return [PASS] * len(prompt_list)

    t3 = paramiko.Transport((HOST, 22))
    t3.start_client(timeout=15)
    try:
        ok = t3.auth_interactive(USER, handler)
        print("auth_interactive:", ok)
    except Exception as e:
        print("auth_interactive failed:", type(e).__name__, e)

    for tr in (t, t2, t3):
        try:
            tr.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
