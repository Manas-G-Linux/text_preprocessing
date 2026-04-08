"""
Amazon Product Review Scraper
Scrapes reviews from a product page, handles dynamic loading,
captures screenshots, and exports clean data to CSV.
"""

import csv
import time
import re
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    TimeoutException, 
    NoSuchElementException,
    StaleElementReferenceException
)
from webdriver_manager.chrome import ChromeDriverManager


class AmazonReviewScraper:
    """Scrapes product reviews from Amazon with dynamic content handling."""
    
    def __init__(self, headless: bool = False):
        """Initialize the scraper with Chrome WebDriver."""
        self.options = Options()
        if headless:
            self.options.add_argument("--headless")
        
        # Use the installed Chrome binary and container-safe launch flags
        self.options.binary_location = "/usr/bin/google-chrome"
        self.options.add_argument("--no-sandbox")
        self.options.add_argument("--disable-dev-shm-usage")
        self.options.add_argument("--disable-gpu")

        # Standard browser settings to avoid detection
        self.options.add_argument("--disable-blink-features=AutomationControlled")
        self.options.add_argument("--window-size=1920,1080")
        self.options.add_argument("--disable-notifications")
        self.options.add_argument("--lang=en-US")
        self.options.add_experimental_option("excludeSwitches", ["enable-automation"])
        
        self.driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=self.options
        )
        self.driver.implicitly_wait(10)
        self.reviews = []
        
    def clean_text(self, text: str) -> str:
        """Clean and normalize review text."""
        if not text:
            return ""
        # Remove extra whitespace and newlines
        text = re.sub(r'\s+', ' ', text)
        # Remove special characters but keep punctuation
        text = re.sub(r'[^\w\s.,!?\'"-]', '', text)
        return text.strip()
    
    def scroll_to_element(self, element):
        """Scroll to bring an element into view."""
        self.driver.execute_script(
            "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
            element
        )
        time.sleep(1)
    
    def take_screenshot(self, filename: str = None):
        """Take a screenshot of the current page."""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"reviews_screenshot_{timestamp}.png"
        self.driver.save_screenshot(filename)
        print(f"Screenshot saved: {filename}")
        return filename
    
    def handle_dynamic_content(self, scroll_pause: float = 2.0):
        """Handle dynamically loaded content by scrolling."""
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        
        while True:
            # Scroll down
            self.driver.execute_script("window.scrollBy(0, 800);")
            time.sleep(scroll_pause)
            
            # Calculate new scroll height
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            
            if new_height == last_height:
                break
            last_height = new_height

    def find_review_elements(self):
        """Find review containers, preferring the US top reviews section."""
        try:
            review_section = self.driver.find_element(By.XPATH,
                "//*[contains(normalize-space(.), 'Top reviews from the United States')]/ancestor::div[.//div[@data-hook='review']][1]"
            )
            review_elements = review_section.find_elements(By.XPATH,
                ".//div[@data-hook='review'] | .//div[contains(@class, 'review') and .//span[@data-hook='review-body']]"
            )
            print(f"Found {len(review_elements)} review elements in US top reviews section")
            if review_elements:
                return review_elements
        except NoSuchElementException:
            print("US top reviews section not found or has no reviews")

        # Fallback to general search
        review_elements = self.driver.find_elements(By.XPATH,
            "//div[@data-hook='review'] | //div[contains(@class, 'review') and .//span[@data-hook='review-body']]"
        )
        print(f"Found {len(review_elements)} review elements in general search")
        return review_elements

    def scrape_amazon_reviews(self, product_url: str, min_reviews: int = 100) -> list:
        """
        Scrape reviews from an Amazon product page.
        
        Args:
            product_url: URL of the Amazon product
            min_reviews: Minimum number of reviews to collect
            
        Returns:
            List of dictionaries containing review data
        """
        print(f"Navigating to product page...")
        self.driver.get(product_url)
        time.sleep(3)
        
        # Handle potential "Continue Shopping" button (bot detection)
        try:
            continue_button = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, 
                    "//button[contains(text(), 'Continue shopping')] | "
                    "//a[contains(text(), 'Continue shopping')] | "
                    "//input[@value='Continue shopping']"
                ))
            )
            continue_button.click()
            time.sleep(2)
            print("Clicked 'Continue shopping' button")
            # Take screenshot after clicking
            self.take_screenshot("debug_after_continue.png")
        except TimeoutException:
            print("No 'Continue shopping' button found")
        
        # Debug: Print current URL and page title
        print(f"Current URL: {self.driver.current_url}")
        print(f"Page title: {self.driver.title}")
        
        # Take debug screenshot
        self.take_screenshot("debug_page_load.png")
        
        # Save page source for debugging
        with open("debug_page_source.html", "w", encoding="utf-8") as f:
            f.write(self.driver.page_source)
        print("Saved page source to debug_page_source.html")
        
        # Check for reviews section
        try:
            us_reviews_header = self.driver.find_element(By.XPATH, "//*[contains(normalize-space(.), 'Top reviews from the United States')]")
            print("Found 'Top reviews from the United States' section")
            # Scroll to it
            self.scroll_to_element(us_reviews_header)
            time.sleep(2)
            
            # Wait for reviews to load
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//li[contains(@class, 'review')]"))
                )
                print("Reviews loaded")
            except TimeoutException:
                print("Reviews did not load within timeout")
            
            # Take screenshot
            self.take_screenshot("reviews_section_screenshot.png")
            
            # Click "See all reviews" link within the section
            try:
                see_all_link = us_reviews_header.find_element(By.XPATH, "following::a[contains(text(), 'See all reviews')]")
                see_all_link.click()
                time.sleep(5)
                self.take_screenshot("after_see_all_reviews.png")
                print("Clicked 'See all reviews' within section and took screenshot")
            except NoSuchElementException:
                print("'See all reviews' link not found within section")
            
            # Extract all text from the reviews section
            try:
                # Find all review elements in the section
                review_elements = us_reviews_header.find_elements(By.XPATH, "//li[contains(@class, 'review')]")
                print(f"Found {len(review_elements)} review elements")
                if review_elements:
                    # Save each review to a separate row
                    with open("amazon_reviews.csv", "w", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerow(["review_text"])
                        for elem in review_elements:
                            review_text = elem.text.strip()
                            if review_text:
                                writer.writerow([review_text])
                    print(f"Saved {len(review_elements)} reviews to amazon_reviews.csv")
                    return []  # Done, no need to scrape further
                else:
                    print("No review elements found")
            except Exception as e:
                print(f"Error extracting reviews text: {e}")
                
        except NoSuchElementException:
            print("'Top reviews from the United States' section not found")
            # Try alternative text
            try:
                alt_header = self.driver.find_element(By.XPATH, "//*[contains(normalize-space(.), 'Top reviews from United States')]")
                print("Found 'Top reviews from United States' section (without 'the')")
                self.scroll_to_element(alt_header)
                time.sleep(2)
                
                # Take screenshot
                self.take_screenshot("reviews_section_screenshot.png")
                
                # Click "See all reviews" within the section
                try:
                    see_all_link = alt_header.find_element(By.XPATH, "following::a[contains(text(), 'See all reviews')]")
                    see_all_link.click()
                    time.sleep(5)
                    self.take_screenshot("after_see_all_reviews.png")
                    print("Clicked 'See all reviews' within section and took screenshot")
                except NoSuchElementException:
                    print("'See all reviews' link not found within section")
                
                # Extract text
                try:
                    review_elements = alt_header.find_elements(By.XPATH, "//li[contains(@class, 'review')]")
                    print(f"Found {len(review_elements)} review elements")
                    if review_elements:
                        # Save each review to a separate row
                        with open("amazon_reviews.csv", "w", newline="", encoding="utf-8") as f:
                            writer = csv.writer(f)
                            writer.writerow(["review_text"])
                            for elem in review_elements:
                                review_text = elem.text.strip()
                                if review_text:
                                    writer.writerow([review_text])
                        print(f"Saved {len(review_elements)} reviews to amazon_reviews.csv")
                        return []
                    else:
                        print("No review elements found")
                except Exception as e:
                    print(f"Error extracting reviews text: {e}")
                    
            except NoSuchElementException:
                print("No top reviews section found")
        
        # Try to find and click "See all reviews" link
        try:
            see_all_reviews = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, 
                    "//a[contains(@data-hook, 'see-all-reviews-link')] | "
                    "//a[contains(text(), 'See all reviews')] | "
                    "//a[contains(text(), 'see all reviews')]"
                ))
            )
            self.scroll_to_element(see_all_reviews)
            
            # Take screenshot with reviews visible
            print("Taking screenshot of reviews section...")
            self.take_screenshot("reviews_section_screenshot.png")
            
            # Click "See all reviews" link
            see_all_reviews.click()
            time.sleep(5)
            self.take_screenshot("after_see_all_reviews.png")
            print("Clicked 'See all reviews', waited 5 seconds, took screenshot")
            
            # Extract all reviews text from the page
            try:
                review_elements = self.driver.find_elements(By.XPATH, "//li[contains(@class, 'review')]")
                reviews_text = "\n\n".join([elem.text for elem in review_elements])
                if reviews_text:
                    with open("amazon_reviews.csv", "w", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerow(["reviews_text"])
                        writer.writerow([reviews_text])
                    print("Saved all reviews text to amazon_reviews.csv")
                    return []  # Done
                else:
                    print("No review text found")
            except Exception as e:
                print(f"Error extracting reviews text: {e}")
        except TimeoutException:
            print("Could not find 'See all reviews' link, trying alternative approach...")
            # Navigate directly to reviews page
            if "/dp/" in product_url:
                asin = product_url.split("/dp/")[1].split("/")[0].split("?")[0]
                reviews_url = f"https://www.amazon.com/product-reviews/{asin}"
                self.driver.get(reviews_url)
                time.sleep(3)
        
        page_count = 0
        max_pages = 20  # Safety limit
        
        while len(self.reviews) < min_reviews and page_count < max_pages:
            page_count += 1
            print(f"Scraping page {page_count}... (collected {len(self.reviews)} reviews)")
            
            # Handle dynamic content loading
            self.handle_dynamic_content(scroll_pause=1.5)
            
            # Wait for reviews or the US top reviews section to appear
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.XPATH,
                        "//div[@data-hook='review'] | "
                        "//*[contains(normalize-space(.), 'Top reviews from the United States')]"
                    ))
                )
            except TimeoutException:
                print("No reviews found on this page.")
                break

            print("Calling find_review_elements()")
            review_elements = self.find_review_elements()
            if not review_elements:
                print("No reviews found on this page.")
                break
            
            # Extract review data
            for element in review_elements:
                try:
                    # Get review text
                    review_body = element.find_element(By.XPATH,
                        ".//span[@data-hook='review-body']//span | "
                        ".//span[@data-hook='review-body']"
                    )
                    review_text = self.clean_text(review_body.text)
                    
                    if not review_text or len(review_text) < 10:
                        continue
                    
                    # Get rating (optional)
                    try:
                        rating_element = element.find_element(By.XPATH,
                            ".//i[contains(@data-hook, 'review-star-rating')] | "
                            ".//i[contains(@class, 'review-rating')]"
                        )
                        rating_text = rating_element.get_attribute("class")
                        rating = re.search(r'a-star-(\d)', rating_text)
                        rating = int(rating.group(1)) if rating else None
                    except NoSuchElementException:
                        rating = None
                    
                    # Get review title (optional)
                    try:
                        title_element = element.find_element(By.XPATH,
                            ".//a[@data-hook='review-title']//span | "
                            ".//span[@data-hook='review-title']"
                        )
                        title = self.clean_text(title_element.text)
                    except NoSuchElementException:
                        title = ""
                    
                    # Get review date (optional)
                    try:
                        date_element = element.find_element(By.XPATH,
                            ".//span[@data-hook='review-date']"
                        )
                        date = self.clean_text(date_element.text)
                    except NoSuchElementException:
                        date = ""
                    
                    # Avoid duplicates
                    if not any(r['review_text'] == review_text for r in self.reviews):
                        self.reviews.append({
                            'review_text': review_text,
                            'rating': rating,
                            'title': title,
                            'date': date
                        })
                        
                except (NoSuchElementException, StaleElementReferenceException):
                    continue
            
            # Try to go to next page
            try:
                next_button = self.driver.find_element(By.XPATH,
                    "//li[@class='a-last']/a | "
                    "//a[contains(text(), 'Next page')]"
                )
                if 'a-disabled' in next_button.get_attribute('class') or '':
                    print("Reached last page of reviews.")
                    break
                    
                self.scroll_to_element(next_button)
                next_button.click()
                time.sleep(3)
                
            except NoSuchElementException:
                print("No more pages available.")
                break
        
        print(f"Total reviews collected: {len(self.reviews)}")
        return self.reviews
    
    def save_to_csv(self, filename: str = "product_reviews.csv"):
        """Save collected reviews to a CSV file."""
        if not self.reviews:
            print("No reviews to save.")
            return
        
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            fieldnames = ['review_text', 'rating', 'title', 'date']
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(self.reviews)
        
        print(f"Saved {len(self.reviews)} reviews to {filename}")
    
    def close(self):
        """Close the browser."""
        self.driver.quit()


def main():
    """Main execution function."""
    
    # Example: Popular product with many reviews (wireless earbuds)
    # Using a product category that typically has 100+ reviews
    PRODUCT_URL = "https://www.amazon.com/dp/B09JQL3NWT"  # Example ASIN
    
    # Alternative: You can also use Flipkart
    # FLIPKART_URL = "[flipkart.com](https://www.flipkart.com/product-name/product-reviews/)"
    
    scraper = AmazonReviewScraper(headless=True)  # Run headless in container environments

    try:
        print("=" * 60)
        print("Amazon Product Review Scraper")
        print("=" * 60)
        
        # Scrape reviews (minimum 100)
        reviews = scraper.scrape_amazon_reviews(
            product_url=PRODUCT_URL,
            min_reviews=100
        )
        
        # Save to CSV
        scraper.save_to_csv("amazon_reviews.csv")
        
        # Display sample of collected data
        print("\n" + "=" * 60)
        print("Sample Reviews (first 100):")
        print("=" * 60)
        for i, review in enumerate(reviews[:100], 1):
            print(f"\n--- Review {i} ---")
            print(f"Rating: {review['rating']}/5" if review['rating'] else "Rating: N/A")
            print(f"Title: {review['title'][:50]}..." if review['title'] else "")
            print(f"Text: {review['review_text'][:200]}...")
            
    except Exception as e:
        print(f"Error occurred: {e}")
        # Take screenshot on error for debugging
        scraper.take_screenshot("error_screenshot.png")
        
    finally:
        scraper.close()


if __name__ == "__main__":
    main()
