# How it is hosted

The project costs nothing to run.

```
GitHub Actions (schedule)
  ├─ reads star totals from the GitHub API
  ├─ commits CSV files to the `data` branch
  └─ builds the site and API  ──►  GitHub Pages
                                        ▲
trending.co (Netlify, free plan) ───────┘  proxies every request to Pages
  └─ /chart/OWNER/REPO.svg and /api/v1/repos/OWNER/REPO.json
     are drawn on request by one small function (proxy/functions/chart.mjs)
```

- **No database and no server.** The data is files in git; the API is static JSON.
- **The proxy is optional.** A fork gets a working site and API on its own GitHub Pages address with no extra
  setup. Only the on-request chart needs the function.

## Run your own copy

1. Fork the repository and create an empty `data` branch
   (`git switch --orphan data && git commit --allow-empty -m "start" && git push origin data`).
2. In the fork's settings, set Pages to deploy from GitHub Actions.
3. Run the "Daily snapshot" workflow once by hand. It discovers repositories and takes the first snapshot.
4. Optional: deploy the `proxy/` folder to Netlify and set `TRENDING_DATA_ORIGIN` to your Pages address.

Set the repository variables `TRENDING_SITE_URL` and `TRENDING_REPO_URL` if you want the built pages to point at
your copy.

## Deploying the proxy

The `proxy/` folder is deployed to Netlify by hand when it changes, which is rare. Everything that changes daily
goes through GitHub Pages.
