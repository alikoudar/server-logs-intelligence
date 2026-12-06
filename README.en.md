# Smart server log analysis

🇫🇷 [Version française](README.md)

**▶ Live demo: [alikoudar.nurustudios.com/demos/logs](https://alikoudar.nurustudios.com/demos/logs/)**
— the models run in your browser, nothing is sent to a server.

Ten million lines of real Nginx web-server logs, turned into three tools for an operations team:

1. **Regression**: forecast the number of requests one hour ahead;
2. **Clustering**: group clients into understandable behaviour profiles;
3. **Anomaly detection**: spot unusual clients and server incidents.

Built end to end: raw log parsing, cleaning, exploration, models, evaluation, ONNX export and a web demo.
Every step is in a notebook (in French), and the mistakes made along the way are in
[`JOURNAL.md`](JOURNAL.md) (in French).

![Demo](reports/figures/demo_screenshot.png)

## Data
[Web Server Access Logs](https://www.kaggle.com/datasets/eliasdabbas/web-server-access-logs) (Kaggle):
raw Nginx logs of the Iranian e-commerce site zanbil.ir, 22–26 January 2019. 3.5 GB, 10,365,152
requests, 258,606 IP addresses. No real address is published in this repository or the demo.

## Results

### 1. One-hour-ahead load forecast (test: Saturday 26th, never seen)
| | Mean error (requests / 5 min) | Mean error (%) | R² |
|---|---|---|---|
| "In one hour it will be like now" | 2,022 | 32.2 % | 0.76 |
| "Like yesterday at the same time" | 3,388 | 33.2 % | 0.33 |
| **XGBoost (selected)** | **1,371** | **15.8 %** | **0.87** |

A third less error than the naive method. **Honest limits:** the midday peak is under-estimated (Saturday
is busier than anything the model saw), and the 10 %–90 % range contains the true value 52 % of the
time instead of 80 %. On validation two models were tied: picking XGBoost is partly a judgement call,
explained in notebook 03.

### 2. Six client profiles (K-means, no labels)
| Profile | Clients | % of requests | % declared bots |
|---|---|---|---|
| Passing mobile visitors | 50,823 | 27.4 % | 0.3 % |
| Desktop visitors | 19,460 | 30.4 % | 0.0 % |
| Regulars (several days) | 10,663 | 32.4 % | 0.2 % |
| Direct image calls | 1,642 | 0.6 % | 8.1 % |
| Clients in error | 1,157 | 0.6 % | 0.1 % |
| **Crawlers and automated tools** | 776 | 8.7 % | **83.2 %** |

The model never saw the user-agent, yet it grouped the declared bots together. Groups overlap
(silhouette around 0.24): useful tendencies, not perfect categories.

### 3. Anomalies
- **Clients** (Isolation Forest): 62 % of the most unusual 1 % are declared bots, versus 1 % overall.
  The most telling case: a job that **every night around 2:30 am sends about 172 POST requests** to the
  same stock URL, page after page (almost 50 MB scraped per night) while posing as a browser.
- **Incidents** (simple 5xx-rate rule): Saturday's incident is flagged **from 18:22** and lasts 94
  minutes (11,197 server errors), preceded by five short alerts the same afternoon.
- **Rare does not mean malicious**: monitoring tools and Googlebot are flagged although legitimate.

## Run it yourself
```bash
git clone https://github.com/alikoudar/server-logs-intelligence
cd server-logs-intelligence
pip install -r requirements.txt
./scripts/download_data.sh          # needs a Kaggle API token (~280 MB download)
cd notebooks && jupyter lab         # run 01 → 06 in order (~10 min on 2 CPUs, 7 GB RAM is enough)
```

## Limits
1. Less than five days of data: too little to learn the weekly cycle and calibrate uncertainty.
2. An IP address is not a person (company networks, mobile operators).
3. Access logs do not say *why* the server fails.
4. Anomaly detection finds the rare, not the dangerous: a whitelist of known bots would help.

---
Ali Koudar Mahamat · [LinkedIn](https://www.linkedin.com/in/alikoudar) · [GitHub](https://github.com/alikoudar) · MIT licence
