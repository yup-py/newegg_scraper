import asyncio
import json
import csv
import random
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

class NeweggScraperPro:
    def __init__(self, search_query, max_pages=3, category="Electronics"):
        self.search_query = search_query
        # Clean the query for the URL
        self.base_url = f"https://www.newegg.com/p/pl?d={search_query.replace(' ', '+')}"
        self.max_pages = max_pages
        self.category = category
        self.results = []
        self.seen_names = set()

    async def get_page_html(self, page, url, current_page):
        """Fetches page content using a resilient loading strategy."""
        
        # 1. LONG COOLDOWN: Every 10 pages, rest to avoid IP flagging
        if current_page > 1 and current_page % 10 == 1:
            wait_time = random.randint(20, 40)
            print(f"--- [Cooldown] Taking a {wait_time}s break to stay safe... ---")
            await asyncio.sleep(wait_time)

        # 2. SHORT DELAY: Mimic human reading time
        await asyncio.sleep(random.uniform(2, 4))
        
        try:
            # FIX: We use 'domcontentloaded' (much faster/stable) instead of 'networkidle'
            # Also increased the timeout to 60 seconds just in case
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            
            # Wait specifically for the products to appear on the screen
            await page.wait_for_selector(".item-cell", timeout=20000)
            return await page.content()
        except Exception as e:
            print(f"   [Notice] Page {current_page} timed out. Skipping or partial parsing...")
            return await page.content() # Return whatever loaded so far

    def parse_products(self, html):
        """Extracts product data and avoids duplicates."""
        soup = BeautifulSoup(html, "html.parser")
        items = soup.select(".item-cell")

        count_before = len(self.results)
        for item in items:
            try:
                name_el = item.select_one(".item-title")
                if not name_el: continue
                
                name = name_el.text.strip()
                if name in self.seen_names: continue 
                
                price_el = item.select_one(".price-current")
                price = price_el.text.strip() if price_el else "N/A"
                
                img_el = item.select_one(".item-img img")
                img_url = img_el["src"] if img_el else "N/A"
                
                desc_els = item.select(".item-features li")
                description = " | ".join([li.text.strip() for li in desc_els]) if desc_els else "No description"

                self.results.append({
                    "product_name": name,
                    "price": price,
                    "image_url": img_url,
                    "category": self.category,
                    "description": description
                })
                self.seen_names.add(name)
            except:
                continue
        
        return len(self.results) - count_before

    async def run(self):
        async with async_playwright() as p:
            print(f"\n--- Starting Scrape: {self.search_query} ---")
            
            # Use headless=True for speed, or headless=False to watch the browser work
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0"
            )
            page = await context.new_page()

            for i in range(1, self.max_pages + 1):
                print(f"Scraping Page {i}/{self.max_pages}...")
                url = f"{self.base_url}&page={i}"
                
                html = await self.get_page_html(page, url, i)
                new_items = self.parse_products(html)
                print(f"   -> Successfully captured {new_items} unique products.")

            await browser.close()
            self.save_data()

    def save_data(self):
        """Saves results to both CSV and JSON."""
        if not self.results:
            print("No data collected.")
            return

        filename = self.search_query.replace(" ", "_").lower()
        
        # CSV Export
        with open(f"{filename}.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.results[0].keys())
            writer.writeheader()
            writer.writerows(self.results)

        # JSON Export
        with open(f"{filename}.json", "w", encoding="utf-8") as f:
            json.dump(self.results, f, indent=4)
        
        print(f"\nSUCCESS: {len(self.results)} products saved to {filename}.csv")

if __name__ == "__main__":
    print("=== Newegg Professional Scraper Tool ===")
    query = input("Enter product to search: ")
    try:
        pages = int(input("How many pages to scrape? "))
    except ValueError:
        pages = 1
        
    category = input("Category Label (default: Electronics): ") or "Electronics"
    
    scraper = NeweggScraperPro(query, max_pages=pages, category=category)
    asyncio.run(scraper.run())