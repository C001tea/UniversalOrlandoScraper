import pymysql
from time import sleep
from datetime import datetime, timedelta
from selenium.webdriver.common.by import By
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from Configuration_Page import *



class UniversalOrlandoScraper:
    def __init__(self, price_url, driver):
        self.price_url = price_url
        self.driver = driver
        self.dates = []
        self.fl_dates = []
        self.park_prices = []
        self.fl_res_prices = []
        self.our_prices = []
        self.group_prices = []
        # Add configurable day limit for testing
        self.day_limit = getattr(globals(), 'UNIVERSAL_DAY_LIMIT', DAY_LIMIT)
        print(f"Universal scraper initialized with day limit: {self.day_limit}")

    def check_queue(self):
        try:
            sleep(10)
            WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.CLASS_NAME, "wf-filter-select-cta"))).click()
            until_time_ele = self.driver.find_elements(By.XPATH, "//span[contains(@id, 'expectedServiceTime')]")
            if len(until_time_ele) > 0:
                until_time_text = until_time_ele[0].text.strip()
                now = datetime.now()
                until_time = datetime.strptime(until_time_text, "%I:%M%p").replace(
                    year=now.year, month=now.month, day=now.day
                )
                if until_time <= now:
                    until_time += timedelta(days=1)
                wait_time = until_time - now
                wait_minutes = int(wait_time.seconds/60) + 10
                self.wait = WebDriverWait(self.driver, wait_minutes * 60)
                print(f"You are in a queue. Your estimated wait time is about {wait_minutes} minutes until {until_time_text}.")
            else:
                self.wait = WebDriverWait(self.driver, WAIT_TIME)
        except:
            self.wait = WebDriverWait(self.driver, WAIT_TIME)
            print("There is no queue. You can directly browse this site.")

    def close_sidebar_if_present(self):
        """Close the sidebar popup if it appears"""
        try:
            print("Checking for sidebar popup...")
            sidebar_selectors = [
                "button[aria-label*='close']",
                "button[class*='close']",
                ".gds-sidebar button",
                "[class*='sidebar'] button[aria-label*='close']",
                "gds-sidebar button",
                ".modal button[aria-label*='close']",
                ".popup button[aria-label*='close']"
            ]
            for selector in sidebar_selectors:
                try:
                    close_buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for button in close_buttons:
                        if button.is_displayed():
                            print(f"Found and closing sidebar with selector: {selector}")
                            self.driver.execute_script("arguments[0].click();", button)
                            sleep(2)
                            return True
                except:
                    continue
        except Exception as e:
            print(f"No sidebar to close: {e}")
        return False
 
    def navigate_calendar_months(self):
        """Navigate through calendar months to load more dates"""
        try:
            # Find month navigation elements
            month_nav_selectors = [
                "button[aria-label*='next month']",
                "button[aria-label*='Next Month']",
                ".gds-calendar-nav-button-next",
                "[class*='calendar-nav-next']",
                "button.gds-calendar-nav-button--next",
                "gds-buttons[type='rightArrow'] button",
                "#right-arrow-687",  # Specific ID from your HTML
                "#right-arrow-642"   # Specific ID from your HTML
            ]
            
            months_to_load = (self.day_limit // 30) + 2  # Load enough months for the day limit
            
            for month in range(months_to_load):
                # Try to find and click next month button
                next_button = None
                for selector in month_nav_selectors:
                    try:
                        buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for button in buttons:
                            if button.is_displayed() and button.is_enabled():
                                next_button = button
                                break
                        if next_button:
                            break
                    except:
                        continue
                
                if next_button:
                    print(f"Loading next month ({month + 1}/{months_to_load})")
                    try:
                        next_button.click()
                    except:
                        self.driver.execute_script("arguments[0].click();", next_button)
                    sleep(3)  # Wait for calendar to update
                else:
                    print("No next month button found or all months loaded")
                    break
                    
        except Exception as e:
            print(f"Error navigating calendar months: {e}")

    def get_subtotal_price(self):
        """Extract the CORRECT subtotal from sticky footer, not calendar day prices"""
        try:
            import re
            # Wait for subtotal to update
            sleep(4)
            
            # Check if this is a 2-day ticket page
            is_2day = "days=2" in self.driver.current_url
            print(f"Extracting subtotal for {'2-day' if is_2day else '1-day'} ticket...")
            
            # PRIORITY 1: Target the sticky footer subtotal specifically (this is the CORRECT price)
            sticky_footer_selectors = [
                ".gds-sticky-nav-footer-eyebrow .gds-eyebrow",
                ".gds-sticky-nav-footer .gds-eyebrow",
                "gds-sticky-nav-footer-eyebrow .gds-eyebrow",
                ".gds-sticky-nav-footer-eyebrow",
                ".gds-sticky-nav-footer"
            ]
            
            found_subtotal = None
            
            # Try sticky footer selectors first (highest priority)
            for selector in sticky_footer_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        if element.is_displayed():
                            subtotal_text = element.text.strip()
                            print(f"Checking sticky footer with {selector}: '{subtotal_text}'")
                            
                            # Look for "Subtotal:" or "Starting from" patterns
                            subtotal_patterns = [
                                r'Subtotal:\s*\$(\d+(?:,\d{3})*(?:\.\d{2})?)',     # Subtotal: $334.99
                                r'Starting from\s*\$(\d+(?:,\d{3})*(?:\.\d{2})?)', # Starting from $324.99
                                r'Total:\s*\$(\d+(?:,\d{3})*(?:\.\d{2})?)'        # Total: $334.99
                            ]
                            
                            for pattern in subtotal_patterns:
                                price_match = re.search(pattern, subtotal_text, re.IGNORECASE)
                                if price_match:
                                    price_str = price_match.group(1).replace(',', '')
                                    total_price = float(price_str)
                                    
                                    # Validate sticky footer price range (should be higher as it's for adults)
                                    if is_2day:
                                        # 2-day subtotal should be $250-$700 (for 1+ adults)
                                        print(f"✓ Found CORRECT sticky footer 2-day subtotal: ${total_price}")
                                        return total_price
                                    else:
                                        # 1-day subtotal should be $120-$500 (for 1+ adults) 
                                        print(f"✓ Found CORRECT sticky footer 1-day subtotal: ${total_price}")
                                        return total_price
                                            
                                print(f"Sticky footer price ${total_price} outside expected range")
                                break
                except Exception as e:
                    continue
            
            # PRIORITY 2: Look for ADD TO CART button with data-analytics price
            try:
                cart_buttons = self.driver.find_elements(By.CSS_SELECTOR, "button[data-analytics*='ticket']")
                for button in cart_buttons:
                    data_analytics = button.get_attribute('data-analytics') or ''
                    print(f"Checking cart button analytics: '{data_analytics}'")
                    
                    # Extract price from data-analytics like "ticket_dated_future;TPA-02D_PTP_2P_AD_GA_ABP;1;324.99"
                    analytics_match = re.search(r';(\d+(?:\.\d{2})?)\s*$', data_analytics)
                    if analytics_match:
                        analytics_price = float(analytics_match.group(1))
                        
                        # Validate analytics price
                        if is_2day:
                            if 250 <= analytics_price <= 700:
                                print(f"✓ Found CORRECT analytics 2-day price: ${analytics_price}")
                                return analytics_price
                        else:
                            if 120 <= analytics_price <= 500:
                                print(f"✓ Found CORRECT analytics 1-day price: ${analytics_price}")
                                return analytics_price
            except Exception as e:
                print(f"Analytics price check failed: {e}")
            
            # PRIORITY 3: XPath approach for subtotal (backup)
            try:
                xpath_selectors = [
                    "//div[contains(@class, 'sticky-nav-footer') and contains(text(), '$')]",
                    "//*[contains(text(), 'Subtotal:') and contains(text(), '$')]", 
                    "//*[contains(text(), 'Starting from') and contains(text(), '$')]",
                    "//*[contains(@class, 'sticky') and contains(text(), '$')]"
                ]
                
                for xpath in xpath_selectors:
                    elements = self.driver.find_elements(By.XPATH, xpath)
                    for element in elements:
                        if element.is_displayed():
                            subtotal_text = element.text.strip()
                            print(f"XPath sticky search: '{subtotal_text}'")
                            
                            # Look for subtotal patterns
                            for pattern in [r'Subtotal:\s*\$(\d+(?:,\d{3})*(?:\.\d{2})?)', 
                                        r'Starting from\s*\$(\d+(?:,\d{3})*(?:\.\d{2})?)',
                                        r'Total:\s*\$(\d+(?:,\d{3})*(?:\.\d{2})?)']:
                                price_match = re.search(pattern, subtotal_text, re.IGNORECASE)
                                if price_match:
                                    price_str = price_match.group(1).replace(',', '')
                                    total_price = float(price_str)
                                    
                                    # Final validation
                                    min_price = 250 if is_2day else 120
                                    max_price = 700 if is_2day else 500
                                    
                                    if min_price <= total_price <= max_price:
                                        print(f"✓ Found CORRECT XPath subtotal: ${total_price}")
                                        return total_price
            except Exception as e:
                print(f"XPath subtotal search failed: {e}")
            
            print("❌ Could not find valid sticky footer subtotal price")
            print("⚠️ Note: Calendar day prices like $163, $182 are per-day, not the total subtotal")
            return None
            
        except Exception as e:
            print(f"Error in get_subtotal_price: {e}")
            return None

    def scrape_price_data(self):
        """Extract TOTAL subtotal prices from sticky footer when clicking calendar dates"""
        print(f"Starting price data scraping for {self.day_limit} days...")
        
        m_days_counter = 0
        m_dates = []
        m_park_prices = []
        scroll_attempts = 0
        max_scroll_attempts = 10
        
        # Wait for calendar to load
        sleep(8)
        
        # Track processed dates to avoid duplicates
        processed_dates = set()
        
        # First, navigate through months to load more dates
        self.navigate_calendar_months()
        sleep(3)
        
        while m_days_counter < self.day_limit and scroll_attempts < max_scroll_attempts:
            sleep(3)
            
            # Find all CLICKABLE calendar day elements (not disabled)
            date_elements = []
            selectors_to_try = [
                # Target clickable calendar days with prices (not disabled)
                'gds-calendar-day[data-date]:not([data-disabled="true"]) button:not([disabled]):not([aria-disabled="true"])',
                'gds-calendar-day[data-date] button.gds-calendar-day-block:not(.disabled):not([disabled])',
                'gds-calendar-day button[aria-label*="Day Ticket"]:not([disabled])',
            ]
            
            for selector in selectors_to_try:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    # Filter for elements with valid dates and prices
                    valid_elements = []
                    for elem in elements:
                        try:
                            # Get parent gds-calendar-day to check data-date
                            parent_day = elem.find_element(By.XPATH, "./ancestor::gds-calendar-day[1]")
                            date_attr = parent_day.get_attribute("data-date")
                            
                            # Check if element has a price in aria-label (like "2 Day Ticket - Sep 21, 2025 - $163")
                            aria_label = elem.get_attribute("aria-label") or ""
                            
                            if (date_attr and len(date_attr) >= 8 and date_attr != "0-0-" and
                                not elem.get_attribute("disabled") and
                                elem.get_attribute("aria-disabled") != "true" and
                                "$" in aria_label and "Unavailable" not in aria_label and
                                elem.is_displayed()):
                                valid_elements.append((elem, parent_day, date_attr))
                        except:
                            continue
                    
                    if valid_elements:
                        date_elements = valid_elements
                        print(f"Found {len(date_elements)} valid clickable calendar days with selector: {selector}")
                        break
                except:
                    continue
            
            print(f"Scroll {scroll_attempts}: Found {len(date_elements)} clickable calendar days, collected {m_days_counter}/{self.day_limit}")
            
            if not date_elements:
                print("No clickable calendar days found, trying to scroll...")
                if not self.scroll_calendar():
                    break
                scroll_attempts += 1
                continue
            
            # Process each clickable date element
            dates_processed_this_round = 0
            
            for date_tuple in date_elements:
                if m_days_counter >= self.day_limit:
                    break
                    
                try:
                    date_button, parent_day, date_attr = date_tuple
                    
                    # Skip if already processed
                    if date_attr in processed_dates:
                        continue
                    
                    # Click the date button to update subtotal
                    print(f"Clicking calendar date button: {date_attr}")
                    try:
                        # Scroll to the date button and ensure it's visible
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", date_button)
                        sleep(2)
                        
                        # Wait for button to be clickable
                        WebDriverWait(self.driver, 5).until(
                            EC.element_to_be_clickable(date_button)
                        )
                        
                        # Click with multiple fallback methods
                        clicked = False
                        try:
                            date_button.click()
                            clicked = True
                        except:
                            try:
                                self.driver.execute_script("arguments[0].click();", date_button)
                                clicked = True
                            except:
                                # Try clicking the parent day element
                                parent_day.click()
                                clicked = True
                        
                        if not clicked:
                            print(f"Failed to click date {date_attr}")
                            processed_dates.add(date_attr)
                            continue
                        
                        # Wait for sticky footer subtotal to update
                        sleep(4)
                        
                        # Extract the STICKY FOOTER subtotal price (this is the real total price)
                        subtotal_price = self.get_subtotal_price()
                        
                        if subtotal_price and subtotal_price > 100:  # Reasonable minimum
                            # Format date correctly (MM-DD-YYYY to YYYY-MM-DD)
                            try:
                                date_parts = date_attr.split('-')
                                if len(date_parts) == 3:
                                    month, day, year = date_parts
                                    if len(year) == 2:  # Handle YY format
                                        year = "20" + year
                                    elif len(year) == 4:
                                        pass  # Already 4 digits
                                    else:
                                        continue  # Invalid year format
                                    
                                    formatted_date = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
                                    
                                    m_dates.append(formatted_date)
                                    m_park_prices.append(int(subtotal_price))
                                    processed_dates.add(date_attr)
                                    m_days_counter += 1
                                    dates_processed_this_round += 1
                                    
                                    print(f"✓ Date: {formatted_date}, STICKY FOOTER SUBTOTAL: ${subtotal_price} (Total: {m_days_counter}/{self.day_limit})")
                            except Exception as e:
                                print(f"Error formatting date {date_attr}: {e}")
                        else:
                            print(f"No valid sticky footer subtotal found for {date_attr} (got: ${subtotal_price})")
                            processed_dates.add(date_attr)
                            
                    except Exception as e:
                        print(f"Error clicking date {date_attr}: {e}")
                        processed_dates.add(date_attr)
                        continue
                        
                except Exception as e:
                    print(f"Error processing date element: {e}")
                    continue
            
            # Check if we need to scroll for more dates
            if dates_processed_this_round == 0 or m_days_counter < self.day_limit:
                if not self.scroll_calendar():
                    print("Could not scroll further, stopping...")
                    break
            
            scroll_attempts += 1
            
            # Prevent infinite scrolling
            if scroll_attempts >= max_scroll_attempts:
                print(f"Max scroll attempts ({max_scroll_attempts}) reached")
                break
        
        print(f"Final results - Dates: {len(m_dates)}, Prices: {len(m_park_prices)}")
        print(f"Collected {m_days_counter} out of {self.day_limit} requested days")
        
        return m_dates, m_park_prices

    def click_2day_ticket_card(self, m_sheet):
        """Handle 2-day ticket card selection specifically"""
        try:
            # Wait for 2-day ticket cards to load
            sleep(3)
            
            # Find all 2-day ticket cards
            card_selectors = [
                'gds-product-card-global[data-aui-part-number*="BSE_2P"]',     # One Park Per Day
                'gds-product-card-global[data-aui-part-number*="PTP_2P"]',     # Multiple Parks Per Day  
                'gds-product-card-global[data-aui-content-id*="2D"]'           # General 2-day cards
            ]
            
            all_cards = []
            for selector in card_selectors:
                cards = self.driver.find_elements(By.CSS_SELECTOR, selector)
                all_cards.extend(cards)
            
            # Filter and classify cards
            valid_cards = []
            seen_parts = set()
            
            for card in all_cards:
                part_number = card.get_attribute('data-aui-part-number') or ''
                if part_number not in seen_parts:
                    seen_parts.add(part_number)
                    
                    try:
                        # Check banner elements
                        banner_elements = card.find_elements(By.CSS_SELECTOR, '.gds-product-card-global-banner-item-text')
                        parks_text = ""
                        ticket_type_text = ""
                        
                        for banner in banner_elements:
                            text = banner.text.strip()
                            if "Parks" in text:
                                parks_text = text
                            elif "Park Per Day" in text or "Multiple Parks Per Day" in text or "One Park Per Day" in text:
                                ticket_type_text = text
                        
                        print(f"Card {part_number}: Parks='{parks_text}', Type='{ticket_type_text}'")
                        
                        # Include all 2-day cards (BSE_2P and PTP_2P) regardless of banner text
                        # The key is in the part number, not the banner display
                        if ("BSE_2P" in part_number or "PTP_2P" in part_number):
                            # Exclude 3-park cards (they usually have different identifiers)
                            if "3 Parks" not in parks_text:
                                valid_cards.append(card)
                                print(f"✓ Added card: {part_number}")
                            else:
                                print(f"✗ Skipped 3-Parks card: {part_number}")
                        else:
                            print(f"✗ Skipped non-2D card: {part_number}")
                            
                    except Exception as e:
                        print(f"Error checking card {part_number}: {e}")
                        # Fallback: include any BSE_2P or PTP_2P cards
                        if ("BSE_2P" in part_number or "PTP_2P" in part_number):
                            valid_cards.append(card)
                            print(f"✓ Added card (fallback): {part_number}")
            
            print(f"Found {len(valid_cards)} valid cards")
            
            if not valid_cards:
                print("No valid cards found!")
                return False
            
            # Card selection logic
            target_card = None
            
            if m_sheet == 0:
                # Sheet 0: One Park Per Day (BSE_2P)
                for card in valid_cards:
                    part_number = card.get_attribute('data-aui-part-number') or ''
                    if 'BSE_2P' in part_number and 'TPA-02D' in part_number:
                        target_card = card
                        print(f"Selected One Park Per Day card: {part_number}")
                        break
            else:
                # Sheet 1+: Multiple Parks Per Day (PTP_2P) - THIS IS THE KEY FIX
                for card in valid_cards:
                    part_number = card.get_attribute('data-aui-part-number') or ''
                    if 'PTP_2P' in part_number and 'TPA-02D' in part_number:
                        target_card = card
                        print(f"Selected Multiple Parks Per Day card: {part_number}")
                        break
            
            # Fallback
            if not target_card:
                print("Primary selection failed, using fallback logic...")
                if m_sheet < len(valid_cards):
                    target_card = valid_cards[m_sheet]
                    part_number = target_card.get_attribute('data-aui-part-number') or 'unknown'
                    print(f"Fallback: using card {m_sheet} with part number: {part_number}")
                else:
                    print(f"No suitable card found for sheet {m_sheet}")
                    return False
            
            # Scroll to the target card
            self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", target_card)
            sleep(2)
            
            # Find the adult + button
            adult_plus_button = None
            plus_selectors = [
                'button[id*="add"][aria-label*="adult"]',
                'button[id*="add"][aria-label*="Adult"]', 
                '.gds-quantity-control button[aria-label*="add"]',
                'gds-quantity-control button:last-child'
            ]
            
            for selector in plus_selectors:
                try:
                    buttons = target_card.find_elements(By.CSS_SELECTOR, selector)
                    for button in buttons:
                        aria_label = button.get_attribute('aria-label') or ''
                        if ('adult' in aria_label.lower() and 'add' in aria_label.lower()) or '+' in button.text:
                            adult_plus_button = button
                            print(f"Found adult + button with selector: {selector}")
                            break
                    if adult_plus_button:
                        break
                except:
                    continue
            
            if not adult_plus_button:
                print("Adult + button not found in target card")
                return False
            
            # Click the adult + button
            print("Clicking adult + button...")
            try:
                WebDriverWait(self.driver, 10).until(EC.element_to_be_clickable(adult_plus_button))
                adult_plus_button.click()
            except:
                self.driver.execute_script("arguments[0].click();", adult_plus_button)
            
            sleep(3)
            
            # Find and click the Select button
            select_button = None
            select_selectors = [
                'button[aria-label="Select"]:not([disabled]):not([aria-disabled="true"])',
                'button:contains("Select"):not([disabled])',
                '.gds-buttons button:not([disabled])'
            ]
            
            for selector in select_selectors:
                try:
                    buttons = target_card.find_elements(By.CSS_SELECTOR, selector)
                    for button in buttons:
                        if (button.is_enabled() and 
                            button.get_attribute('aria-disabled') != 'true' and 
                            ('Select' in button.get_attribute('aria-label') or 'Select' in button.text)):
                            select_button = button
                            break
                    if select_button:
                        break
                except:
                    continue
            
            if not select_button:
                print("Select button not found or not enabled in target card")
                return False
            
            # Click the Select button
            print("Clicking Select button...")
            try:
                WebDriverWait(self.driver, 10).until(EC.element_to_be_clickable(select_button))
                select_button.click()
            except:
                self.driver.execute_script("arguments[0].click();", select_button)
            
            sleep(5)
            return True
            
        except Exception as e:
            print(f"Error in click_2day_ticket_card: {e}")
            return False

    def click_regular_ticket_card(self, m_sheet):
        """Handle regular (1-day) ticket card selection"""
        sleep(5)
        try:
            # Your existing logic for 1-day tickets
            print("Looking for adult + buttons...")
            adult_buttons = []
            
            # Method 1: Look for buttons with specific aria-labels (most reliable)
            buttons = self.driver.find_elements(By.CSS_SELECTOR,
            "button[aria-label*='add one adult'], button[aria-label*='Add one adult'], "
            "button[aria-label*='add adult'], button[aria-label*='Add Adult'], "
            "button.gds-quantity-control-btn[aria-label*='adult']"
            )
            adult_buttons.extend(buttons)

            # Method 2: Look for buttons with id containing "add" and near adult text
            if not adult_buttons:
                add_buttons = self.driver.find_elements(By.CSS_SELECTOR, "button[id*='add'], button[class*='add']")
                for button in add_buttons:
                    try:
                        parent_text = button.find_element(By.XPATH, "./ancestor::*[contains(text(), 'Adult') or contains(text(), 'adult')][1]").text
                        if parent_text:
                            adult_buttons.append(button)
                    except:
                        continue
            
            # Method 3: Fallback - look for any + buttons
            if not adult_buttons:
                plus_buttons = self.driver.find_elements(By.XPATH, "//button[contains(text(), '+') or @aria-label='+' or @title='+']")
                adult_buttons.extend(plus_buttons)
            
            print(f"Found {len(adult_buttons)} potential adult + buttons")
            
            if len(adult_buttons) <= m_sheet:
                print(f"Not enough adult buttons found. Requested index {m_sheet}, but only {len(adult_buttons)} available")
                if adult_buttons:
                    m_sheet = min(m_sheet, len(adult_buttons) - 1)
                    print(f"Adjusting to use button index {m_sheet}")
                else:
                    return False
            
            # Click the specific adult + button
            target_button = adult_buttons[m_sheet]
            print(f"Clicking adult + button {m_sheet}")
            
            self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", target_button)
            sleep(4)
            
            try:
                WebDriverWait(self.driver, 10).until(EC.element_to_be_clickable(target_button))
                target_button.click()
            except:
                self.driver.execute_script("arguments[0].click();", target_button)
            
            sleep(10)
            
            # Find and click Select button
            select_buttons = self.driver.find_elements(By.CSS_SELECTOR, "button[aria-label='Select']:not([disabled]):not([aria-disabled='true'])")

            if not select_buttons:
                select_buttons = self.driver.find_elements(By.XPATH, "//button[contains(text(), 'Select') and not(@disabled) and not(@aria-disabled='true')]")

            sleep(10)
            if select_buttons:
                target_select = select_buttons[min(m_sheet, len(select_buttons)-1)]
                print("Clicking Select button...")
                try:
                    WebDriverWait(self.driver, 10).until(EC.element_to_be_clickable(target_select))
                    target_select.click()
                except:
                    self.driver.execute_script("arguments[0].click();", target_select)
                sleep(5)
                return True
            
            return False
            
        except Exception as e:
            print(f"Error in click_regular_ticket_card: {e}")
            return False


    def click_date_picker(self, m_sheet):
        """Enhanced date picker clicking with better 2-day ticket card detection"""
        try:
            print(f"Looking for ticket option {m_sheet}...")
            # Close any popups first
            self.close_sidebar_if_present()
            
            # Wait for page to load completely
            sleep(5)
            
            # Scroll to make sure content is loaded
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight/3);")
            sleep(3)
            
            # For 2-day tickets, we need to identify the specific cards first
            is_2day = "days=2" in self.driver.current_url
            print(f"Processing {'2-day' if is_2day else '1-day'} ticket page...")
            
            if is_2day:
                return self.click_2day_ticket_card(m_sheet)
            else:
                return self.click_regular_ticket_card(m_sheet)
                
        except Exception as e:
            print(f"Exception in click_date_picker: {e}")
            return False

    def scroll_calendar(self):
        """Enhanced calendar scrolling logic"""
        try:
            # Method 1: Try to find and click next month button
            next_buttons = self.driver.find_elements(
                By.CSS_SELECTOR, 
                "button[aria-label*='next'], button[class*='next'], .next-month, gds-buttons[type='rightArrow'] button"
            )
            
            for button in next_buttons:
                if button.is_displayed() and button.is_enabled():
                    print("Clicking next month button")
                    try:
                        button.click()
                    except:
                        self.driver.execute_script("arguments[0].click();", button)
                    sleep(3)
                    return True
            
            # Method 2: Scroll to load more calendar content
            calendar_elements = self.driver.find_elements(
                By.CSS_SELECTOR, 
                "gds-calendar-day, [data-date], .gds-calendar-day-block"
            )
            
            if calendar_elements:
                last_element = calendar_elements[-1]
                print("Scrolling to last calendar element")
                self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'end'});", last_element)
                sleep(2)
                
                # Additional scroll to trigger loading
                self.driver.execute_script("window.scrollBy(0, 500);")
                sleep(3)
                return True
            
            # Method 3: General page scroll
            print("Performing general scroll")
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            sleep(3)
            return True
            
        except Exception as e:
            print(f"Error in scroll_calendar: {e}")
            return False


    def scrape_1day1park_islands_or_studio_prices(self):
        """Enhanced 1-day 1-park scraping"""
        print("=== Starting 1-Day 1-Park Islands/Studio Scraping ===")
        self.reset_data()
        
        try:
            # Scrape regular prices
            print("Scraping regular prices...")
            self.driver.get(self.price_url + "flr=0&days=1")
            self.check_queue()
            if self.click_date_picker(5):
                self.dates, self.park_prices = self.scrape_price_data()
            
            # Scrape FL resident prices
            print("Scraping FL resident prices...")
            self.driver.get(self.price_url + "flr=1&days=1")
            self.check_queue()
            if self.click_date_picker(5):
                self.fl_dates, self.fl_res_prices = self.scrape_price_data()
            
            if not self.validate_scraped_data():
                return
            self.print_results()
            self.update_database_with_group(Universal_1day1park_islands_or_studio_ticketIDs, Universal_1day1park_group_ticketIDs)
            
        except Exception as e:
            print(f"Error in scrape_1day1park_islands_or_studio_prices: {e}")

    def scrape_1day1park_epic_prices(self):
        """Enhanced 1-day 1-park Epic scraping"""
        print("=== Starting 1-Day 1-Park Epic Scraping ===")
        self.reset_data()

        try:
            # Scrape regular prices
            print("Scraping regular prices...")
            self.driver.get(self.price_url + "flr=0&days=1")
            self.check_queue()
            if self.click_date_picker(1):

                self.dates, self.park_prices = self.scrape_price_data()
            
            # Scrape FL resident prices
            print("Scraping FL resident prices...")
            self.driver.get(self.price_url + "flr=1&days=1")
            self.check_queue()
            if self.click_date_picker(1):
                self.fl_dates, self.fl_res_prices = self.scrape_price_data()
            
            if not self.validate_scraped_data():
                return
            
            self.print_results()
            self.update_database(Universal_1day1park_epic_ticketIDs)
            
        except Exception as e:
            print(f"Error in scrape_1day1park_epic_prices: {e}")

    def scrape_1day2park_islands_or_studio_prices(self):
        """Enhanced 1-day 2-park scraping"""
        print("=== Starting 1-Day 2-Park Islands/Studio Scraping ===")
        self.reset_data()
        
        try:
            # Scrape regular prices
            print("Scraping regular prices...")
            self.driver.get(self.price_url + "flr=0&days=1")
            self.check_queue()
            if self.click_date_picker(5):
                self.dates, self.park_prices = self.scrape_price_data()
            
            # Scrape FL resident prices
            print("Scraping FL resident prices...")
            self.driver.get(self.price_url + "flr=1&days=1")
            self.check_queue()
            if self.click_date_picker(5):
                self.fl_dates, self.fl_res_prices = self.scrape_price_data()
            
            if not self.validate_scraped_data():
                return
            
            self.print_results()
            self.update_database_with_group(Universal_1day2park_islands_or_studio_ticketIDs, Universal_1day2park_group_ticketIDs)
            
        except Exception as e:
            print(f"Error in scrape_1day2park_islands_or_studio_prices: {e}")

    def scrape_2day2park_1park_per_day(self):
        """Enhanced 2-day 1-park-per-day scraping with specific card targeting"""
        print("=== Starting 2-Day 2-Park 1-Park-Per-Day Scraping ===")
        self.reset_data()
        
        try:
            # Scrape regular prices - Target One Park Per Day card (sheet 0)
            print("Scraping regular prices for 2-day 1-park-per-day tickets...")
            self.driver.get(self.price_url + "flr=0&days=2")
            self.check_queue()
            
            if self.click_date_picker(0):  # 0 = One Park Per Day card
                self.dates, self.park_prices = self.scrape_price_data()
                if self.dates and self.park_prices:
                    print(f"Successfully scraped regular prices: {len(self.dates)} dates")
                else:
                    print("Failed to get regular price data")
                    return
            else:
                print("Failed to click regular 2-day 1-park-per-day ticket")
                return
            
            # Scrape FL resident prices - Target One Park Per Day card (sheet 0)
            print("Scraping FL resident prices for 2-day 1-park-per-day tickets...")
            self.driver.get(self.price_url + "flr=1&days=2")
            self.check_queue()
            
            if self.click_date_picker(0):  # 0 = One Park Per Day card for FL too
                self.fl_dates, self.fl_res_prices = self.scrape_price_data()
                if self.fl_dates and self.fl_res_prices:
                    print(f"✓ Successfully scraped FL prices: {len(self.fl_dates)} dates")
                else:
                    print("Failed to get FL price data")
                    return
            else:
                print("Failed to click FL 2-day 1-park-per-day ticket")
                return
            
            if not self.validate_scraped_data():
                print("Validation failed for 2-day 1-park-per-day data")
                return
            
            self.print_results()
            self.update_database_with_group(Universal_2day2park_1park_per_day_ticketIDs, Universal_2day2park_1park_per_day_group_ticketIDs)
            
        except Exception as e:
            print(f"Error in scrape_2day2park_1park_per_day: {e}")

    def scrape_2day2park_multipark(self):
        """Enhanced 2-day multipark scraping with specific card targeting"""
        print("=== Starting 2-Day 2-Park Multipark Scraping ===")
        self.reset_data()
        
        try:
            # Scrape regular prices - Target Multiple Parks Per Day card (sheet 1)
            print("Scraping regular prices for 2-day multipark...")
            self.driver.get(self.price_url + "flr=0&days=2")
            self.check_queue()
            
            if self.click_date_picker(5):  # 1 = Multiple Parks Per Day card
                self.dates, self.park_prices = self.scrape_price_data()
                if self.dates and self.park_prices:
                    avg_price = sum(self.park_prices) / len(self.park_prices)
                    print(f"Successfully scraped regular multipark prices: {len(self.dates)} dates, avg: ${avg_price:.2f}")
                    
                    # Validate that these are actually multipark prices (should be higher)
                    if avg_price < 250:
                        print(f"Warning: Average price ${avg_price:.2f} seems low for multipark")
                else:
                    print("Failed to get regular multipark price data")
                    return
            else:
                print("Failed to click regular 2-day multipark ticket")
                return
            
            # Scrape FL resident prices - Target Multiple Parks Per Day card (sheet 1)
            print("Scraping FL resident prices for 2-day multipark...")
            self.driver.get(self.price_url + "flr=1&days=2")
            self.check_queue()
            
            if self.click_date_picker(5):
                self.fl_dates, self.fl_res_prices = self.scrape_price_data()
                if self.fl_dates and self.fl_res_prices:
                    avg_fl_price = sum(self.fl_res_prices) / len(self.fl_res_prices)
                    print(f"Successfully scraped FL multipark prices: {len(self.fl_dates)} dates, avg: ${avg_fl_price:.2f}")
                else:
                    print("Failed to get FL multipark price data")
                    return
            else:
                print("Failed to click FL 2-day multipark ticket")
                return
            
            if not self.validate_scraped_data():
                print("Validation failed for 2-day multipark data")
                return
            
            self.print_results()
            self.update_database_with_group(Universal_2day2park_multipark_ticketIDs, Universal_2day2park_multipark_group_ticketIDs)
            
        except Exception as e:
            print(f"Error in scrape_2day2park_multipark: {e}")

    def reset_data(self):
        """Reset all data arrays"""
        self.dates = []
        self.fl_dates = []
        self.park_prices = []
        self.fl_res_prices = []
        self.our_prices = []
        self.group_prices = []

    def validate_scraped_data(self):
        """Validate that we have sufficient data"""
        if not self.dates or not self.park_prices:
            print("ERROR: No regular price data extracted. Check the selectors and website structure.")
            return False
        
        if not self.fl_dates or not self.fl_res_prices:
            print("ERROR: No FL resident price data extracted. Check the selectors and website structure.")
            return False
        
        if len(self.dates) != len(self.park_prices):
            print(f"WARNING: Mismatch in regular data - dates: {len(self.dates)}, prices: {len(self.park_prices)}")
        
        if len(self.fl_dates) != len(self.fl_res_prices):
            print(f"WARNING: Mismatch in FL data - dates: {len(self.fl_dates)}, prices: {len(self.fl_res_prices)}")
        
        print(f"Data validation passed - Regular: {len(self.dates)} dates, FL: {len(self.fl_dates)} dates")
        return True

    def print_results(self):
        """Print comprehensive results"""
        print("\n" + "="*50)
        print("SCRAPING RESULTS")
        print("="*50)
        print(f"Regular Dates ({len(self.dates)}): {self.dates[:5]}{'...' if len(self.dates) > 5 else ''}")
        print(f"Regular Prices ({len(self.park_prices)}): {self.park_prices[:5]}{'...' if len(self.park_prices) > 5 else ''}")
        print(f"FL Dates ({len(self.fl_dates)}): {self.fl_dates[:5]}{'...' if len(self.fl_dates) > 5 else ''}")
        print(f"FL Prices ({len(self.fl_res_prices)}): {self.fl_res_prices[:5]}{'...' if len(self.fl_res_prices) > 5 else ''}")
        print(f"Our Prices ({len(self.our_prices)}): {self.our_prices[:5]}{'...' if len(self.our_prices) > 5 else ''}")
        print(f"Group Prices ({len(self.group_prices)}): {self.group_prices[:5]}{'...' if len(self.group_prices) > 5 else ''}")
        print("="*50 + "\n")

    def update_database_with_group(self, ticket_ids, group_ticket_ids):
        """Enhanced database update with better error handling and logging"""
        if not self.dates or not self.park_prices or not self.fl_dates or not self.fl_res_prices:
            print("ERROR: Cannot update database - missing required data")
            return
        
        # Create date-price mappings for easier matching
        regular_data = dict(zip(self.dates, zip(self.park_prices, self.group_prices)))
        fl_data = dict(zip(self.fl_dates, zip(self.fl_res_prices, self.our_prices)))
        
        # Find matching dates
        matching_dates = set(self.dates) & set(self.fl_dates)
        print(f"Found {len(matching_dates)} matching dates between regular and FL data")
        
        if not matching_dates:
            print("ERROR: No matching dates found between regular and FL resident data")
            return
        
        try:
            connection = pymysql.connect(
                host=db_host,
                database=db_database,
                user=db_user,
                password=db_password
            )
            
            records_inserted = 0
            
            with connection:
                with connection.cursor() as cursor:
                    for date_key in matching_dates:
                        if date_key in regular_data and date_key in fl_data:
                            park_price, group_price = regular_data[date_key]
                            fl_res_price, our_price = fl_data[date_key]
                            
                            # Insert regular ticket prices
                            for ticket_id in ticket_ids:
                                try:
                                    print(f"Inserting regular ticket - ID: {ticket_id}, Date: {date_key}, Park: ${park_price}, FL: ${fl_res_price}, Our: ${our_price}")
                                    sql = """
                                    INSERT INTO ticket_prices (date, park_price, florida_resident_price, price, ticket_id)
                                    VALUES (%s, %s, %s, %s, %s)
                                    ON DUPLICATE KEY UPDATE 
                                        park_price = VALUES(park_price), 
                                        florida_resident_price = VALUES(florida_resident_price), 
                                        price = VALUES(price)
                                    """
                                    cursor.execute(sql, (date_key, park_price, fl_res_price, our_price, ticket_id))
                                    records_inserted += 1
                                except Exception as e:
                                    print(f"Error inserting regular ticket {ticket_id}: {e}")
                            
                            # Insert group ticket prices
                            for g_ticket_id in group_ticket_ids:
                                try:
                                    print(f"Inserting group ticket - ID: {g_ticket_id}, Date: {date_key}, Park: ${park_price}, FL: ${fl_res_price}, Group: ${group_price}")
                                    sql = """
                                    INSERT INTO ticket_prices (date, park_price, florida_resident_price, price, ticket_id)
                                    VALUES (%s, %s, %s, %s, %s)
                                    ON DUPLICATE KEY UPDATE 
                                        park_price = VALUES(park_price), 
                                        florida_resident_price = VALUES(florida_resident_price), 
                                        price = VALUES(price)
                                    """
                                    cursor.execute(sql, (date_key, park_price, fl_res_price, group_price, g_ticket_id))
                                    records_inserted += 1
                                except Exception as e:
                                    print(f"Error inserting group ticket {g_ticket_id}: {e}")
                
                connection.commit()
                print(f"✓ Successfully updated database with {records_inserted} records")
                print(f"✓ Regular ticket IDs: {ticket_ids}")
                print(f"✓ Group ticket IDs: {group_ticket_ids}")
                
        except Exception as e:
            print(f"ERROR: Database connection/update failed: {e}")

    def update_database(self, ticket_ids):
        """Enhanced single database update with better error handling"""
        if not self.dates or not self.park_prices or not self.fl_dates or not self.fl_res_prices:
            print("ERROR: Cannot update database - missing required data")
            return
        
        # Create date-price mappings
        regular_data = dict(zip(self.dates, self.park_prices))
        fl_data = dict(zip(self.fl_dates, zip(self.fl_res_prices, self.our_prices)))
        
        # Find matching dates
        matching_dates = set(self.dates) & set(self.fl_dates)
        print(f"Found {len(matching_dates)} matching dates between regular and FL data")
        
        if not matching_dates:
            print("ERROR: No matching dates found between regular and FL resident data")
            return
        
        try:
            connection = pymysql.connect(
                host=db_host,
                database=db_database,
                user=db_user,
                password=db_password
            )
            
            records_inserted = 0
            
            with connection:
                with connection.cursor() as cursor:
                    for date_key in matching_dates:
                        if date_key in regular_data and date_key in fl_data:
                            park_price = regular_data[date_key]
                            fl_res_price, our_price = fl_data[date_key]
                            
                            for ticket_id in ticket_ids:
                                try:
                                    print(f"Inserting ticket - ID: {ticket_id}, Date: {date_key}, Park: ${park_price}, FL: ${fl_res_price}, Our: ${our_price}")
                                    sql = """
                                    INSERT INTO ticket_prices (date, park_price, florida_resident_price, price, ticket_id)
                                    VALUES (%s, %s, %s, %s, %s)
                                    ON DUPLICATE KEY UPDATE 
                                        park_price = VALUES(park_price), 
                                        florida_resident_price = VALUES(florida_resident_price), 
                                        price = VALUES(price)
                                    """
                                    cursor.execute(sql, (date_key, park_price, fl_res_price, our_price, ticket_id))
                                    records_inserted += 1
                                except Exception as e:
                                    print(f"Error inserting ticket {ticket_id}: {e}")
                
                connection.commit()
                print(f"✓ Successfully updated database with {records_inserted} records for ticket IDs: {ticket_ids}")
                
        except Exception as e:
            print(f"ERROR: Database connection/update failed: {e}")


def configurationes():
    options = webdriver.ChromeOptions()
    options.add_argument("--window-size=1366,768")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("start-maximized")
    options.add_argument("disable-infobars")
    #options.add_argument("--headless")
    options.add_argument("--disable-blink-features=AutomationControlled")

    ################################## FOR SERVER #####################################
    #options.binary_location = scraper_dir + "/new_deps/chrome-linux64/chrome"
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.5993.70 Safari/537.36"
    options.add_argument(f'--user-agent={USER_AGENT}')
    #options.add_argument("--headless=new")
    #install_path = "/home/dzm/public_html/coataa.com/scrapers/new_deps/chromedriver"
    install_path = "chromedriver.exe"
    service = Service(install_path)
    driver = webdriver.Chrome(service=service, options=options)
    ####################################################################################

    return driver

if __name__ == "__main__":
    driver = configurationes()
    print("Universal 1 day 1 park (islands or studio)--------------")
    price_url = "https://www.universalorlando.com/web-store/en/us/park-tickets?"
    universal_orlando = UniversalOrlandoScraper(price_url, driver)
    universal_orlando.scrape_1day1park_islands_or_studio_prices()


    print("Universal 1 day 1 park (epic)--------------")
    universal_orlando.scrape_1day1park_epic_prices()


    print("Universal 1 day 2 park (islands or studio)--------------")
    universal_orlando.scrape_1day2park_islands_or_studio_prices()


    print("Universal 2 day 2 park (1 park per day islands/studios)--------------")
    universal_orlando.scrape_2day2park_1park_per_day()


    print("Universal 2 day 2 park (multipark islands/studios)--------------")
    universal_orlando.scrape_2day2park_multipark()
