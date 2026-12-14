import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

def setup_driver():
    chrome_options = Options()
    chrome_options.add_argument('--start-maximized')
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver

def click_tab(driver, tab_text):
    try:
        tabs = driver.find_elements(By.CSS_SELECTOR, "button, [role='tab']")
        for tab in tabs:
            if tab_text.lower() in tab.text.lower():
                tab.click()
                print(f"Clicked {tab_text} tab")
                return True
    except Exception as e:
        print(f"Could not click {tab_text}: {e}")
    return False

screenshots_dir = r"c:\Users\sriha\OneDrive\Documents\DIS_SPRING\screenshots"
driver = setup_driver()

print("Navigating to http://localhost:8501...")
driver.get("http://localhost:8501")
print("Waiting 4 seconds for app to load...")
time.sleep(4)

print("\n1. Run Pipeline tab")
click_tab(driver, "Run Pipeline")
time.sleep(1)
driver.execute_script("window.scrollTo(0, 0);")
time.sleep(1)
driver.save_screenshot(f"{screenshots_dir}\\motif2gene_run_pipeline.png")
print("Saved: motif2gene_run_pipeline.png")

print("\n2. Results tab")
if click_tab(driver, "Results"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_results_tab.png")
    print("Saved: motif2gene_results_tab.png")

print("\n3. Explore tab")
if click_tab(driver, "Explore"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_explore_tab.png")
    print("Saved: motif2gene_explore_tab.png")

print("\n4. Compare tab")
if click_tab(driver, "Compare"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_compare_tab.png")
    print("Saved: motif2gene_compare_tab.png")

print("\nAll screenshots captured successfully!")
driver.quit()
