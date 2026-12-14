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

def wait_for_streamlit(driver, timeout=30):
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='stAppViewContainer']"))
        )
        time.sleep(3)
        return True
    except:
        return False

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
driver.get("http://localhost:8501")
wait_for_streamlit(driver)

print("Screenshot 1: Run Pipeline")
driver.execute_script("window.scrollTo(0, 0);")
time.sleep(2)
driver.save_screenshot(f"{screenshots_dir}\\motif2gene_run_pipeline.png")

print("Screenshot 2: Results tab")
if click_tab(driver, "Results"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_results_tab.png")

print("Screenshot 3: Results charts")
driver.execute_script("window.scrollTo(0, 800);")
time.sleep(2)
driver.save_screenshot(f"{screenshots_dir}\\motif2gene_results_charts.png")

print("Screenshot 4: Explore")
if click_tab(driver, "Explore"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_explore_tab.png")

print("Screenshot 5: Compare")
if click_tab(driver, "Compare"):
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    driver.save_screenshot(f"{screenshots_dir}\\motif2gene_compare_tab.png")

print("Done!")
driver.quit()
