# Fincaraiz Scraper

A Python web scraper for extracting property listings from fincaraiz.com.co using Scrapy.

## Features

- **Automatic pagination** - Scrapes all pages of listings automatically
- **Slow & polite** - 3-second delay + randomization to avoid bot detection
- **Duplicate detection** - Avoids re-scraping existing listings
- **Location-based** - Configurable location parameter (envigado, medellin, bogota, etc.)
- **Scrape date tracking** - Automatically adds the date each listing was scraped
- **Detailed extraction** - Optional mode to extract full property details from JSON-LD data
- **JSON output** - Saves results in clean JSON format

## Installation

```bash
# Dependencies are already in pyproject.toml
uv sync
```

## Usage

### Two Modes of Operation

#### 1. Fast Mode (URLs only)
Just scrape listing URLs with basic info - fast and efficient:

```bash
uv run python fincaraiz_spider.py <location> <output_file>
```

#### 2. Detail Mode (Full extraction)
Scrape detailed information from each listing page including price, coordinates, description, etc.:

```bash
uv run python fincaraiz_spider.py <location> <output_file> details
```

### Examples

```bash
# Fast: Just scrape URLs from Envigado
uv run python fincaraiz_spider.py envigado envigado_urls.json

# Detailed: Scrape full details from Envigado (slower)
uv run python fincaraiz_spider.py envigado envigado_full.json details

# Fast: Scrape URLs from Medellin
uv run python fincaraiz_spider.py medellin medellin_urls.json

# Detailed: Scrape full details from Bogota
uv run python fincaraiz_spider.py bogota bogota_full.json details
```

### Re-running the scraper

If you run the scraper again with the same output file, it will:
1. Load existing listings
2. Skip duplicates
3. Only add new listings
4. Merge everything into the output file

## Output Formats

### Fast Mode (URLs only)

```json
[
  {
    "listing_url": "https://www.fincaraiz.com.co/apartamento-en-arriendo-en-envigado/192788598",
    "location": "envigado",
    "scrape_date": "2025-09-30"
  }
]
```

### Detail Mode (Full extraction)

```json
[
  {
    "listing_url": "https://www.fincaraiz.com.co/apartamento-en-arriendo-en-envigado/192788598",
    "location": "envigado",
    "scrape_date": "2025-09-30",
    "price": 6500000,
    "currency": "COP",
    "latitude": 6.1631698,
    "longitude": -75.5706343,
    "title": "Apartamento en Arriendo en Escobero, Envigado",
    "description": "Amplio apartamento de 3 habitaciones...",
    "property_type": "Apartment",
    "property_address": "Calle 123 #45-67",
    "landlord_name": "Inmobiliaria XYZ",
    "landlord_address": "Carrera 43A #1-50",
    "image": "https://cdn.fincaraiz.com.co/..."
  }
]
```

## Extracted Fields (Detail Mode)

When using detail mode, the scraper extracts comprehensive information from both JSON-LD structured data and HTML:

### Core Information
- `listing_url` - Full URL to the listing
- `location` - Search location used
- `scrape_date` - Date the listing was scraped (YYYY-MM-DD)
- `property_code` - Fincaraiz property code
- `title` - Property title/name

### Price & Location
- `price` - Rental price (from JSON-LD)
- `currency` - Currency code (usually COP)
- `latitude` - Geographic latitude
- `longitude` - Geographic longitude
- `property_address` - Street address (from JSON-LD)
- `main_location` - Main location text (from HTML)

### Property Details
- `property_type` - Type from JSON-LD (Apartment, House, etc.)
- `property_type_detail` - Detailed type from HTML
- `property_status` - Property status (Nuevo, Usado, etc.)
- `bedrooms` - Number of bedrooms (quick extract)
- `bedrooms_detail` - Detailed bedroom count
- `bathrooms` - Number of bathrooms (quick extract)
- `bathrooms_detail` - Detailed bathroom count
- `area_m2` - Area in square meters (quick extract)
- `built_area` - Built area detail
- `private_area` - Private area detail
- `parking_spaces` - Number of parking spaces
- `age` - Property age range
- `stratum` - Socioeconomic stratum (1-6)
- `floor_number` - Floor number if applicable

### Description & Media
- `description` - Brief description (from JSON-LD)
- `full_description` - Complete property description
- `image` - Main property image URL

### Amenities & Features
- `amenities` - List of all property amenities and facilities (Ascensor, Balcón, Piscina, etc.)

### Landlord/Agency
- `landlord_name` - Landlord name (from JSON-LD)
- `landlord_address` - Landlord address (from JSON-LD)
- `agency_name` - Agency name (from HTML contact form)

## Settings

The scraper uses these settings to avoid bot detection:

- **DOWNLOAD_DELAY**: 3 seconds between requests
- **RANDOMIZE_DOWNLOAD_DELAY**: Adds random variation
- **CONCURRENT_REQUESTS**: 2 (low concurrency)
- **ROBOTSTXT_OBEY**: True (respects robots.txt)

## Performance Notes

- **Fast mode**: ~30 seconds per 100 URLs
- **Detail mode**: ~5-10 minutes per 100 listings (visits each listing page)
- The scraper will take several minutes to complete for locations with 400+ listings
- Progress is logged to the console showing pages scraped and new listings found
- Each page has ~21 listings
- The scraper stops when it reaches a page with no new listings

## Workflow Recommendation

For best results, use a two-step workflow:

1. **First run** (fast mode): Collect all listing URLs quickly
   ```bash
   uv run python fincaraiz_spider.py envigado envigado_urls.json
   ```

2. **Second run** (detail mode): Extract full details from collected URLs
   ```bash
   uv run python fincaraiz_spider.py envigado envigado_full.json details
   ```

This approach allows you to:
- Quickly see how many listings are available
- Interrupt and resume the detail scraping if needed
- Re-run detail extraction without re-discovering URLs