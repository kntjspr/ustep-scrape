#!/usr/bin/env python3
"""
ustep calendar events scraper
grabs sesskey after login and fetches calendar events from the past 14 days
"""

import os
import re
import json
import time
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv
from selenium import webdriver

load_dotenv()
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def get_unix_time_14_days_ago():
    """calculate unix timestamp for 14 days ago"""
    fourteen_days_ago = datetime.now() - timedelta(days=14)
    return int(fourteen_days_ago.timestamp())


def scrape_ustep_calendar(username: str, password: str) -> dict:
    """
    login to ustep, grab sesskey, and fetch calendar events
    
    args:
        username: ustep username
        password: ustep password
    
    returns:
        json response from calendar api
    """
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    
    driver = webdriver.Chrome(options=options)
    wait = WebDriverWait(driver, 10)
    
    try:
        # navigate login
        driver.get("https://ustep.ustp.edu.ph/login/index.php?loginredirect=1")
        
        # fill in cred
        username_field = wait.until(
            EC.presence_of_element_located((By.XPATH, '//*[@id="username"]'))
        )
        username_field.send_keys(username)
        
        password_field = driver.find_element(By.XPATH, '//*[@id="password"]')
        password_field.send_keys(password)
        
        # click login
        login_btn = driver.find_element(By.XPATH, '//*[@id="loginbtn"]')
        login_btn.click()
        
        # wait for page to load after login
        time.sleep(2)
        
        # err hnadling
        try:
            error_element = driver.find_element(By.XPATH, '//*[@id="loginerrormessage"]')
            if error_element.is_displayed():
                raise ValueError(f"login failed: {error_element.text}")
        except Exception as e:
            if "login failed" in str(e):
                raise
            # element not found means no error, we're good
        
        # extract sesskey from page source
        page_source = driver.page_source
        sesskey_match = re.search(r'name="sesskey"\s+value="([^"]+)"', page_source)
        
        if not sesskey_match:
            raise ValueError("couldn't find sesskey in page source")
        
        sesskey = sesskey_match.group(1)
        print(f"extracted sesskey: {sesskey}")
        
        # grab cookies for the request
        cookies = {cookie['name']: cookie['value'] for cookie in driver.get_cookies()}
        
        # calculate unix time 14 days ago
        unix_time = get_unix_time_14_days_ago()
        print(f"unix time (14 days ago): {unix_time}")
        
        # prepare the api request
        api_url = f"https://ustep.ustp.edu.ph/lib/ajax/service.php?sesskey={sesskey}&info=core_calendar_get_action_events_by_timesort"
        
        payload = [{
            "index": 0,
            "methodname": "core_calendar_get_action_events_by_timesort",
            "args": {
                "limitnum": 6,
                "timesortfrom": unix_time,
                "limittononsuspendedevents": True
            }
        }]
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest"
        }
        
        # send the post request with session cookies
        response = requests.post(
            api_url,
            json=payload,
            headers=headers,
            cookies=cookies
        )
        
        response.raise_for_status()
        result = response.json()
        
        return result
        
    finally:
        driver.quit()


def main():
    username = os.environ.get("USTEP_USERNAME")
    password = os.environ.get("USTEP_PASSWORD")
    
    missing = []
    if not username:
        missing.append("USTEP_USERNAME")
    if not password:
        missing.append("USTEP_PASSWORD")
    
    if missing:
        print(f"missing env vars: {', '.join(missing)}")
        print("copy .env.example to .env and fill in your creds")
        exit(1)
    
    try:
        result = scrape_ustep_calendar(username, password)
        print("\ncalendar events response:")
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"error: {e}")


if __name__ == "__main__":
    main()
