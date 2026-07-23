# india-cbc-rates

Tidy dataset of advertising rate cards published by the
[Central Bureau of Communication, Government of India](https://cbcindia.gov.in/).

The dataset covers newspapers, television channels, private FM stations,
community radio stations, digital cinema groups, internet websites, bulk SMS
agencies, and outdoor publicity inventory.

View the raw dataset
[here](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates.parquet).

## Data

The unified dataset is available as
[Parquet](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates.parquet)
or a
[zipped CSV](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates.csv.zip).
Medium-specific datasets contain the same rows for that medium but only contain
columns relevant to that medium:

| Medium | Preview | Download Parquet | Download zipped CSV |
| --- | --- | --- | --- |
| Newspaper | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-newspaper.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-newspaper.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-newspaper.csv.zip) |
| Television | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-television.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-television.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-television.csv.zip) |
| FM radio | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-fm-radio.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-fm-radio.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-fm-radio.csv.zip) |
| Community radio | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-community-radio.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-community-radio.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-community-radio.csv.zip) |
| Digital cinema | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-digital-cinema.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-digital-cinema.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-digital-cinema.csv.zip) |
| Internet website | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-internet-website.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-internet-website.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-internet-website.csv.zip) |
| Bulk SMS | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-bulk-sms.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-bulk-sms.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-bulk-sms.csv.zip) |
| Outdoor | [Preview](https://hyparam.github.io/demos/hyparquet/?key=https%3A%2F%2Fraw.githubusercontent.com%2FVonter%2Findia-cbc-rates%2Fmaster%2Fdata%2Fcbc-rates-outdoor.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-outdoor.parquet) | [Download](https://raw.githubusercontent.com/Vonter/india-cbc-rates/master/data/cbc-rates-outdoor.csv.zip) |

Each row is one provider and rate band. Shared columns keep the different media
types in one parseable table; fields that do not apply to a medium are null.
See [DATA.md](DATA.md) for the schema and data dictionary.

## Generate

Install [uv](https://docs.astral.sh/uv/), then run:

```sh
uv sync
uv run fetch.py
uv run parse.py
```

`fetch.py` caches source responses under the ignored `raw/` directory. It
refreshes sources by default; use `uv run fetch.py --no-refresh` for a fully
offline rebuild from an existing cache. `parse.py` regenerates both unified
files and all medium-specific files under `data/`.

## License

This india-cbc-rates dataset is made available under the
[Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).

Some individual contents of the database are under copyright by Central Bureau
of Communication.

You are free:

* **To share**: To copy, distribute and use the database.
* **To create**: To produce works from the database.
* **To adapt**: To modify, transform and build upon the database.

As long as you:

* **Attribute**: You must attribute any public use of the database, or works produced from the database, in the manner specified in the ODbL. For any use or redistribution of the database, or works produced from it, you must make clear to others the license of the database and keep intact any notices on the original database.
* **Share-Alike**: If you publicly use any adapted version of this database, or works produced from an adapted database, you must also offer that adapted database under the ODbL.
* **Keep open**: If you redistribute the database, or an adapted version of it, then you may use technological measures that restrict the work (such as DRM) as long as you also redistribute a version without such measures.

## Source

The data is published by the
[Central Bureau of Communication](https://cbcindia.gov.in/), Ministry of
Information and Broadcasting, Government of India.

## AI declaration

Code and documentation in this repository were written with AI assistance.
