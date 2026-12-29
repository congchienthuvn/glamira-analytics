# Glamira Data Pipeline

Loads Glamira behavioural event data into MongoDB on Google Cloud and enriches it with IP geolocation and product information.

## Architecture

- Google Cloud Storage: raw dump and processed CSV backups
- Compute Engine VM: MongoDB, database `countly`
- Python scripts managed with uv

## Setup

Requirements: Python, uv, gcloud CLI, MongoDB Database Tools.

    uv sync

To reach MongoDB from a local machine, open an SSH tunnel:

    gcloud compute ssh glamira-mongo --zone=asia-southeast1-b -- -N -L 27018:localhost:27017

Scripts connect to port 27017 by default. crawl_products.py and finalize.py accept `MONGO_PORT=27018`.

Keep MongoDB authentication enabled and bind it to localhost when using the tunnel.

## Pipeline

Scripts are in `src/glamira_pipeline/`.

| Step | Script | Output |
|---|---|---|
| 1 | make_sample.py, data_exploration.py | Sample and exploration |
| 2 | data_quality_assessment.py | Quality checks |
| 3 | load_data_to_mongodb.py | summary |
| 4 | enrich_ip_locations.py | ip_locations |
| 5 | extract_products.py | product_url_pairs, product_urls |
| 6 | crawl_products.py | products, product_options |
| 7 | finalize.py | CSV exports and final_validation.md |

## Documentation
- data_dictionary.md
- data_quality_report.md


