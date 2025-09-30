import scrapy
from scrapy.crawler import CrawlerProcess
import re
import json
import os
from datetime import datetime


class FincaraizSpider(scrapy.Spider):
    name = "fincaraiz"

    def __init__(self, location="envigado", output_file=None, scrape_details=False, *args, **kwargs):
        super(FincaraizSpider, self).__init__(*args, **kwargs)
        self.location = location
        self.output_file = output_file
        self.scrape_details = scrape_details
        self.existing_urls = set()
        self.scrape_date = datetime.now().strftime('%Y-%m-%d')

        # Load existing listings to avoid duplicates
        if output_file and os.path.exists(output_file):
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    self.existing_urls = {item['listing_url'] for item in existing_data}
                    self.logger.info(f"Loaded {len(self.existing_urls)} existing listings from {output_file}")
            except Exception as e:
                self.logger.warning(f"Could not load existing file: {e}")

        self.start_urls = [f"https://www.fincaraiz.com.co/arriendo/{location}"]

    def parse(self, response):
        """Extract property listings and follow pagination"""

        # Extract all property listing links
        listing_links = response.css('a.lc-data::attr(href)').getall()

        # Yield each listing URL (skip duplicates)
        new_count = 0
        for link in listing_links:
            full_url = response.urljoin(link)
            if full_url not in self.existing_urls:
                self.existing_urls.add(full_url)
                new_count += 1

                if self.scrape_details:
                    # Request detail page to extract JSON-LD data
                    yield scrapy.Request(
                        full_url,
                        callback=self.parse_detail,
                        meta={'listing_url': full_url}
                    )
                else:
                    # Just yield the URL with scrape date
                    yield {
                        'listing_url': full_url,
                        'location': self.location,
                        'scrape_date': self.scrape_date
                    }

        self.logger.info(f"Found {len(listing_links)} listings on page {response.url} ({new_count} new)")

        # Extract current page number from URL
        current_page = 1
        page_match = re.search(r'/pagina(\d+)', response.url)
        if page_match:
            current_page = int(page_match.group(1))

        # Check if there are more pages by looking for pagination items
        # Get all pagination item links (numbered pages)
        pagination_items = response.css('li.ant-pagination-item a::attr(href)').getall()

        # If we found listings and there are pagination items, try next page
        if listing_links and pagination_items:
            next_page = current_page + 1
            # Construct next page URL
            if current_page == 1:
                # First page might redirect, so we need to use the actual URL structure
                base_url = response.url.rstrip('/')
                next_page_url = f"{base_url}/pagina{next_page}"
            else:
                # Replace current page number with next
                next_page_url = re.sub(r'/pagina\d+', f'/pagina{next_page}', response.url)

            self.logger.info(f"Following next page {next_page}: {next_page_url}")
            yield scrapy.Request(next_page_url, callback=self.parse)
        else:
            self.logger.info("No more pages to scrape")

    def parse_detail(self, response):
        """Extract detailed information from JSON-LD script tag and HTML"""

        listing_url = response.meta['listing_url']

        # Extract JSON-LD data from script tag
        json_ld_scripts = response.css('script[type="application/ld+json"]::text').getall()

        listing_data = {
            'listing_url': listing_url,
            'location': self.location,
            'scrape_date': self.scrape_date,
        }

        # Parse JSON-LD data
        for script_content in json_ld_scripts:
            try:
                data = json.loads(script_content)

                # Extract data based on @type
                if data.get('@type') == 'RentAction':
                    # Price information
                    if 'priceSpecification' in data:
                        price_spec = data['priceSpecification']
                        listing_data['price'] = price_spec.get('price')
                        listing_data['currency'] = price_spec.get('priceCurrency')

                    # Landlord information
                    if 'landlord' in data:
                        landlord = data['landlord']
                        listing_data['landlord_name'] = landlord.get('name')
                        listing_data['landlord_address'] = landlord.get('address')

                    # Property information
                    if 'object' in data:
                        prop = data['object']
                        listing_data['property_type'] = prop.get('@type')
                        listing_data['property_address'] = prop.get('address')

                        # Geographic coordinates
                        if 'geo' in prop:
                            geo = prop['geo']
                            listing_data['latitude'] = geo.get('latitude')
                            listing_data['longitude'] = geo.get('longitude')

                    # Basic info
                    listing_data['title'] = data.get('name')
                    listing_data['description'] = data.get('description')
                    listing_data['image'] = data.get('image')

                    break  # Found the RentAction data, no need to continue

            except json.JSONDecodeError as e:
                self.logger.warning(f"Failed to parse JSON-LD for {listing_url}: {e}")
                continue

        # Extract additional data from HTML

        # Extract property code (Código Fincaraíz)
        property_code = response.css('span::text').re_first(r'Código Fincaraíz:\s*(\d+)')
        if property_code:
            listing_data['property_code'] = property_code

        # Extract main location
        main_location = response.css('.property-location-tag p.body::text').get()
        if main_location:
            listing_data['main_location'] = main_location.strip()

        # Extract typology data (bedrooms, bathrooms, area)
        typology_items = response.css('.property-typology-tag .typology-item-container')
        for item in typology_items:
            text = item.css('span::text').get()
            if text and 'Hab' in text:
                listing_data['bedrooms'] = text.split()[0]
            elif text and 'Baño' in text:
                listing_data['bathrooms'] = text.split()[0]
            elif text and 'm²' in text:
                listing_data['area_m2'] = text.split()[0]

        # Extract technical sheet details
        technical_rows = response.css('.technical-sheet .ant-row')
        for row in technical_rows:
            # Get all span texts, the label is typically the second one (first is bullet)
            span_texts = row.css('.ant-space-item span.ant-typography::text').getall()
            value = row.css('strong::text').get()

            # The actual label is usually the last span text (after the bullet)
            if span_texts and value:
                label = span_texts[-1].strip()  # Take the last span (the actual label)
                value = value.strip()

                # Map labels to fields
                if 'Tipo de Inmueble' in label:
                    listing_data['property_type_detail'] = value
                elif 'Estado' in label:
                    listing_data['property_status'] = value
                elif 'Baños' in label:
                    listing_data['bathrooms_detail'] = value
                elif 'Área Construida' in label:
                    listing_data['built_area'] = value
                elif 'Antigüedad' in label:
                    listing_data['age'] = value
                elif 'Habitaciones' in label:
                    listing_data['bedrooms_detail'] = value
                elif 'Parqueaderos' in label:
                    listing_data['parking_spaces'] = value
                elif 'Área Privada' in label:
                    listing_data['private_area'] = value
                elif 'Estrato' in label:
                    listing_data['stratum'] = value
                elif 'Piso N' in label:
                    listing_data['floor_number'] = value

        # Extract amenities/facilities
        amenities = response.css('.CO-facility-batch span.ant-typography::text').getall()
        if amenities:
            listing_data['amenities'] = [a.strip() for a in amenities if a.strip()]

        # Extract full description
        full_description = response.css('.property-description span::text').get()
        if full_description:
            listing_data['full_description'] = full_description.strip()

        # Extract agency/owner name from form
        agency_name = response.css('.owner-name-text::text').get()
        if agency_name:
            listing_data['agency_name'] = agency_name.strip()

        yield listing_data


def run_spider(location="envigado", output_file=None, scrape_details=False):
    """
    Run the spider with specified location

    Args:
        location: The location to scrape (e.g., 'envigado', 'medellin', 'bogota')
        output_file: Optional output file path (JSON format)
        scrape_details: If True, scrape detailed info from each listing page (slower)
    """
    # Load existing data to merge with new data
    existing_data = []
    if output_file and os.path.exists(output_file):
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                existing_data = json.load(f)
            print(f"Found {len(existing_data)} existing listings in {output_file}")
        except Exception as e:
            print(f"Warning: Could not load existing file: {e}")

    settings = {
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'ROBOTSTXT_OBEY': True,
        'CONCURRENT_REQUESTS': 2,  # Reduced to avoid bot detection
        'DOWNLOAD_DELAY': 3,  # 3 seconds delay between requests
        'RANDOMIZE_DOWNLOAD_DELAY': True,  # Add random delay
        'COOKIES_ENABLED': True,
        'HTTPCACHE_ENABLED': False,
    }

    if output_file:
        settings['FEEDS'] = {
            output_file: {
                'format': 'json',
                'encoding': 'utf-8',
                'overwrite': False,  # Don't overwrite, we'll merge manually
                'indent': 2,
            }
        }

    process = CrawlerProcess(settings=settings)
    process.crawl(FincaraizSpider, location=location, output_file=output_file, scrape_details=scrape_details)
    process.start()

    # Merge with existing data if needed
    if output_file and os.path.exists(output_file) and existing_data:
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                new_data = json.load(f)

            # Combine and deduplicate
            all_urls = {item['listing_url']: item for item in existing_data}
            for item in new_data:
                all_urls[item['listing_url']] = item

            # Write merged data
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(list(all_urls.values()), f, indent=2, ensure_ascii=False)

            print(f"\nMerged data: {len(all_urls)} total unique listings")
        except Exception as e:
            print(f"Warning: Could not merge data: {e}")


if __name__ == "__main__":
    import sys

    # Default location
    location = "envigado"
    output_file = "listings.json"
    scrape_details = False

    # Parse command line arguments
    if len(sys.argv) > 1:
        location = sys.argv[1]
    if len(sys.argv) > 2:
        output_file = sys.argv[2]
    if len(sys.argv) > 3 and sys.argv[3].lower() in ['true', 'yes', '1', 'details']:
        scrape_details = True

    print(f"Starting scraper for location: {location}")
    print(f"Output file: {output_file}")
    print(f"Scrape details: {scrape_details}")

    run_spider(location=location, output_file=output_file, scrape_details=scrape_details)