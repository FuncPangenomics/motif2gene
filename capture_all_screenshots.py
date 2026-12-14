"""
Capture fresh screenshots of all Motif2Gene tabs with updated CSS
"""
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

def setup_driver():
    """Set up Chrome WebDriver with maximized window"""
    chrome_options = Options()
    chrome_options.add_argument('--start-maximized')
    chrome_options.add_argument('--force-device-scale-factor=1')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver

def wait_for_streamlit(driver, timeout=30):
    """Wait for Streamlit app to fully load"""
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='stAppViewContainer']"))
        )
        time.sleep(3)
        return True
    except Exception as e:
        print(f"Error waiting for Streamlit: {e}")
        return False

def scroll_to_top(driver):
    """Scroll to top of page"""
    driver.execute_script("window.scrollTo(0, 0);")
    try:
        main_container = driver.find_element(By.CSS_SELECTOR, "[data-testid='stAppViewContainer']")
        driver.execute_script("arguments[0].scrollTop = 0;", main_container)
    except:
        pass
    time.sleep(0.5)

def click_tab(driver, tab_name):
    """Click on a specific tab"""
    try:
        # Try to find tab by text content
        tabs = driver.find_elements(By.CSS_SELECTOR, "[role='tab'], [data-baseweb='tab'], button")
        for tab in tabs:
            if tab_name.lower() in tab.text.lower():
                tab.click()
                print(f"Clicked {tab_name} tab")
                time.sleep(2)
                scroll_to_top(driver)
                return True
        
        # Alternative: try XPath
        tab_element = driver.find_element(By.XPATH, f"//*[contains(text(), '{tab_name}')]")
        tab_element.click()
        print(f"Clicked {tab_name} tab (via XPath)")
        time.sleep(2)
        scroll_to_top(driver)
        return True
    except Exception as e:
        print(f"Could not click {tab_name} tab: {e}")
        return False

def capture_all_screenshots():
    """Capture screenshots of all tabs"""
    driver = None
    screenshots_dir = r"c:\Users\sriha\OneDrive\Documents\DIS_SPRING\screenshots"
    
    try:
        print("Setting up Chrome WebDriver...")
        driver = setup_driver()
        
        print("\nNavigating to http://localhost:8501...")
        driver.get("http://localhost:8501")
        
        print("Waiting for Streamlit app to load (3 seconds)...")
        if not wait_for_streamlit(driver):
            print("Warning: Streamlit app may not have loaded completely")
        
        # Screenshot 1: Run Pipeline tab
        print("\n=== Screenshot 1: Run Pipeline Tab ===")
        scroll_to_top(driver)
        click_tab(driver, "Run Pipeline")
        time.sleep(1)
        scroll_to_top(driver)
        driver.save_screenshot(f"{screenshots_dir}\\motif2gene_run_pipeline.png")
        print("Saved: motif2gene_run_pipeline.png")
        
        # Screenshot 2: Results tab
        print("\n=== Screenshot 2: Results Tab ===")
        click_tab(driver, "Results")
        time.sleep(2)
        scroll_to_top(driver)
        driver.save_screenshot(f"{screenshots_dir}\\motif2gene_results_tab.png")
        print("Saved: motif2gene_results_tab.png")
        
        # Screenshot 3: Results tab scrolled down (charts)
        print("\n=== Screenshot 3: Results Tab Charts ===")
        print("Scrolling down to show charts...")
        # Scroll down to show the charts
        driver.execute_script("window.scrollBy(0, 800);")
        time.sleep(1)
        driver.save_screenshot(f"{screenshots_dir}\\motif2gene_results_charts.png")
        print("Saved: motif2gene_results_charts.png")
        
        # Screenshot 4: Explore tab
        print("\n=== Screenshot 4: Explore Tab ===")
        click_tab(driver, "Explore")
        time.sleep(2)
        scroll_to_top(driver)
        driver.save_screenshot(f"{screenshots_dir}\\motif2gene_explore_tab.png")
        print("Saved: motif2gene_explore_tab.png")
        
        # Screenshot 5: Compare tab
        print("\n=== Screenshot 5: Compare Tab ===")
        click_tab(driver, "Compare")
        time.sleep(2)
        scroll_to_top(driver)
        driver.save_screenshot(f"{screenshots_dir}\\motif2gene_compare_tab.png")
        print("Saved: motif2gene_compare_tab.png")
        
        print("\n" + "="*50)
        print("All screenshots captured successfully!")
        print(f"Location: {screenshots_dir}")
        print("="*50)
        
    except Exception as e:
        print(f"\nError during screenshot capture: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        if driver:
            print("\nClosing browser...")
            driver.quit()

if __name__ == "__main__":
    capture_all_screenshots()
