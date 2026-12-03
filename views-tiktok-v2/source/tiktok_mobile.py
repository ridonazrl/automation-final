"""
tiktok_view_mobile.py — v2 FIX PAUSE
Perbaikan: tidak ada gesture saat nonton + deteksi & resume pause yang aman.
"""

import uiautomator2 as u2
import time
import random
import sys
import re

# ═══════════════════════════════════════════════════════
# KONFIGURASI
# ═══════════════════════════════════════════════════════

VIDEO_URL = ""
JUMLAH_SIKLUS = 5
PACKAGE = "com.ss.android.ugc.trill"

NONTON_UTAMA_AWAL = (3, 5)
NONTON_VIDEO_BERIKUT = (2, 3)
NONTON_UTAMA_AKHIR = (2, 3)
JEDA_ANTAR_SIKLUS = (1, 3)

SWIPE_STEPS_BAWAH = 12
SWIPE_STEPS_ATAS = 20

# Kandidat resource-id tombol play overlay saat pause.
# TIAP VERSI TIKTOK BEDA — cari punyamu (lihat cara di bawah script).
PAUSE_OVERLAY_IDS = [
    f"{PACKAGE}:id/iv_play",
    f"{PACKAGE}:id/play_icon",
    f"{PACKAGE}:id/pause_icon",
    f"{PACKAGE}:id/lc",
]

d = u2.connect()


# ─────────────────────────────────────────────
# UTIL
# ─────────────────────────────────────────────

def ukuran_layar():
    info = d.info
    return info["displayWidth"], info["displayHeight"]


def wake_screen():
    if not d.info.get("screenOn", True):
        d.screen_on()
        time.sleep(1)


def swipe_ke_atas():
    w, h = ukuran_layar()
    d.swipe(w * 0.5, h * 0.75, w * 0.5, h * 0.25, duration=0.3)


def swipe_ke_bawah():
    w, h = ukuran_layar()
    d.swipe(w * 0.5, h * 0.25, w * 0.5, h * 0.75, duration=0.3)


def buka_video(url):
    d.shell(f'am start -a android.intent.action.VIEW -d "{url}" {PACKAGE}')
    time.sleep(5)


def nonton(durasi):
    wake_screen()
    time.sleep(durasi)


def sedang_pause() -> bool:
    for rid in PAUSE_OVERLAY_IDS:
        if d(resourceId=rid).exists:
            return True
    return False


def resume_kalau_pause():
    if sedang_pause():
        print("  ⏸ Terdeteksi pause, mencoba resume…")
        for rid in PAUSE_OVERLAY_IDS:
            el = d(resourceId=rid)
            if el.exists:
                try:
                    el.click()
                    time.sleep(1)
                    print("  ▶ Resume berhasil")
                    return
                except Exception:
                    pass
        # fallback: tap tengah layar
        w, h = ukuran_layar()
        d.click(w * 0.5, h * 0.5)
        time.sleep(1)


# ─────────────────────────────────────────────
# SIKLUS
# ─────────────────────────────────────────────

def view_satu_siklus(nomor):
    print(f"\n=== Siklus #{nomor} ===")

    durasi1 = random.uniform(*NONTON_UTAMA_AWAL)
    print(f"  [1/3] Nonton utama: {durasi1:.0f} detik")
    nonton(durasi1)
    resume_kalau_pause()

    print(f"  [2/3] Swipe atas 1×…")
    swipe_ke_atas()
    time.sleep(random.uniform(2, 4))
    resume_kalau_pause()
    durasi2 = random.uniform(*NONTON_VIDEO_BERIKUT)
    print(f"        Nonton video berikutnya: {durasi2:.0f} detik")
    nonton(durasi2)
    resume_kalau_pause()

    print(f"  [3/3] Swipe bawah 1× → balik ke utama…")
    swipe_ke_bawah()
    time.sleep(random.uniform(2, 4))
    resume_kalau_pause()
    durasi3 = random.uniform(*NONTON_UTAMA_AKHIR)
    print(f"        Nonton utama lagi: {durasi3:.0f} detik")
    nonton(durasi3)
    resume_kalau_pause()

    print("  ✓ Siklus selesai")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────


# ─────────────────────────────────────────────
# DEEP LINK HELPER (dari Grok)
# ─────────────────────────────────────────────

def extract_video_id(url: str):
    """Ambil video ID dari URL TikTok."""
    patterns = [
        r'/video/(\d+)',
        r'video/(\d+)',
    ]
    for p in patterns:
        m = re.search(p, url)
        if m:
            return m.group(1)
    return None


def wait_for_video_loaded(d, timeout: int = 35) -> bool:
    """Tunggu sampai video player muncul (bukan blank hitam / beranda)."""
    start = time.time()
    while time.time() - start < timeout:
        # Cek indikator video sudah load
        if (d(className="android.widget.VideoView").exists or
            d(textContains="Like").exists or
            d(description="Like").exists or
            d(resourceId=f"{PACKAGE}:id/cover").exists):
            print("  [✓] Video terdeteksi sudah load.")
            return True

        # Kalau masih di beranda
        if d(text="For You").exists and d(text="Following").exists:
            print("  [..] Masih di beranda, tunggu...")

        time.sleep(1.5)

    print("  [!] Timeout menunggu video load.")
    return False



def tunggu_beranda_siap(d, timeout: int = 5) -> bool:
    """Tunggu sampai beranda TikTok benar-benar siap (bukan blank)."""
    start = time.time()
    while time.time() - start < timeout:
        # Cek tab "For You" dan "Following" (indikator beranda)
        if d(text="For You").exists and d(text="Following").exists:
            print("  [✓] Beranda siap (For You + Following terdeteksi).")
            return True
        # Cek video pertama di feed (VideoView + Like)
        if d(className="android.widget.VideoView").exists:
            print("  [✓] Video beranda terdeteksi.")
            return True
        time.sleep(1)
    print("  [!] Timeout menunggu beranda.")
    return False


def open_tiktok_video(d, video_url: str, max_wait: int = 35) -> bool:
    """Buka video TikTok spesifik secara lebih reliable."""
    video_id = extract_video_id(video_url)
    print(f"  [*] Video ID: {video_id}")

    # 1. Force stop dulu (paling penting)
    print("  [*] Force-stopping TikTok...")
    d.app_stop(PACKAGE)
    time.sleep(1.5)

    # 2. Coba beberapa deep link
    intents = []
    if video_id:
        intents.append(f'snssdk1233://aweme/detail/{video_id}')
        intents.append(f'snssdk1233://aweme/detail/{video_id}?refer=web&needlaunchlog=1')
    intents.append(video_url)

    success = False
    for intent_uri in intents:
        print(f"  [*] Trying intent: {intent_uri[:80]}...")
        try:
            cmd = f'am start -a android.intent.action.VIEW -d "{intent_uri}" -p {PACKAGE}'
            d.shell(cmd)
            time.sleep(3)

            if wait_for_video_loaded(d, timeout=max_wait):
                success = True
                break
        except Exception as e:
            print(f"  [!] Intent gagal: {e}")
            continue

    if not success:
        # Fallback terakhir
        print("  [!] Fallback: clear task + start ulang...")
        d.shell(f'am force-stop {PACKAGE}')
        time.sleep(1)
        d.shell(f'am start -a android.intent.action.VIEW -d "{video_url}" --activity-clear-task -p {PACKAGE}')
        success = wait_for_video_loaded(d, timeout=max_wait)

    return success


def main():
    global VIDEO_URL, JUMLAH_SIKLUS

    # --- CLI Arguments ---
    if len(sys.argv) > 1:
        VIDEO_URL = sys.argv[1]
    if len(sys.argv) > 2:
        try:
            JUMLAH_SIKLUS = int(sys.argv[2])
        except ValueError:
            print("[!] Jumlah siklus harus berupa angka. Menggunakan nilai default.")

    print("=" * 55)
    print("  Android UI Testing Script - TikTok (Asia)")
    print("=" * 55)
    print(f"Target     : {VIDEO_URL}")
    print(f"Siklus     : {JUMLAH_SIKLUS}")
    print(f"Package    : {PACKAGE}")
    print("=" * 55)

    sukses = 0
    gagal = 0

    try:
        print(f"[INIT] Device terhubung: {d.serial}")

        # 1. Buka aplikasi TikTok (app_start)
        print(f"[*] Membuka aplikasi ({PACKAGE})...")
        d.app_start(PACKAGE)
        print("[*] Menunggu beranda TikTok siap...")
        if not tunggu_beranda_siap(d, timeout=5):
            print("[!] Beranda tidak siap, lanjut saja...")

        # 2. Buka video target via am start
        print(f"[*] Membuka target: {VIDEO_URL}")
        d.shell(f'am start -a android.intent.action.VIEW -d "{VIDEO_URL}"')
        print("[*] Menunggu 3 detik agar video target load...")
        time.sleep(3)

        # 3. Langsung scroll (siklus akan handle swipe)
        print("[*] Video target siap, mulai siklus.\n")

        # 3. Loop siklus
        for i in range(1, JUMLAH_SIKLUS + 1):
            try:
                print(f"\n>>> Memulai siklus {i}/{JUMLAH_SIKLUS}")
                view_satu_siklus(i)
                sukses += 1

                if i < JUMLAH_SIKLUS:
                    jeda = random.uniform(*JEDA_ANTAR_SIKLUS)
                    print(f"[*] Jeda antar siklus: {jeda:.1f} detik...")
                    time.sleep(jeda)

            except Exception as e:
                gagal += 1
                print(f"[!] Error di siklus {i}: {e}")
                continue

    except KeyboardInterrupt:
        print("\n[!] Dihentikan oleh user (KeyboardInterrupt)")
    except Exception as e:
        print(f"[!] Error fatal: {e}")
    finally:
        try:
            print("[*] Menutup aplikasi...")
            d.app_stop(PACKAGE)
        except Exception:
            pass

        # Ringkasan
        print("\n" + "=" * 55)
        print("  RINGKASAN")
        print("=" * 55)
        print(f"Siklus sukses : {sukses}")
        print(f"Siklus gagal  : {gagal}")
        print(f"Total target  : {JUMLAH_SIKLUS}")
        print("=" * 55)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Fatal: {e}", file=sys.stderr)
        sys.exit(1)
