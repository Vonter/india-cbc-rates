# india-cbc-rates

The unified
[Parquet](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates.parquet)
and
[zipped CSV](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates.csv.zip)
contain the complete dataset.

The files prefixed `cbc-rates-<medium>` are medium-specific subsets of the
unified dataset. They contain only the columns relevant to that medium.
All zipped archives contain one CSV with the same base filename.

## Columns

“All” means all eight values of `medium`: `newspaper`, `television`, `fm_radio`,
`community_radio`, `digital_cinema`, `internet_website`, `bulk_sms`, and
`outdoor`.

| Column | Type | Relevant media | Description |
| --- | --- | --- | --- |
| `medium` | string | All | Medium identifier. |
| `provider_name` | string | All | Publication, channel, station, group, agency, website, or outdoor location name. |
| `provider_code` | string | Newspaper, television, FM radio, community radio, internet website, bulk SMS | CBC/DAVP code when supplied. |
| `state` | string | Newspaper, FM radio, community radio, outdoor | State or union territory reported by CBC. |
| `city` | string | Newspaper, community radio, outdoor | Edition city, station city, or inventory city. |
| `location` | string | Outdoor | Detailed outdoor inventory location. |
| `category` | string | Newspaper, television, digital cinema, internet website, outdoor | Medium-specific class: newspaper size, TV genre, cinema seating band, website group, or outdoor media name. |
| `language` | string | Newspaper | Newspaper language. |
| `rate_band` | string | Television, FM radio | TV/FM time band. |
| `rate_inr` | float | All | Rate in Indian rupees as published. |
| `rate_unit` | string | Television, FM radio, community radio, digital cinema | Unit where CBC states it explicitly: `per_10_seconds`. |
| `quantity_from`, `quantity_to` | integer | Bulk SMS | Inclusive bulk-SMS quantity slab bounds. |
| `inventory_count` | integer | Digital cinema | Number of cinema theatres in the seating band. |
| `length`, `width`, `area` | float | Outdoor | Outdoor inventory dimensions reported by CBC. Units are not stated in the report. |
| `rental_type` | string | Outdoor | Outdoor rental basis/type. |
| `valid_until` | string | Television, outdoor | CBC contract end date in ISO `YYYY-MM-DD` form where parseable. |
| `agreement_valid_until` | string | Outdoor | Outdoor sole-rights agreement end date. |
| `status` | string | Newspaper, television, FM radio | Newspaper regularity, TV empanelment status, or FM station operational status. |
| `circulation` | integer | Newspaper | Newspaper circulation reported under RNI/ABC/CA. |
| `periodicity` | string | Newspaper | Newspaper publication frequency. |
| `contact` | string | Newspaper | Newspaper phone/mobile field. |
| `marking_scheme` | string | Newspaper | Newspaper marking-scheme eligibility text. |
| `website_url` | string | Internet website | Internet website URL as published. |
| `website_side` | string | Internet website | Website side/platform field. |
| `serial_number` | string | Outdoor | Outdoor inventory serial number. |

## Ordering and nulls

Rows are sorted by medium, geography, provider, category, time band, and
quantity slab. Null means the field does not apply or was not supplied by CBC;
empty source strings are normalized to null.

Dates are converted from Power BI epoch values to ISO form without changing
their meaning. CBC’s outdoor report includes a few extreme agreement-validity
dates (including years 1753 and 3034); these source values are retained rather
than guessed or silently discarded.
