from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
import time
import traceback
import socket
from selenium.webdriver.support.wait import WebDriverWait as OriginalWebDriverWait
from selenium.common.exceptions import TimeoutException, WebDriverException

def is_connected():
    """Pings Google's DNS to check for real internet access."""
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=3)
        return True
    except OSError:
        return False

def wait_for_internet():
    """Freezes the entire Python script if the internet drops."""
    if not is_connected():
        print("\n⚠️ 🔴 INTERNET DISCONNECTED! Suspending all bot processes...")
        while not is_connected():
            time.sleep(3) # Check every 3 seconds while frozen
        print("✅ 🟢 INTERNET RESTORED! Resuming bot processes exactly where it left off...\n")
        time.sleep(4) # Give Dynamics 365 a moment to reconnect its server connection

class SmartWebDriverWait(OriginalWebDriverWait):
    """Upgrades Selenium's wait command to pause during internet outages."""
    def until(self, method, message=""):
        while True:
            wait_for_internet() # 1. Check internet before trying to find the element
            try:
                return super().until(method, message) # 2. Try the normal Selenium action
            except (TimeoutException, WebDriverException) as e:
                # 3. If it fails, was it because the internet dropped during the wait?
                if not is_connected():
                    wait_for_internet() # Freeze and wait for internet
                    continue # Internet is back! Loop around and try the exact action again!
                raise e # Real error (element actually missing), let it fail normally

# 🚀 OVERRIDE THE DEFAULT WAIT: 
# Now every WebDriverWait in your script automatically uses the Suspend feature!
WebDriverWait = SmartWebDriverWait

COUNTRY_SHORTCUTS = {
    "ARGENTINA": "ARG",
    "AUSTRALIA": "AUS",
    "BRAZIL": "BRA",
    "CANADA": "CAN",
    "CHILE": "CHL",
    "CHINA": "CHN",
    "COLOMBIA": "COL",
    "GERMANY": "DEU",
    "HONG KONG": "HKG",
    "INDIA": "IND",
    "INDONESIA": "IDN",
    "ISRAEL": "ISR",
    "ITALY": "ITA",
    "JAPAN": "JPN",
    "KAZAKHSTAN": "KAZ",
    "MALAYSIA": "MYS",
    "MEXICO": "MEX",
    "MONACO": "MCO",
    "MOROCCO": "MAR",
    "NEW ZEALAND": "NZL",
    "PANAMA": "PAN",
    "PARAGUAY": "PRY",
    "PERU": "PER",
    "PHILIPPINES": "PHL",
    "SAUDI ARABIA": "SAU",
    "SINGAPORE": "SGP",
    "SOUTH AFRICA": "ZAF",
    "SOUTH KOREA": "KOR",
    "KOREA": "KOR",
    "SPAIN": "ESP",
    "SWEDEN": "SWE",
    "TAIWAN": "TWN",
    "THAILAND": "THA",
    "TURKEY": "TUR",
    "UAE": "ARE",
    "UTD.ARAB.EMIR.": "ARE",
    "UKRAINE": "UKR",
    "UNITED KINGDOM": "GBR",
    "URUGUAY": "URY",
    "UNITED STATES": "USA",
    "VIETNAM": "VNM",
}

# --- DICTIONARY FOR COO FORM ---
COO_FORM_MAPPING = {
    "UK": "A",
    "EU": "REX",
    "UKRAINE": "N",
    "USA": "CRF",
    "CANADA": "B255",
    "PANAMA": "N",
    "MEXICO": "N",
    "COLOMBIA": "N",
    "BRAZIL": "N",
    "ARGENTINA": "N",
    "CHILE": "CHILE",
    "PERU": "N",
    "INDONESIA": "D",
    "INDONSIA": "D",
    "JAPAN": "A",
    "CHINA": "E",
    "THAILAND": "D",
    "TURKEY": "REX",
    "ASIA": "N",
    "UAE": "CAM-UAE",
    "MOROCCO": "N",
    "SAUDI ARABIA": "N",
    "INDIA": "AI",
    "AUSTRALIA": "AANZ",
    "NEW ZEALAND": "N",
    "KAZAKHSTAN": "N",
    "KOREA": "CK",
}


# --- BULLETPROOF ELEMENT FETCHER ---
def get_fresh_element(driver, xpath, timeout=10):
    """Constantly re-fetches the element to prevent StaleElementReference errors in D365."""
    for _ in range(4):
        try:
            return WebDriverWait(driver, timeout).until(
                EC.presence_of_element_located((By.XPATH, xpath))
            )
        except StaleElementReferenceException:
            time.sleep(0.5)
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, xpath))
    )


def fill_d365_input(driver, name_attr, value):
    """Fills a standard D365 input using proper click, clear, and type mechanics (crucial for dates)."""
    if not value or str(value).lower() == "nan":
        return

    xpath = f"//input[contains(@name, '{name_attr}') or contains(@id, '{name_attr}')]"
    try:
        el = get_fresh_element(driver, xpath)

        try:
            edit_icon_xpath = f"{xpath}/ancestor::div[contains(@class, 'lookupDock')]//div[contains(@class, 'lookupButton') or @title='Open']"
            edit_icon = driver.find_element(By.XPATH, edit_icon_xpath)
            driver.execute_script("arguments[0].click();", edit_icon)
            time.sleep(0.5)
        except:
            pass

        driver.execute_script("arguments[0].click();", el)
        driver.execute_script("arguments[0].focus();", el)
        driver.execute_script("arguments[0].removeAttribute('readonly')", el)
        time.sleep(0.3)

        el.send_keys(Keys.CONTROL + "a")
        el.send_keys(Keys.BACKSPACE)
        time.sleep(0.3)

        el.send_keys(str(value).strip())
        time.sleep(0.5)

        el.send_keys(Keys.TAB)
        time.sleep(0.5)
    except Exception as e:
        print(f"Warning: Could not force-fill {name_attr}. Error: {e}")


def type_date_with_pencil(driver, aria_label, value):
    """
    Specifically handles D365 locked fields by hovering, clicking the pencil icon,
    and then typing the date.
    """
    if not value or str(value).strip() == "" or str(value).lower() == "nan":
        return

    try:
        # 1. Locate the input field
        input_xpath = f"//input[contains(@aria-label, '{aria_label}')]"
        input_element = driver.find_element(By.XPATH, input_xpath)

        # Scroll into view
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", input_element
        )
        time.sleep(0.5)

        # 2. 🖱️ HOVER to wake up the UI and make the pencil visible
        actions = ActionChains(driver)
        actions.move_to_element(input_element).perform()
        time.sleep(0.5)

        # 3. ✏️ FIND AND CLICK THE PENCIL
        # We look for the edit icon inside the same container as the input box
        pencil_xpath = f"{input_xpath}/ancestor::div[contains(@class, 'control') or ancestor::td][1]//*[contains(@class, 'edit') or contains(@class, 'pencil') or contains(@title, 'Edit')]"

        pencil_clicked = False
        try:
            pencil_icon = driver.find_element(By.XPATH, pencil_xpath)
            # Native JS click is safest for D365 icons
            driver.execute_script("arguments[0].click();", pencil_icon)
            print(f"✏️ Clicked Pencil Icon for {aria_label}")
            pencil_clicked = True
        except:
            pass

        # 🚀 FALLBACK: If D365 hides the pencil in the HTML, we double-click!
        # In D365, double-clicking a locked field forces it into Edit Mode (same as clicking the pencil).
        if not pencil_clicked:
            print(
                f"⚠️ Pencil icon hidden. Double-clicking {aria_label} to force Edit Mode..."
            )
            actions.double_click(input_element).perform()

        time.sleep(1.0)  # Wait for D365 to fully unlock the field

        # 4. RE-FETCH the input (Clicking the pencil often refreshes the HTML)
        input_element = driver.find_element(By.XPATH, input_xpath)

        # 5. Clear the old data completely
        input_element.send_keys(Keys.CONTROL + "a")
        time.sleep(0.2)
        input_element.send_keys(Keys.DELETE)
        time.sleep(0.5)

        # 6. Type the new date
        input_element.send_keys(str(value).strip())
        time.sleep(1.0)  # Wait for the Date Picker parser to recognize it

        # 7. 🔒 THE LOCK: Press TAB to force D365 to save the cell
        input_element.send_keys(Keys.TAB)
        time.sleep(1.5)  # Wait for the saving animation

        print(f"✅ Successfully locked {aria_label} with value: {value}")

    except Exception as e:
        print(f"❌ Failed to type {aria_label} using pencil icon: {e}")


def fill_d365_combobox(driver, name_attr, value):
    """Finds a D365 Lookup (Combobox), clicks Edit, types the value, waits, and selects the result."""
    if not value or str(value).lower() == "nan":
        return

    xpath = f"//input[contains(@name, '{name_attr}') or contains(@id, '{name_attr}')]"
    try:
        combo_input = get_fresh_element(driver, xpath)

        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", combo_input
        )
        time.sleep(0.5)

        combo_input = get_fresh_element(driver, xpath)
        ActionChains(driver).move_to_element(combo_input).click().perform()
        time.sleep(1)

        try:
            edit_icon_xpath = (
                xpath
                + "/ancestor::div[contains(@class, 'dyn-control') or contains(@class, 'field')]//*[contains(@class, 'edit') or contains(@class, 'pencil') or @title='Edit' or @role='button']"
            )
            edit_icon = driver.find_element(By.XPATH, edit_icon_xpath)
            edit_icon.click()
        except:
            combo_input = get_fresh_element(driver, xpath)
            width = combo_input.size["width"]
            ActionChains(driver).move_to_element_with_offset(
                combo_input, (width / 2) - 10, 0
            ).click().perform()

        time.sleep(1.5)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(Keys.CONTROL + "a")
        combo_input.send_keys(Keys.BACKSPACE)
        time.sleep(0.5)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(value)
        time.sleep(3)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(Keys.ARROW_DOWN)
        time.sleep(0.5)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(Keys.ENTER)
        time.sleep(2)
    except Exception as e:
        print(f"Warning: Could not search/fill Combobox {name_attr}. Error: {e}")


def fill_consign_id(driver, consign_value):
    """Types the ConsignId and presses ENTER to accept the auto-highlighted D365 result."""
    target_val = str(consign_value).strip()
    if not target_val or target_val.lower() == "nan":
        return

    print(f"🔄 Typing ConsignId and pressing ENTER: {target_val}")
    xpath = "//input[contains(@name,'TRX_ExImInvoiceHeader_TRX_EXIMConsignId1') or contains(@id,'TRX_ExImInvoiceHeader_TRX_EXIMConsignId1')]"
    try:
        combo_input = get_fresh_element(driver, xpath)

        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", combo_input
        )
        time.sleep(0.5)

        combo_input = get_fresh_element(driver, xpath)
        ActionChains(driver).move_to_element(combo_input).click().perform()
        time.sleep(1)

        try:
            edit_icon_xpath = (
                xpath
                + "/ancestor::div[contains(@class, 'dyn-control') or contains(@class, 'field')]//*[contains(@class, 'edit') or contains(@class, 'pencil') or @title='Edit' or @role='button']"
            )
            edit_icon = driver.find_element(By.XPATH, edit_icon_xpath)
            edit_icon.click()
        except:
            combo_input = get_fresh_element(driver, xpath)
            width = combo_input.size["width"]
            ActionChains(driver).move_to_element_with_offset(
                combo_input, (width / 2) - 10, 0
            ).click().perform()

        time.sleep(1.5)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(Keys.CONTROL + "a")
        combo_input.send_keys(Keys.BACKSPACE)
        time.sleep(0.5)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(target_val)
        time.sleep(3.5)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(Keys.ENTER)
        time.sleep(1.5)

        combo_input = get_fresh_element(driver, xpath)
        combo_input.send_keys(Keys.TAB)
        time.sleep(0.5)
        print(f"✅ Typed {target_val} and pressed ENTER successfully.")
    except Exception as e:
        print(f"❌ Failed to fill ConsignId. Error: {str(e)}")


def fill_order_no_in_dialog(driver, current_order):
    """Finds the 'Customer reference' field in the dialog and safely fills the order number natively."""
    print(f"🔄 Setting Criteria to: {current_order}")
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.XPATH, "//input[@aria-label='Field']"))
        )
        time.sleep(1)

        field_elements = driver.find_elements(By.XPATH, "//input[@aria-label='Field']")
        criteria_elements = driver.find_elements(
            By.XPATH, "//input[@aria-label='Criteria']"
        )

        target_index = -1
        for i, el in enumerate(field_elements):
            val = el.get_attribute("value")
            title = el.get_attribute("title")
            if (val and "Customer reference" in val) or (
                title and "Customer reference" in title
            ):
                target_index = i
                break

        if target_index != -1 and target_index < len(criteria_elements):
            criteria_input = criteria_elements[target_index]

            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", criteria_input
            )
            time.sleep(0.5)
            driver.execute_script(
                "arguments[0].removeAttribute('readonly')", criteria_input
            )
            driver.execute_script("arguments[0].click();", criteria_input)
            time.sleep(0.5)

            criteria_input.send_keys(Keys.CONTROL + "a")
            criteria_input.send_keys(Keys.BACKSPACE)
            time.sleep(0.5)

            # THE FIX: We use native Selenium typing. D365 recognizes this as human input,
            # and it perfectly accepts strings separated by commas (e.g. "0901,0902,0903")
            criteria_input.send_keys(str(current_order))
            time.sleep(1.0)

            criteria_input.send_keys(Keys.TAB)
            time.sleep(1.0)

            print(f"✅ Input set for {current_order}")
            return True
        else:
            print(f"⚠️ 'Customer reference' row not found.")
            return False
    except Exception as e:
        print(f"❌ Error filling order {current_order}: {e}")
        return False


def fill_all_regions_in_grid(driver, region_value):
    print(f"🔄 Attempting to fill Region '{region_value}' for all rows in the grid...")
    try:
        xpath = (
            "//input[@aria-label='Region' or contains(@data-dyn-controlname, 'Region')]"
        )
        WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.XPATH, xpath))
        )

        # Initial count
        initial_inputs = driver.find_elements(By.XPATH, xpath)
        total_rows = len(initial_inputs)
        print(f"📊 Found {total_rows} Region fields to process.")

        target_text = str(region_value).strip().upper()

        for i in range(total_rows):
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # 1. Re-fetch the list every time we start a loop or retry
                    inputs = driver.find_elements(By.XPATH, xpath)
                    region_input = inputs[i]

                    # 2. Scroll it into view
                    driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'center'});", region_input
                    )
                    time.sleep(
                        1.0
                    )  # WAIT for D365 to finish rendering after the scroll

                    # 3. CRUCIAL: Re-fetch the input AGAIN after scrolling!
                    # Scrolling often causes D365 to rebuild the DOM, making the old element stale.
                    inputs = driver.find_elements(By.XPATH, xpath)
                    region_input = inputs[i]

                    driver.execute_script(
                        "arguments[0].removeAttribute('readonly');", region_input
                    )
                    driver.execute_script(
                        "arguments[0].removeAttribute('disabled');", region_input
                    )

                    # 4. Interact
                    driver.execute_script("arguments[0].focus();", region_input)
                    driver.execute_script("arguments[0].click();", region_input)
                    time.sleep(1.0)

                    region_input.send_keys(Keys.CONTROL + "a")
                    region_input.send_keys(Keys.BACKSPACE)
                    time.sleep(0.5)
                    region_input.send_keys(str(region_value).strip())
                    time.sleep(2.5)  # Wait for Dropdown

                    # 5. Dropdown Selection Logic
                    options = driver.find_elements(
                        By.XPATH, "//div[contains(@class,'listItem')]"
                    )
                    match_found = False

                    for opt in options:
                        if target_text == opt.text.strip().upper():
                            driver.execute_script("arguments[0].click();", opt)
                            print(
                                f"✅ Row {i+1}/{total_rows} EXACT match: {opt.text.strip()}"
                            )
                            match_found = True
                            break

                    if not match_found:
                        for opt in options:
                            if target_text in opt.text.strip().upper():
                                driver.execute_script("arguments[0].click();", opt)
                                print(
                                    f"✅ Row {i+1}/{total_rows} PARTIAL match: {opt.text.strip()}"
                                )
                                match_found = True
                                break

                    if not match_found:
                        print(
                            f"⚠️ No match found for row {i+1}. Sending ENTER as fallback."
                        )
                        region_input.send_keys(Keys.ARROW_DOWN)
                        region_input.send_keys(Keys.ENTER)

                    time.sleep(1.5)

                    # If we made it here without a StaleElementReferenceException,
                    # break out of the retry loop and move to the next row!
                    break

                except StaleElementReferenceException:
                    print(
                        f"⚠️ D365 refreshed the grid! Retrying row {i+1} (Attempt {attempt+1}/{max_retries})..."
                    )
                    time.sleep(1.5)  # Give the grid a moment to settle before retrying
                except Exception as row_e:
                    print(f"❌ Other error filling Region on row {i+1}: {row_e}")
                    break  # Break on non-stale errors so it doesn't get stuck

        print("🎉 Finished processing all Region rows.")
    except Exception as e:
        print(f"❌ Failed to process Region grid. Error: {e}")


def click_update_production_description(driver):
    print("🔄 Clicking 'Update Production Description To Invoice'...")
    try:
        update_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (By.ID, "trx_eximinvoiceexport_3_UpdateSalesInvoiceTable_label")
            )
        )
        driver.execute_script("arguments[0].click();", update_btn)
        print("✅ Successfully clicked 'Update Production Description To Invoice'")
        time.sleep(2.0)
    except Exception as e:
        print(f"❌ Error clicking 'Update Production Description': {e}")


def fill_all_regions_in_grid(driver, region_value):
    print(f"🔄 Attempting to fill Region '{region_value}' for all rows in the grid...")
    try:
        xpath = (
            "//input[@aria-label='Region' or contains(@data-dyn-controlname, 'Region')]"
        )
        WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.XPATH, xpath))
        )

        initial_inputs = driver.find_elements(By.XPATH, xpath)
        total_rows = len(initial_inputs)
        print(f"📊 Found {total_rows} Region fields to process.")

        # CLEAN TARGET: Remove 'SMS' entirely from our search in case it's in your Excel
        target_text = str(region_value).strip().upper()
        target_text = target_text.replace("- SMS", "").replace("SMS", "").strip()

        for i in range(total_rows):
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # Fetch and scroll
                    inputs = driver.find_elements(By.XPATH, xpath)
                    region_input = inputs[i]
                    driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'center'});", region_input
                    )
                    time.sleep(1.0)

                    # Re-fetch after scroll
                    inputs = driver.find_elements(By.XPATH, xpath)
                    region_input = inputs[i]

                    driver.execute_script(
                        "arguments[0].removeAttribute('readonly');", region_input
                    )
                    driver.execute_script(
                        "arguments[0].removeAttribute('disabled');", region_input
                    )

                    driver.execute_script("arguments[0].focus();", region_input)
                    driver.execute_script("arguments[0].click();", region_input)
                    time.sleep(1.0)

                    # Wipe and type target text
                    region_input.send_keys(Keys.CONTROL + "a")
                    region_input.send_keys(Keys.BACKSPACE)
                    time.sleep(0.5)
                    region_input.send_keys(target_text)

                    # CRUCIAL WAIT: Let D365 filter the dropdown
                    time.sleep(2.5)

                    # Fetch dropdown options using broad D365 classes
                    options = driver.find_elements(
                        By.XPATH,
                        "//*[contains(@class,'listItem') or contains(@class,'list-item') or @role='option']",
                    )

                    selected_opt = None
                    selected_text = ""

                    for opt in options:
                        opt_text = opt.text.strip().upper()

                        # 🚫 FIREWALL: If it contains SMS, skip it instantly.
                        if "SMS" in opt_text:
                            continue

                        # ✅ Accept the first option that contains our clean target country
                        if target_text in opt_text:
                            selected_opt = opt
                            selected_text = opt_text
                            break

                    if selected_opt:
                        # 🎯 Perform a native D365 React-safe click
                        driver.execute_script(
                            """
                            var el = arguments[0];
                            el.scrollIntoView({block: 'center'});
                            el.dispatchEvent(new MouseEvent('mousedown', {bubbles: true}));
                            el.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
                            el.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                        """,
                            selected_opt,
                        )

                        print(
                            f"✅ Row {i+1}/{total_rows} Region matched strictly to: {selected_text}"
                        )
                        time.sleep(0.5)
                        region_input.send_keys(Keys.TAB)  # Tab out to lock it in

                    else:
                        # ⚠️ NO MATCH FOUND.
                        print(
                            f"⚠️ Row {i+1} - No normal match found for '{target_text}'. Canceling dropdown to prevent SMS selection."
                        )
                        # Press ESCAPE to close the dropdown so D365 doesn't grab the top item
                        region_input.send_keys(Keys.ESCAPE)
                        time.sleep(0.5)
                        region_input.send_keys(Keys.TAB)

                    time.sleep(1.5)
                    break  # Success! Break out of the retry loop.

                except StaleElementReferenceException:
                    print(
                        f"⚠️ D365 refreshed the grid! Retrying row {i+1} (Attempt {attempt+1}/{max_retries})..."
                    )
                    time.sleep(1.5)
                except Exception as row_e:
                    print(f"❌ Other error filling Region on row {i+1}: {row_e}")
                    break

        print("🎉 Finished processing all Region rows.")
    except Exception as e:
        print(f"❌ Failed to process Region grid. Error: {e}")


def click_sort_size_sequence_tab(driver):
    print("Navigating to 'Sort size sequence' tab...")
    try:
        try:
            WebDriverWait(driver, 5).until(
                EC.invisibility_of_element_located((By.ID, "ShellBlockingDiv"))
            )
        except:
            pass
        sort_size_xpath = "//span[contains(@class,'pivot-label') and contains(text(), 'Sort size sequence')]"
        sort_size_tab = WebDriverWait(driver, 15).until(
            EC.element_to_be_clickable((By.XPATH, sort_size_xpath))
        )
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", sort_size_tab
        )
        driver.execute_script("arguments[0].click();", sort_size_tab)
        print("✅ Successfully clicked 'Sort size sequence' tab!")
        time.sleep(2.0)
    except Exception as e:
        print(f"❌ Failed to click 'Sort size sequence'. Error: {e}")


def fill_seq_no_grid(driver):
    print("🔄 Filling 'SeqNo' grid (Checking for valid Sizes first)...")
    try:
        xpath = "//input[contains(@name, 'TRX_TempInvSizeSeq_SeqNo') or contains(@id, 'TRX_TempInvSizeSeq_SeqNo')]"
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, xpath))
        )

        # 1. 🔼 JUMP TO THE ABSOLUTE TOP OF THE GRID
        print("Scrolling to the top of the table...")
        inputs = driver.find_elements(By.XPATH, xpath)
        if inputs:
            driver.execute_script(
                """
                var el = arguments[0];
                var gridDiv = el.closest('.dyn-scrollSpace') || el.closest('.dyn-scrollContainer') || el.closest('div[class*="grid"]');
                if(gridDiv) { gridDiv.scrollTop = 0; }
                el.scrollIntoView({block: 'center'});
            """,
                inputs[0],
            )
            time.sleep(1.5)

        # 2. 🚀 START AT THE FIRST INPUT
        inputs = driver.find_elements(By.XPATH, xpath)
        if not inputs:
            return

        current_input = inputs[0]
        driver.execute_script("arguments[0].focus();", current_input)
        driver.execute_script("arguments[0].click();", current_input)
        time.sleep(0.5)

        counter = 1
        stuck_count = 0
        last_id = None

        # 3. 🎯 DYNAMIC LOOP: LOOK BEFORE YOU TYPE
        for _ in range(200):
            try:
                active_el = driver.switch_to.active_element

                if (
                    active_el.tag_name.lower() != "input"
                    or "SeqNo" not in active_el.get_attribute("id")
                ):
                    print("⚠️ Focus lost from SeqNo column.")
                    break

                # 🚨 THE MAGIC: Ask JavaScript if this row actually contains Size/Item data!
                # If the row is empty (just a blank "new row" placeholder), it returns false.
                is_real_row = driver.execute_script(
                    """
                    var row = arguments[0].closest('[role="row"]') || arguments[0].closest('.dyn-row');
                    if (!row) return true; // Failsafe
                    
                    // 1. Check if any other input in this row has a value (like Region)
                    var otherInputs = row.querySelectorAll('input:not([id*="SeqNo"]):not([name*="SeqNo"])');
                    for(var i=0; i<otherInputs.length; i++) {
                        if(otherInputs[i].value.trim().length > 1) return true; 
                    }
                    
                    // 2. Check the read-only text cells for Item Number or Size
                    var cells = row.querySelectorAll('[role="gridcell"], td');
                    for(var i=0; i<cells.length; i++) {
                        // A real row will have the Item Number (e.g. 'S2508MR1212'), which is long.
                        if(cells[i].innerText.trim().length > 5) return true;
                    }
                    
                    // If we found NO data, it is a blank placeholder row!
                    return false;
                """,
                    active_el,
                )

                # 🛑 IF IT IS A BLANK ROW, STOP IMMEDIATELY!
                if not is_real_row:
                    print(
                        f"🛑 Reached a blank 'New Row'. All {counter - 1} sizes have been filled!"
                    )
                    break

                # ✅ If it is a real row with a size, fill it!
                driver.execute_script(
                    "arguments[0].removeAttribute('readonly');", active_el
                )
                active_el.send_keys(Keys.CONTROL + "a")
                active_el.send_keys(Keys.BACKSPACE)
                time.sleep(0.2)

                active_el.send_keys(str(counter))
                time.sleep(0.3)
                print(f"✅ Filled Size Row {counter}")

                # Move to the next row
                active_el.send_keys(Keys.ARROW_DOWN)
                time.sleep(0.6)

                # Safety check to ensure we aren't stuck on the same cell
                new_active = driver.switch_to.active_element
                current_id = new_active.get_attribute("id")
                if current_id == last_id:
                    stuck_count += 1
                    if stuck_count >= 2:
                        print("🛑 Hit the absolute physical bottom of the grid.")
                        break
                else:
                    stuck_count = 0

                last_id = current_id
                counter += 1

            except Exception as row_err:
                print(f"⚠️ Error on row {counter}: {row_err}")
                break

        print(f"🎉 Finished successfully. {counter - 1} total sizes numbered.")

    except Exception as e:
        print(f"❌ Failed to fill SeqNo grid: {e}")


def click_yes_on_popup(driver):
    print("🔄 Searching for 'Yes' confirmation button...")
    try:
        yes_xpath = "//span[contains(@class, 'button-label') and text()='Yes']"
        yes_btn = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.XPATH, yes_xpath))
        )
        driver.execute_script("arguments[0].click();", yes_btn)
        print("✅ Successfully clicked 'Yes'!")
        time.sleep(2)
    except:
        pass


def type_and_lock_field(driver, input_element, value):
    if not value or str(value).strip() == "" or str(value).lower() == "nan":
        return

    try:
        # 1. Scroll into view
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", input_element
        )
        time.sleep(0.5)

        # 2. 🔓 THE AGGRESSIVE UNLOCK
        # This removes all readonly, disabled, and aria-readonly locks that D365 uses to block automation
        driver.execute_script(
            """
            arguments[0].removeAttribute('readonly');
            arguments[0].removeAttribute('disabled');
            arguments[0].setAttribute('aria-readonly', 'false');
        """,
            input_element,
        )
        time.sleep(0.2)

        # 3. 🖱️ WAKE UP D365'S EVENT LISTENERS
        # D365 ignores Selenium's standard .click(). We must simulate a real human mouse click.
        driver.execute_script(
            """
            var el = arguments[0];
            el.focus();
            el.dispatchEvent(new MouseEvent('mousedown', {bubbles: true}));
            el.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
            el.dispatchEvent(new MouseEvent('click', {bubbles: true}));
        """,
            input_element,
        )
        time.sleep(0.5)

        # 4. Clear the existing data completely
        input_element.send_keys(Keys.CONTROL + "a")
        time.sleep(0.2)
        input_element.send_keys(Keys.DELETE)
        time.sleep(0.5)

        # 5. Type the new data
        input_element.send_keys(str(value).strip())

        # 6. Wait for the Date Picker parser to recognize the numbers
        time.sleep(1.0)

        # 7. 🔒 THE LOCK: Press TAB to force D365 to save the cell
        input_element.send_keys(Keys.TAB)
        time.sleep(1.5)  # Crucial: Wait for the saving animation to finish

    except Exception as e:
        print(f"⚠️ Failed to lock field value '{value}': {e}")


def click_update_and_save(driver):

    print("🔄 Executing Update SeqNo, Confirmation, and Save sequence...")
    try:
        update_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (By.ID, "trx_eximinvoiceexport_3_BtUpSeqNo_label")
            )
        )
        driver.execute_script("arguments[0].click();", update_btn)
        print("✅ Clicked Update SeqNo")
        time.sleep(3)
        click_yes_on_popup(driver)
        save_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (By.ID, "trx_eximinvoiceexport_3_btSaveCm_label")
            )
        )
        driver.execute_script("arguments[0].click();", save_btn)
        print("✅ Clicked Save")
        time.sleep(2)
    except Exception as e:
        print(f"❌ Error in Update/Save sequence: {e}")


# ==========================================
# MAIN AUTOMATION SCRIPT
# ==========================================
def fill_date_via_calendar(driver, name_attr, value):
    """Executes the STRICT manual flow: Click Input -> Click Edit -> Click Calendar -> Type Date"""
    if not value or str(value).strip() == "" or str(value).lower() == "nan":
        return

    # FORMAT: '2026-05-30 00:00:00' -> '30/05/2026'
    raw_val = str(value).strip()
    formatted_date = raw_val
    try:
        date_only = raw_val.split(" ")[0]
        if "-" in date_only:
            parts = date_only.split("-")
            if len(parts) == 3 and len(parts[0]) == 4:
                formatted_date = f"{parts[2]}/{parts[1]}/{parts[0]}"
    except:
        pass

    # A helper script to fire EXACT human mouse clicks (bypassing Selenium's standard click which D365 blocks)
    human_click_js = """
        var el = arguments[0];
        el.dispatchEvent(new MouseEvent('mousedown', {bubbles: true, cancelable: true, view: window}));
        el.dispatchEvent(new MouseEvent('mouseup', {bubbles: true, cancelable: true, view: window}));
        el.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, view: window}));
    """

    try:
        xpath = (
            f"//input[contains(@name, '{name_attr}') or contains(@id, '{name_attr}')]"
        )
        input_element = get_fresh_element(driver, xpath)

        # 1. 🖱️ CLICK THE INPUT FIELD
        # This wakes up the D365 control group so it generates the pencil icon
        print(f"👉 Step 1: Clicking input field for {name_attr}...")
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});", input_element
        )
        time.sleep(0.5)
        ActionChains(driver).move_to_element(input_element).click().perform()
        time.sleep(1.0)  # Wait for D365 to render the Edit pencil

        # 2. ✏️ CLICK THE EDIT ICON FIRST
        print(f"✏️ Step 2: Clicking the Edit Icon...")
        pencil_xpath = f"{xpath}/ancestor::div[contains(@class, 'control') or contains(@class, 'dyn-control') or ancestor::td][1]//*[contains(@class, 'edit') or contains(@class, 'pencil') or @title='Edit']"
        try:
            pencil_icon = driver.find_element(By.XPATH, pencil_xpath)
            driver.execute_script(human_click_js, pencil_icon)
            time.sleep(1.0)  # WAIT for D365 to fully enter Edit Mode
        except:
            print(
                "⚠️ Edit icon not found. Double clicking field to force Edit Mode instead..."
            )
            ActionChains(driver).double_click(input_element).perform()
            time.sleep(1.0)

        # 3. 📅 CLICK THE CALENDAR ICON
        print(f"📅 Step 3: Clicking the Calendar Icon...")
        calendar_xpath = f"{xpath}/ancestor::div[contains(@class, 'control') or contains(@class, 'dyn-control') or ancestor::td][1]//div[contains(@class, 'lookupButton') or @title='Open']"
        try:
            calendar_icon = driver.find_element(By.XPATH, calendar_xpath)
            driver.execute_script(human_click_js, calendar_icon)
            time.sleep(
                1.5
            )  # CRUCIAL: Wait for the calendar widget to pop open on the screen
        except Exception as e:
            print(f"❌ Could not click Calendar Icon: {e}")

        # 4. ⌨️ WIPE LOCKS AND TYPE
        print(f"⌨️ Step 4: Typing date {formatted_date}...")
        input_element = get_fresh_element(driver, xpath)

        # Ensure it is absolutely ready to receive text
        driver.execute_script(
            """
            arguments[0].removeAttribute('readonly');
            arguments[0].removeAttribute('disabled');
            arguments[0].focus();
        """,
            input_element,
        )

        # Select all and backspace
        input_element.send_keys(Keys.CONTROL + "a")
        time.sleep(0.2)
        input_element.send_keys(Keys.BACKSPACE)
        time.sleep(0.5)

        # Type the formatted date
        input_element.send_keys(formatted_date)
        time.sleep(1.0)

        # 5. 🔒 PRESS ENTER TO SELECT, THEN TAB TO LOCK
        print(f"🔒 Step 5: Pressing ENTER and TAB to save...")
        input_element.send_keys(Keys.ENTER)  # Locks it into the calendar picker
        time.sleep(0.5)
        input_element.send_keys(Keys.TAB)  # Triggers D365's global save event
        time.sleep(1.5)

        print(
            f"✅ Success! Date {formatted_date} saved following exact manual workflow."
        )

    except Exception as e:
        print(f"❌ Failed to pick date for {name_attr}: {e}")


def force_main_save(driver):
    """Forces D365 to commit the current record to the server database."""
    print("💾 Forcing Save to database before proceeding...")
    try:
        # 1. Try to click the native D365 Save button in the top-left Action Pane
        save_btn = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable(
                (
                    By.XPATH,
                    "//button[@name='SystemDefinedSaveButton' or contains(@id, 'SystemDefinedSaveButton')]",
                )
            )
        )
        driver.execute_script("arguments[0].click();", save_btn)
        time.sleep(2.5)  # Wait for the spinning save wheel
        print("✅ Saved successfully via button.")
    except:
        try:
            # 2. Fallback: Use D365's global save shortcut (Alt + S)
            ActionChains(driver).key_down(Keys.ALT).send_keys("s").key_up(
                Keys.ALT
            ).perform()
            time.sleep(2.5)
            print("✅ Saved successfully via shortcut.")
        except Exception as e:
            print(f"⚠️ Could not force save: {e}")


def run_d365_automation(
    driver,
    invoice_no,
    order_no,
    podd_date,
    leavefty_date,
    ctmno,
    destination,
    forwarder,
    region,
    ctns,
    nw,
    gw,
    cbm,
    email,
    password,
):
    try:
        print(f"\n➡️ BOT FUNCTION STARTED FOR INVOICE: {invoice_no}")

        # =========================================================
        # 1. NAVIGATION (Full Boot vs Tab Fast Reset)
        # =========================================================
        if "d365ffo" not in driver.current_url:
            print("🌐 Opening D365 Portal for the first time...")
            target_url = "https://ax.d365ffo.onprem.libgroup.com/namespaces/AXSF/?cmp=TAC&mi=DefaultDashboard"
            driver.get(target_url)
            time.sleep(4) 

            login_boxes = driver.find_elements(By.ID, "userNameInput")
            if len(login_boxes) > 0:
                print("🔐 Login screen detected. Logging in...")
                username_input = login_boxes[0]
                username_input.send_keys(email)
                time.sleep(1)

                password_input = WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.ID, "passwordInput"))
                )
                password_input.send_keys(password)
                password_input.send_keys(Keys.RETURN)

                print("⏳ Waiting for dashboard to load...")
                time.sleep(4.0) 
            else:
                print("✅ Already logged in. Proceeding...")

            try:
                close_button = WebDriverWait(driver, 4).until(
                    EC.element_to_be_clickable((By.ID, "SysAbout_2_Close"))
                )
                close_button.click()
            except:
                pass

            print("Opening Modules pane...")
            nav_pane_button = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.ID, "modulesPaneOpener"))
            )
            time.sleep(1)
            driver.execute_script("arguments[0].click();", nav_pane_button)

            print("Clicking 'Export Invoice (Bulk)'...")
            export_link_xpath = "//a[@data-dyn-title='Export Invoice (Bulk)']"
            export_invoice_link = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.XPATH, export_link_xpath))
            )
            time.sleep(1)
            driver.execute_script("arguments[0].click();", export_invoice_link)
            time.sleep(3) 

        else:
            print("⚡ Fast Reset: Switching back to Invoice List tab...")
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            time.sleep(0.5)

        print("Clicking 'Export Invoice List' tab...")
        try:
            export_invoice_list_xpath = "//span[contains(@class, 'pivot-label') and text()='Export Invoice List']"
            export_invoice_list_tab = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, export_invoice_list_xpath))
            )
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", export_invoice_list_tab)
            driver.execute_script("arguments[0].click();", export_invoice_list_tab)
            time.sleep(2.0) 
        except Exception as e:
            print(f"⚠️ Could not click 'Export Invoice List' tab: {e}")

        
        # =========================================================
        # 2. EXACT ORIGINAL INVOICE AUTOMATION LOGIC 
        # =========================================================
        print("Clicking 'Export Invoice Id' column...")
        invoice_id_header_xpath = (
            "//div[@data-dyn-columnname='TRX_ExImInvoiceHeader_ExlmInvocieId1']"
        )
        invoice_id_header = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.XPATH, invoice_id_header_xpath))
        )
        time.sleep(1.5)
        invoice_id_header.click()

        print(f"Entering invoice number: {invoice_no}")
        filter_input_xpath = "//input[contains(@name, 'FilterField_TRX_ExImInvoiceHeader_ExlmInvocieId1')]"
        filter_input = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, filter_input_xpath))
        )
        filter_input.clear()
        filter_input.send_keys(invoice_no)
        time.sleep(1)

        print("Clicking Apply...")
        apply_button_xpath = "//button[@data-dyn-controlname='TRX_ExImInvoiceHeader_ExlmInvocieId1_ApplyFilters']"
        apply_button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, apply_button_xpath))
        )
        apply_button.click()

        print("Waiting for grid to process, then clicking 'Invoice Header' tab...")
        time.sleep(2)
        invoice_header_xpath = (
            "//span[contains(@class, 'pivot-label') and text()='Invoice Header']"
        )
        invoice_header_tab = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable((By.XPATH, invoice_header_xpath))
        )
        invoice_header_tab.click()

        print("Checking if invoice header is already populated...")
        time.sleep(2.5)
        is_already_filled = False
        try:
            consign_xpath = "//input[contains(@name, 'TRX_ExImInvoiceHeader_TRX_EXIMConsignId1') or contains(@id, 'TRX_ExImInvoiceHeader_TRX_EXIMConsignId1')]"
            consign_el = get_fresh_element(driver, consign_xpath, timeout=5)
            existing_consign = consign_el.get_attribute("value")

            if existing_consign and str(existing_consign).strip() != "":
                is_already_filled = True
                print(
                    f"Data detected (ConsignId: {existing_consign}). Skipping Header text entry!"
                )
            else:
                print("Invoice header is empty. Proceeding with full data entry...")
        except Exception as e:
            print("Could not verify if data exists, assuming empty. Proceeding...")

        if not is_already_filled:
            print("Filling in the date fields...")
            time.sleep(1)
            fill_consign_id(driver, ctmno)
            fill_date_via_calendar(
                driver, "TRX_ExImInvoiceHeader_InvoiceDate1", podd_date
            )
            fill_date_via_calendar(
                driver, "TRX_ExImInvoiceHeader_BookingDate", podd_date
            )
            fill_date_via_calendar(
                driver, "TRX_ExImInvoiceHeader_ExfactDate1", podd_date
            )
            fill_date_via_calendar(
                driver, "TRX_ExImInvoiceHeader_FGRDate", leavefty_date
            )

            print("Entering ShipFrom (SIH-sea)...")
            fill_d365_input(driver, "TRX_ExImInvoiceHeader_ShipFrom", "SIH-sea")

            ship_to_value = ""
            if destination and str(destination).lower() != "nan":
                dest_upper = str(destination).strip().upper()
                if dest_upper in COUNTRY_SHORTCUTS:
                    ship_to_value = COUNTRY_SHORTCUTS[dest_upper]
                else:
                    for key, shortcut in COUNTRY_SHORTCUTS.items():
                        if key in dest_upper:
                            ship_to_value = shortcut
                            break
            if ship_to_value:
                fill_d365_combobox(
                    driver, "TRX_ExImInvoiceHeader_ShipTo", ship_to_value
                )

            print("Entering Ship Mode (MO-002)...")
            fill_d365_combobox(driver, "TRX_ExImInvoiceHeader_ShipMode", "MO-002")

            forwarder_search = ""
            if forwarder and str(forwarder).lower() != "nan":
                forwarder_search = str(forwarder).split("-")[0].strip()
                fill_d365_combobox(
                    driver, "TRX_ExImInvoiceHeader_Forwarder", forwarder_search
                )

            print("Entering Term of Delivery (FOB)...")
            fill_d365_combobox(driver, "TRX_ExImInvoiceHeader_TermOfDelivery", "FOB")
            fill_d365_combobox(driver, "TRX_ExImInvoiceHeader_BuyerGroup1", "AD")
            fill_d365_combobox(driver, "TRX_ExImInvoiceHeader_BankId", "CIMB")

            if forwarder_search:
                fill_d365_combobox(
                    driver, "TRX_ExImInvoiceHeader_ShippingId", forwarder_search
                )

            coo_form_value = ""
            if region and str(region).lower() != "nan":
                region_upper = str(region).strip().upper()
                if region_upper in COO_FORM_MAPPING:
                    coo_form_value = COO_FORM_MAPPING[region_upper]
                else:
                    for key, coo in COO_FORM_MAPPING.items():
                        if key in region_upper:
                            coo_form_value = coo
                            break
            if coo_form_value:
                fill_d365_combobox(
                    driver, "TRX_ExImInvoiceHeader_COType", coo_form_value
                )
            
            # The internet check naturally works here if the save button uses a WebDriverWait inside it!
            force_main_save(driver)
            
        print("Navigating to 'Shipping Mark' tab...")
        try:
            shipping_mark_xpath = (
                "//span[contains(@class, 'pivot-label') and text()='Shipping Mark']"
            )
            shipping_mark_tab = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, shipping_mark_xpath))
            )
            driver.execute_script("arguments[0].click();", shipping_mark_tab)
        except Exception as e:
            print(f"Warning: Issue clicking Shipping Mark tab. Error: {e}")

        time.sleep(1.5)
        fill_d365_combobox(
            driver, "TRX_ExImInvoiceHeader_ShippingMarkId", "1ADIDAS -NEW"
        )
        fill_d365_input(driver, "TRX_ExImInvoiceHeader_CartonQty", ctns)
        fill_d365_input(driver, "TRX_ExImInvoiceHeader_NWQty", nw)
        fill_d365_input(driver, "TRX_ExImInvoiceHeader_GWQty", gw)
        fill_d365_input(driver, "TRX_ExImInvoiceHeader_CBM", cbm)

        # --- 13. IMPORT ALL SALES ORDERS ---
        popup_detected = False

        if order_no and str(order_no).lower() != "nan":
            print("Navigating to 'Invoice Line' tab...")
            try:
                invoice_line_xpath = (
                    "//span[contains(@class, 'pivot-label') and text()='Invoice Line']"
                )
                invoice_line_tab = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, invoice_line_xpath))
                )
                driver.execute_script("arguments[0].click();", invoice_line_tab)
                time.sleep(2)
            except Exception as e:
                print(f"Warning: Issue clicking Invoice Line tab. Error: {e}")

            raw_order = (
                str(order_no)
                .replace("[", "")
                .replace("]", "")
                .replace("'", "")
                .replace('"', "")
            )
            target_orders = ",".join(
                [o.strip() for o in raw_order.split(",") if o.strip()]
            )

            print(f"\n🚀 --- PROCESSING ORDER(S): {target_orders} ---")

            try:
                import_so_xpath = "//span[contains(@class, 'button-label') and text()='Import Salesorder']"
                import_so_btn = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, import_so_xpath))
                )
                driver.execute_script("arguments[0].click();", import_so_btn)
                time.sleep(3)
            except Exception as e:
                print(f"❌ Error clicking Import Salesorder: {e}")

            success = fill_order_no_in_dialog(driver, target_orders)

            if success:
                try:
                    ok_btn_xpath = (
                        "//button[@name='OkButton' or @data-dyn-controlname='OkButton']"
                    )
                    ok_btn = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable((By.XPATH, ok_btn_xpath))
                    )
                    driver.execute_script("arguments[0].click();", ok_btn)
                    print(f"✅ Clicked OK for {target_orders}")

                    WebDriverWait(driver, 20).until(
                        EC.invisibility_of_element_located((By.XPATH, ok_btn_xpath))
                    )
                    time.sleep(4)
                except Exception as e:
                    print(f"⚠️ Dialog closing issue: {e}")

            try:
                no_btn_xpath = "//button[@name='No' or @data-dyn-controlname='No']"
                no_btn = WebDriverWait(driver, 3).until(
                    EC.element_to_be_clickable((By.XPATH, no_btn_xpath))
                )
                driver.execute_script("arguments[0].click();", no_btn)
                print("✅ Handled update popup.")
                time.sleep(1.5)
            except:
                pass

        # --- 14. ALWAYS JUMP TO PRODUCT DESCRIPTION TAB ---
        print("\nNavigating to 'Product Description' tab...")
        try:
            prod_desc_xpath = "//span[contains(@class, 'pivot-label') and contains(text(), 'Product Description')]"
            prod_desc_tab = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.XPATH, prod_desc_xpath))
            )
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", prod_desc_tab
            )
            driver.execute_script("arguments[0].click();", prod_desc_tab)
            time.sleep(3.5)
        except Exception as e:
            print(f"Warning: Could not click Product Description tab. Error: {e}")

        # --- 15. FILL REGION IN PRODUCT DESCRIPTION GRID ---
        if region and str(region).strip() and str(region).lower() != "nan":
            print(f"🔄 Attempting to fill Region: {region}")
            fill_all_regions_in_grid(driver, region)
            click_update_production_description(driver)

            try:
                time.sleep(2.5)
                item_cell_xpath = "//div[contains(@data-dyn-columnname, 'Item number') or contains(@data-dyn-controlname, 'ItemId')]"
                item_cell = WebDriverWait(driver, 12).until(
                    EC.presence_of_element_located((By.XPATH, item_cell_xpath))
                )
                driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});", item_cell
                )
                driver.execute_script("arguments[0].click();", item_cell)
                time.sleep(2.0)

                region_cell_xpath = "//div[contains(@data-dyn-columnname, 'Region') or contains(@data-dyn-controlname, 'Region')]"
                region_cell = WebDriverWait(driver, 12).until(
                    EC.presence_of_element_located((By.XPATH, region_cell_xpath))
                )
                driver.execute_script("arguments[0].click();", region_cell)
                time.sleep(2.0)

                try:
                    lookup_icon_xpath = "//div[contains(@class, 'dyn-lookup-button') or contains(@class, 'lookup') or @title='Open' or contains(@class, 'edit')]"
                    lookup_icon = driver.find_element(By.XPATH, lookup_icon_xpath)
                    driver.execute_script("arguments[0].click();", lookup_icon)
                    time.sleep(2.0)
                except:
                    try:
                        input_el = driver.find_element(
                            By.XPATH, "//input[@aria-label='Region']"
                        )
                        driver.execute_script("arguments[0].click();", input_el)
                        time.sleep(1.5)
                    except:
                        pass

                region_input = get_fresh_element(
                    driver, "//input[@aria-label='Region']", timeout=10
                )
                driver.execute_script(
                    "arguments[0].removeAttribute('readonly');", region_input
                )
                driver.execute_script(
                    "arguments[0].removeAttribute('disabled');", region_input
                )
                driver.execute_script("arguments[0].focus();", region_input)
                time.sleep(1.0)

                region_input.send_keys(Keys.CONTROL + "a")
                region_input.send_keys(Keys.BACKSPACE)
                time.sleep(0.5)

                region_input.send_keys(str(region).strip())
                time.sleep(3.0)

                region_input.send_keys(Keys.ARROW_DOWN)
                time.sleep(1.0)
                region_input.send_keys(Keys.ENTER)
                time.sleep(1.5)
                print(f"✅ Successfully filled Region with: {region}")
            except Exception as e:
                print(f"❌ Failed to fill Region field. Error: {str(e)}")

        # --- 16. SORT SIZE AND SAVE ---
        click_sort_size_sequence_tab(driver)
        fill_seq_no_grid(driver)
        click_update_and_save(driver)

        # --- FINAL SUCCESS MESSAGE ---
        if is_already_filled:
            return (
                True,
                f"Automation complete! Invoice {invoice_no} had existing data. Added Order(s), Updated Shipping Mark, Logistical data, and Product Description.",
            )
        else:
            return (
                True,
                f"Automation completed successfully for Invoice: {invoice_no} and Order: {order_no}.",
            )

    except Exception as e:
        error_msg = traceback.format_exc()
        print(f"\n❌ CRITICAL CRASH ON INVOICE {invoice_no}:\n{error_msg}")
        return False, f"An error occurred: {str(e)}"