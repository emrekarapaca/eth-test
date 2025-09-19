import time
import subprocess
import os
import sys 
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

TREN_WIFI_SSID = "YHT11-Vagon4"
CAPTIVE_PORTAL_URL = "http://192.168.1.150/hotspotlogin/yhtlogin11.aspx"
SCREENSHOT_PATH = os.path.join(os.path.expanduser("~"), "tren_test_screenshots")
MAX_DURATION = 200

if len(sys.argv) >= 3:
    print("PNR ve Koltuk numarasi komut satiri argumanlarindan okunuyor.")
    PNR_NO = sys.argv[1].strip().upper()
    KOLTUK_NO = sys.argv[2].strip().upper()
else:
    print("PNR ve Koltuk numarasi kullanicidan isteniyor.")
    PNR_NO = input("Lutfen PNR numarasini girin: ").strip().upper()
    KOLTUK_NO = input("Lutfen Koltuk numarasini girin (Orn: 1A): ").strip().upper()

def run_command(command):
    print(f"Executing command: {command}")
    result = subprocess.run(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print("Hata:", result.stderr.strip())
    if result.returncode != 0:
        print(f"Komut '{command}' basarisiz oldu, donus kodu: {result.returncode}")
    return result

def inject_clock_overlay(driver, ssid):
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    text = f"Wi-Fi: {ssid} | Saat: {current_time}"
    js_code = f"""
    var overlay = document.getElementById('gemini-clock-overlay');
    if (overlay) {{
        overlay.textContent = "{text}";
    }} else {{
        var clockDiv = document.createElement('div');
        clockDiv.id = 'gemini-clock-overlay';
        clockDiv.textContent = "{text}";
        clockDiv.style.position = 'fixed';
        clockDiv.style.top = '10px';
        clockDiv.style.right = '10px';
        clockDiv.style.padding = '10px 15px';
        clockDiv.style.backgroundColor = 'rgba(0, 0, 0, 0.7)';
        clockDiv.style.color = 'white';
        clockDiv.style.fontSize = '16px';
        clockDiv.style.borderRadius = '5px';
        clockDiv.style.zIndex = '9999';
        document.body.appendChild(clockDiv);
    }}
    """
    try:
        driver.execute_script(js_code)
    except Exception as e:
        print(f"Overlay eklenirken bir hata olustu: {e}")

def check_timeout(start_time):
    if time.time() - start_time > MAX_DURATION:
        print(f"\nSURE LIMITI ({MAX_DURATION} saniye) ASILDI! GUVENLI CIKIS YAPILIYOR...")
        print("\n--- TEMIZLIK VE GERI DONUS ADIMLARI BASLATILIYOR ---")
        print("Ethernet baglantisi yeniden kuruluyor...")
        run_command("sudo nmcli device connect eth0")
        time.sleep(2)
        print("Wi-Fi baglantisi kesiliyor...")
        run_command("sudo nmcli device disconnect wlan0")
        print(f"'{TREN_WIFI_SSID}' Wi-Fi profili siliniyor...")
        run_command(f'sudo nmcli connection delete id "{TREN_WIFI_SSID}"')
        print("Temizlik tamamlandi. Test sona erdi.")
        exit(1)

def connect_wifi(ssid, start_time, timeout=60):
    print(f"{ssid} agina baglaniliyor...")
    result = run_command(f'sudo nmcli device wifi connect "{ssid}"')
    if result.returncode != 0 and "buyuk olasilikla zaten eklenmis" not in result.stderr:
        print("Wi-Fi agina baglanma komutu basarisiz oldu.")
        return False

    print("Wi-Fi baglantisi kontrol ediliyor...")
    connection_start_time = time.time()
    while time.time() - connection_start_time < timeout:
        check_timeout(start_time)
        result_status = run_command("nmcli -t -f active,ssid dev wifi | egrep '^yes' | cut -d: -f2")
        if result_status.stdout.strip() == ssid:
            print(f"Wi-Fi agina ({ssid}) basariyla baglandi.")
            return True
        time.sleep(1)

    print("Wi-Fi baglantisi zaman asimina ugradı.")
    return False

def login_to_captive_portal(pnr, koltuk, driver):
    try:
        print(f"Belirtilen captive portal sayfasina gidiliyor: {CAPTIVE_PORTAL_URL}")
        driver.get(CAPTIVE_PORTAL_URL)

        for attempt in range(3):
            print(f"\nGiris denemesi: {attempt + 1}")
            try:
                try:
                    print("Baslangic popup'indaki 'Devam' butonu araniyor...")
                    devam_button = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.ID, "AcceptButton"))
                    )
                    devam_button.click()
                    print("'Devam' butonuna tiklandi.")
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.ID, "txtUsername"))
                    )
                except TimeoutException:
                    print("'Devam' butonu bulunamadi veya gerekli degil, devam ediliyor.")

                print("Giris formu yukleniyor...")
                pnr_input = WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.ID, "txtUsername"))
                )
                koltuk_input = WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.ID, "txtSeatNumber"))
                )
                pnr_input.clear()
                koltuk_input.clear()
                pnr_input.send_keys(pnr)
                koltuk_input.send_keys(koltuk)

                inject_clock_overlay(driver, TREN_WIFI_SSID)
                screenshot_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + f"_form_deneme_{attempt + 1}.png"
                full_path = os.path.join(SCREENSHOT_PATH, screenshot_name)
                driver.save_screenshot(full_path)
                print(f"Giris formu ekran goruntusu alindi: {full_path}")

                login_button = driver.find_element(By.ID, "btnSignIn")
                login_button.click()
                print("Giris butonuna tiklandi. Yonlendirme bekleniyor...")

                try:
                    WebDriverWait(driver, 20).until(
                        EC.invisibility_of_element_located((By.ID, "txtUsername"))
                    )
                    print(f"Giris formu kayboldu. Captive portal girisi basarili! (Deneme {attempt + 1})")
                    inject_clock_overlay(driver, TREN_WIFI_SSID)
                    screenshot_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_captive_portal_success.png"
                    full_path = os.path.join(SCREENSHOT_PATH, screenshot_name)
                    driver.save_screenshot(full_path)
                    print(f"Basari ekran goruntusu alindi: {full_path}")
                    return True
                except TimeoutException:
                    print(f"Giris formu 20 saniye sonunda kaybolmadi. Yeniden denenecek... (Deneme {attempt + 1})")
                    continue
            
            except Exception as e:
                print(f"Giris sirasinda hata olustu (deneme {attempt + 1}): {e}")
                continue

        print("3 denemede de captive portal girisi basarisiz oldu.")
        inject_clock_overlay(driver, TREN_WIFI_SSID)
        screenshot_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_login_failed.png"
        full_path = os.path.join(SCREENSHOT_PATH, screenshot_name)
        driver.save_screenshot(full_path)
        print(f"Hata ekran goruntusu alindi: {full_path}")
        return False

    except Exception as e:
        print(f"Captive portal testi sirasinda genel hata olustu: {e}")
        try:
            inject_clock_overlay(driver, TREN_WIFI_SSID)
            screenshot_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_error.png"
            full_path = os.path.join(SCREENSHOT_PATH, screenshot_name)
            driver.save_screenshot(full_path)
            print(f"Hata aninda ekran goruntusu alindi: {full_path}")
        except Exception as se:
            print(f"Hata aninda ekran goruntusu alinamadi: {se}")
        return False

def verify_internet_connection(driver):
    try:
        print("Internet baglantisi dogrulamak icin websiteye gidiliyor...")
        driver.get("https://www.google.com/")
        WebDriverWait(driver, 30).until(EC.presence_of_element_located((By.TAG_NAME, "body")))

        inject_clock_overlay(driver, TREN_WIFI_SSID)
        screenshot_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_internet_success.png"
        full_path = os.path.join(SCREENSHOT_PATH, screenshot_name)
        driver.save_screenshot(full_path)
        print(f"Internet baglantisi dogrulandi. Ekran goruntusu alindi: {full_path}")
        return True
    except Exception as e:
        print(f"Web sitesi dogrulama testi sirasinda hata olustu: {e}")
        inject_clock_overlay(driver, TREN_WIFI_SSID)
        screenshot_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_internet_error.png"
        full_path = os.path.join(SCREENSHOT_PATH, screenshot_name)
        driver.save_screenshot(full_path)
        print(f"Hata aninda ekran goruntusu alindi: {full_path}")
        return False

def main():
    start_time = time.time()
    print("--- TREN WIFI TEST SCRIPTI BASLATILDI ---")
    print(f"Kullanilacak PNR: {PNR_NO}, Koltuk: {KOLTUK_NO}")
    run_command(f"mkdir -p {SCREENSHOT_PATH}")
    check_timeout(start_time)

    if not connect_wifi(TREN_WIFI_SSID, start_time):
        print("Wi-Fi baglantisi kurulamadı. Script sonlandiriliyor.")
        return

    print("Captive portal testi icin Ethernet baglantisi gecici olarak kesiliyor...")
    run_command("sudo nmcli device disconnect eth0")
    time.sleep(3)

    driver = None
    is_verification_successful = False
    
    try:
        options = webdriver.ChromeOptions()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--ignore-certificate-errors')
        options.add_argument('--allow-insecure-localhost')
        options.add_argument(
            "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
        )
        
        try:
            from selenium.webdriver.chrome.service import Service as ChromeService
            from webdriver_manager.chrome import ChromeDriverManager
            service = ChromeService(ChromeDriverManager().install())
        except ImportError:
            print("webdriver-manager yuklu degil. Sabit yol '/usr/bin/chromedriver' kullaniliyor.")
            service = Service("/usr/bin/chromedriver")

        driver = webdriver.Chrome(service=service, options=options)
        driver.set_window_size(1280, 800)
        driver.set_page_load_timeout(60)

        is_login_successful = login_to_captive_portal(PNR_NO, KOLTUK_NO, driver)

        if is_login_successful:
            is_verification_successful = verify_internet_connection(driver)

    except Exception as e:
        print(f"Test sirasinda beklenmedik bir hata olustu: {e}")
        is_verification_successful = False

    finally:
        print("\n--- TEMIZLIK VE GERI DONUS ADIMLARI BASLATILIYOR ---")
        if driver:
            try:
                driver.quit()
            except WebDriverException as e:
                print(f"Web surucusu kapatilirken hata olustu: {e}")

        print("Ethernet baglantisi yeniden kuruluyor...")
        run_command("sudo nmcli device connect eth0")
        time.sleep(2)

        print("Wi-Fi baglantisi kesiliyor...")
        run_command("sudo nmcli device disconnect wlan0")
        
        print(f"'{TREN_WIFI_SSID}' Wi-Fi profili siliniyor...")
        run_command(f'sudo nmcli connection delete id "{TREN_WIFI_SSID}"')

    if is_verification_successful:
        print("\nTest basariyla tamamlandi.")
    else:
        print("\nTest basarisiz oldu veya bir hatayla karsilasildi.")

    print("Temizlik tamamlandi. Test sona erdi.")

if __name__ == "__main__":
    main()
