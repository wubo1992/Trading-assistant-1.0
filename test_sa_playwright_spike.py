import asyncio
from playwright.async_api import async_playwright
import time

async def test_sa():
    print("Starting Playwright test...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        
        print("Navigating to AAPL analysis page...")
        try:
            response = await page.goto("https://seekingalpha.com/symbol/AAPL/analysis", timeout=30000)
            print(f"Status: {response.status if response else 'Unknown'}")
            
            # Wait for content to load or Cloudflare challenge
            await page.wait_for_timeout(5000)
            
            title = await page.title()
            print(f"Page Title: {title}")
            
            content = await page.content()
            
            if "Just a moment..." in title or "Cloudflare" in content:
                print("BLOCKED: Hit Cloudflare anti-bot page.")
            elif "Sign In" in content and "to read this article" in content:
                print("BLOCKED: Hit Paywall/Sign In prompt.")
            else:
                print("SUCCESS: Looks like we got the page content.")
                # Try to extract an article title
                articles = await page.query_selector_all("article h3")
                print(f"Found {len(articles)} article headers.")
                for i, a in enumerate(articles[:3]):
                    text = await a.inner_text()
                    print(f"  Article {i+1}: {text}")
                    
        except Exception as e:
            print(f"Error during navigation: {e}")
            
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(test_sa())
