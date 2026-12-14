import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

screenshots_dir = r"c:\Users\sriha\OneDrive\Documents\DIS_SPRING\screenshots"

chrome_options = Options()
chrome_options.add_argument('--start-maximized')
service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=chrome_options)

print("Navigating to http://localhost:8501...")
driver.get("http://localhost:8501")
time.sleep(4)

def click_tab(tab_name):
    try:
        buttons = driver.find_elements(By.CSS_SELECTOR, "button, [role='tab']")
        for btn in buttons:
            if tab_name.lower() in btn.text.lower():
                btn.click()
                print(f"Clicked {tab_name} tab")
                return True
    except Exception as e:
        print(f"Error clicking {tab_name}: {e}")
    return False

print("Screenshot 1: Run Pipeline tab")
driver.execute_script("window.scrollTo(0, 0);")
time.sleep(1)
click_tab("Run Pipeline")
time.sleep(1)
driver.save_screenshot(f"{screenshots_dir}\\motif2gene_run_pipeline.png")
print("Saved: motif2gene_run_pipeline.png")

print("Screenshot 2: Results tab")
if click_tab("Results"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_results_tab.png")
    print("Saved: motif2gene_results_tab.png")

print("Screenshot 3: Explore tab")
if click_tab("Explore"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_explore_tab.png")
    print("Saved: motif2gene_explore_tab.png")

print("Screenshot 4: Compare tab")
if click_tab("Compare"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_compare_tab.png")
    print("Saved: motif2gene_compare_tab.png")

print("All screenshots captured!")
driver.quit()
