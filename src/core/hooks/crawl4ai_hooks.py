class Crawl4AIHooks:
    """A class-based approach to manage Crawl4AI hooks"""
    
    @staticmethod
    async def before_retrieve_html(page, context, **kwargs):
        """
        Universal hook that scrolls to bottom of page before capturing HTML
        This ensures all dynamic content is loaded for any website.
        """
        print("[HOOK] before_retrieve_html triggered")

        try:
            await page.evaluate(
                """
                async () => {
                    let totalHeight = 0;
                    const distance = 500;
                    while (totalHeight < document.body.scrollHeight) {
                        window.scrollBy(0, distance);
                        totalHeight += distance;
                        await new Promise(r => setTimeout(r, 300));
                    }
                }
                """
            )
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
            await page.wait_for_timeout(3000)
            
            # Store the actual browser URL by injecting a meta tag
            actual_url = page.url
            print(f"[HOOK] current url: {actual_url}")
            
            # Inject meta tag with the actual URL so we can extract it later
            await page.evaluate(f"""
                const meta = document.createElement('meta');
                meta.name = 'actual-crawled-url';
                meta.content = '{actual_url}';
                document.head.appendChild(meta);
            """)
            
            print("[HOOK] Scrolling completed and waited before capturing HTML")

        except Exception as e:
            print(f"[HOOK ERROR] before_retrieve_html failed: {e}")

        return page