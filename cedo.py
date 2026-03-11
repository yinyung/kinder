import json
import time
from colorama import Fore, init
from curl_cffi import requests as curl_requests

init(autoreset=True)

# --- fungsi utilitas tambahan ---
def parse_nextjs_response(text: str):
    """
    Ambil payload JSON dari Next.js Flight response.
    Biasanya ada baris "1:[{...}]".
    """
    try:
        for line in text.splitlines():
            if line.startswith("1:"):
                payload = line[2:]
                return json.loads(payload)
        # fallback kalau ternyata langsung JSON
        if text.strip().startswith("{") or text.strip().startswith("["):
            return json.loads(text)
    except Exception as e:
        print(Fore.RED + f"[ERROR] parse_nextjs_response gagal: {e}")
    return {}


def start_spinner(msg: str):
    print(Fore.YELLOW + msg)

def stop_spinner_func():
    print(Fore.YELLOW + "[STOP SPINNER]")

def build_headers(token: str):
    return {
        "accept": "text/x-component",
        "content-type": "text/plain;charset=UTF-8",
        # next-action bisa berubah; jika perlu sniff ulang
        "next-action": "60fe9e80a0a50c0a6165ba2a706f957f3b8f640bac",
        "next-router-state-tree": "%5B%22%22%2C%7B%22children%22%3A%5B%22dashboard%22%2C%7B%22children%22%3A%5B%22__PAGE__%22%2C%7B%7D%2C%22%2Fdashboard%22%2C%22refresh%22%5D%7D%5D%7D%2Cnull%2Cnull%2Ctrue%5D",
        "referer": "https://cedomis.xyz/dashboard",
        "user-agent": "Mozilla/5.0",
        "cookie": token,
    }


# --- fungsi utama (ada di file sebelumnya) ---
def get_active_quest(token: str):
    url = "https://cedomis.xyz/dashboard"
    headers = build_headers(token)
    data = '["https://api.cedomis.xyz/api/v1/user/quest/get-active-quest",{"auth":true}]'
    try:
        res = curl_requests.post(url, headers=headers, data=data)
        res.raise_for_status()
        print(res.text)
        return parse_nextjs_response(res.text)
    except Exception as e:
        print(Fore.RED + f"[ERROR] Gagal parsing dashboard: {e}")
        if "res" in locals():
            print(Fore.YELLOW + "[DEBUG] Response text:", res.text[:500])
        return {}

def complete_task(task_id: str, token: str):
    url = "https://cedomis.xyz/dashboard"
    headers = build_headers(token)
    data = (
        f'["https://api.cedomis.xyz/api/v1/user/quest/concluded-quests?quest_id={task_id}",'
        '{"auth":true,"method":"POST"}]'
    )

    start_spinner(f"[TASK {task_id}]")
    try:
        res = curl_requests.post(url, headers=headers, data=data)
        res.raise_for_status()
        parse_nextjs_response(res.text)
        print(Fore.GREEN + f"[TASK COMPLETED] {task_id} -> Status {res.status_code}")
    except Exception as e:
        print(Fore.RED + f"[ERROR] Gagal parsing task {task_id}: {e}")
        if "res" in locals():
            print(Fore.YELLOW + "[DEBUG] Response text:", res.text[:500])
    finally:
        stop_spinner_func()


# ---------------------------
# Looping accounts dari file
# ---------------------------
def process_account(token: str, delay_between_tasks: float = 1.0):
    """
    Proses 1 akun: hanya quest dengan is_completed == False yang diproses.
    """
    print(Fore.CYAN + f"\n[ACCOUNT] Mulai memproses token: {token[:30]}...")

    quest_data = get_active_quest(token)
    if not quest_data:
        print(Fore.RED + "[ERROR] Tidak ada data quest yang bisa diproses untuk akun ini.")
        return

    # --- ambil data quests ---
    quests = []
    if isinstance(quest_data, list):
        # format umum: quest_data[0] info meta, quest_data[1][0]["data"]["quests"]
        try:
            quests = quest_data[0]["data"]["quests"]
        except Exception:
            try:
                quests = quest_data[1][0]["data"]["quests"]
            except Exception:
                pass
    elif isinstance(quest_data, dict):
        quests = quest_data.get("data", {}).get("quests", [])


    if not quests:
        print(Fore.YELLOW + "[INFO] Tidak ada quest aktif ditemukan untuk akun ini.")
        return

    # --- filter quest yang belum selesai ---
    quests_to_do = [q for q in quests if not q.get("is_completed", False)]

    if not quests_to_do:
        print(Fore.GREEN + "[INFO] Semua quest sudah completed untuk akun ini.")
        return

    # --- eksekusi quest yang masih pending ---
    for q in quests_to_do:
        qid = q.get("id")
        title = q.get("title")
        print(Fore.YELLOW + f"[QUEST] {title} ({qid})")
        complete_task(qid, token)
        time.sleep(delay_between_tasks)



def loop_accounts_from_file(path: str = "cedo.txt", delay_between_accounts: float = 2.0, delay_between_tasks: float = 1.0):
    """
    Baca file cedo.txt dan proses tiap token.
    - path: lokasi file (default ./cedo.txt)
    - delay_between_accounts: jeda antar akun (detik)
    - delay_between_tasks: jeda antar task di dalam 1 akun (dipass ke process_account)
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f.readlines()]
    except FileNotFoundError:
        print(Fore.RED + f"[ERROR] File tidak ditemukan: {path}")
        return

    tokens = [ln for ln in lines if ln and not ln.startswith("#")]  # skip kosong dan komentar

    if not tokens:
        print(Fore.YELLOW + "[INFO] Tidak ada token di file.")
        return

    print(Fore.GREEN + f"[INFO] Ditemukan {len(tokens)} token. Memulai pemrosesan...")

    for i, token_line in enumerate(tokens, start=1):
        # Jika file menyimpan hanya nilai token (tanpa "auth-token="), tambahkan:
        if not token_line.startswith("auth-token=") and "=" not in token_line:
            cookie_value = f"auth-token={token_line}"
        else:
            cookie_value = token_line

        print(Fore.MAGENTA + f"\n=== Akun {i}/{len(tokens)} ===")
        process_account(cookie_value, delay_between_tasks=delay_between_tasks)

        # jeda antar akun
        if i < len(tokens):
            print(Fore.BLUE + f"[INFO] Menunggu {delay_between_accounts} detik sebelum akun berikutnya...")
            time.sleep(delay_between_accounts)

    print(Fore.GREEN + "\n[SUKSES] Semua akun selesai diproses.")


if __name__ == "__main__":
    # contoh: gunakan file "cedo.txt" di folder yg sama
    loop_accounts_from_file(path="cedo.txt", delay_between_accounts=3.0, delay_between_tasks=1.0)
