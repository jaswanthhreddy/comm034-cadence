# Cadence

[Watch the walkthrough (4 min 43 s)](https://github.com/jaswanthhreddy/comm034-cadence/releases/tag/v1.0) · English captions available

Cadence is a Flask application for comparing the vocabulary and sentence structure of English texts. Use the three included passages or choose up to twenty UTF-8 text files, each at most 4 MiB. Select any combination of frequency, openings and sentence length. Select a filename in the comparison to view its rankings and the first 72 sentence lengths in order.

**Public demonstration.** Use invented or public texts and neutral filenames. The cache stores the original name, creation time, byte length, digest, word and sentence statistics, the leading terms and the trace. The application never persists the uploaded file itself. The collection exposes aggregate rankings, counts and shortened identifiers. Anyone with the same bytes can obtain the same analysis. The site is for coursework use and has no user accounts. Do not use it for confidential work.

## What changes when the words stay the same?

Select **Try the rhythm experiment** and then **Analyse texts**. The two Harbour files contain the same six sentences. The grouped version uses lengths 2, 2, 2, 10, 10, 10. The alternating version uses 2, 10, 2, 10, 2, 10. Both have a mean and median of 6 and a population standard deviation of 4. Their vocabulary and opening counts also agree. The average absolute difference between successive lengths rises from 1.6 to 8 words. This measures local variation in length, not literary quality. Compare any two files with sentence length enabled. The bars share a scale and use up to the first 72 sentences per file. Full-file statistics remain separate.

## Run a private local copy

Install Python 3.12, or 3.13 for local development. From the repository root run the following commands in a clean virtual environment.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python server.py
```

Visit http://127.0.0.1:5097 and select **Load samples**. Remove two texts and run only Frequent words. Reload the samples, select all three measures and run again. The first text should be cached. **Publish to collection** sends a receipt from one new result. A publication includes all completed records found by the scan. A repeat upload alone cannot publish again. A later scheduled run covers an abandoned or lost receipt.

Local development uses SQLite and two Parquet files per nonempty batch under `.scratch`. Set CADENCE_HOME to an empty directory for an independent run. The timer runs on Azure. To exercise its publication logic locally use `python -c "from server import store; from collection import publish; print(publish(store()))"`.

## Endpoints

| Method and path | Behaviour |
|---|---|
| GET / | Comparison workspace |
| POST /measure | Multipart field text and one or more metric values drawn from words, openings and length |
| POST /publish | JSON object with id and receipt from the same fresh result |
| GET /collection | Dashboard over committed Parquet batches |
| GET /summary | Published dashboard data as JSON |
| GET /status | Health check and SHA-256 of the runtime file manifest |

Both POST routes require the request header `X-Cadence: 1`. This header prevents simple cross-site form submissions. It does not authenticate a client. Publication also requires proof of a pending upload. A fresh receipt is a temporary capability, so keep the response private. Selecting a subset filters presentation. The first computation fills all measures.

## How data moves

1. The browser queues up to four independent HTTP requests and restores input order. The Azure Functions WSGI adapter invokes Flask.
2. A point lookup addresses an Azure Table entity by the first byte of the raw SHA-256 digest in hexadecimal, then the entire digest. Conditional insert selects a worker. A two-minute lease and the entity ETag permit recovery from an interrupted worker. A waiter gives up after 32 seconds and may retry.
3. Separate counters rank words and sentence openings. Only vocabulary filters the 127 words in Figure 1 of the COMM034 brief. Unicode letters, internal apostrophes, optional BOM, common titles and paragraph breaks are handled explicitly. Ties use alphabetic order. Counts include headings. Abbreviations and multilingual segmentation remain limitations.
4. Each publication compares the ready scan with previously published digests. It creates immutable Zstandard-compressed Parquet partitions for documents and terms. A single conditional update publishes both file names together and records a run. A competing writer cannot replace a newer catalogue. A losing write can leave unreferenced private blobs for later cleanup.
5. The collection reads the committed catalogue and queries only those files with DuckDB. The publisher scans all ready metadata and existing document keys. The dashboard reads all partitions per request. At larger scale, index pending keys, compact small files and materialise summaries. Aggregate rankings can undercount terms below the per-file limits.

## Benchmark

Use a clean instance for the first run. This command creates nine deterministic synthetic texts in memory, checks content identity, and writes timings without the publication receipts. Submit a new output folder each time.

```sh
python bench/trial.py http://127.0.0.1:5097 trial-output
```

Pass a different integer to --seed to generate another workload. The test measures a single file, a renamed duplicate, an eight-file batch and three paired repeats with one and four workers. The warm trials reverse the order in the middle pair. Wall time includes connection setup and upload. Service time includes hashing and the cache path. Do not interpret the synthetic rankings as findings about authors.

## Deploy with Terraform

Use an isolated Azure CLI profile, an authorised student subscription and a region permitted by policy that supports Linux Flex Consumption and Python 3.12. Ensure Microsoft.Web, Microsoft.Storage and Microsoft.ManagedIdentity are registered. The deploying account needs role-assignment rights at the project scope. Install Terraform 1.9 or newer within the 1.x series, Python and Azure CLI. Always reuse the original state and profile when maintaining an existing deployment.

Example PowerShell for a **new** environment, from the project root. Do not store plan files or state in Git or a synced directory.

```powershell
$private = Join-Path $env:LOCALAPPDATA 'CadenceStudent'
New-Item -ItemType Directory -Force -Path $private | Out-Null
$env:AZURE_CONFIG_DIR = Join-Path $private 'az'
az login --use-device-code --output none
az account set --subscription 'Azure for Students'
$profile = az account show | ConvertFrom-Json
if ($profile.name -ne 'Azure for Students') { throw 'Check subscription' }
$env:TF_VAR_subscription_id = $profile.id
$env:TF_VAR_tenant_id = $profile.tenantId
$env:TF_VAR_region = 'germanywestcentral'
Set-Location infra
terraform init -backend-config="path=$private/cadence.tfstate"
terraform fmt -check -recursive
terraform validate
terraform plan -out="$private/cadence.tfplan"
terraform apply "$private/cadence.tfplan"
terraform output -raw portal
```

The release checks the selected account, removes only matching provider-generated empty connections, sends a runtime allowlist for a remote Linux build and verifies its live digest. The Functions host uses a system identity. A user-assigned identity handles deployment blobs, analytical files and the table. No access keys are embedded in the application. Azure permissions can take time to propagate. If activation fails, confirm the role scopes and build log and review another plan using the same state.

The default refresh is every eight hours UTC. For a short supervised test, set TF_VAR_refresh to `0 */3 * * * *` before planning. Restore the default after collecting evidence. For teardown, verify the original subscription and state, preserve required evidence, review `terraform plan -destroy` and then use `terraform destroy` only if authorised. This removes cached data and reports.

## Scope and provenance

OpenAI Codex assisted with the implementation, tests and documentation. The assignment is Andrew Crossan's COMM034 Coursework 2026. The stop list comes from Figure 1. The application samples and benchmark are original synthetic inputs. The assessed brief specifies Google Cloud for A4–A6 and actual GCP billing reports for A7. This Azure-only implementation needs approval for that substitution. The application cannot establish GCP costs.
