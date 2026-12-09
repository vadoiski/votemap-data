# votemap-data

Public, aggregate data for the Voter Registration Map (web and Android app).

The app reads `data/manifest.json` from this repo about once a week. Any file whose
version (`v`) changed is downloaded and cached on the phone. With no connection the app
uses the copy built into it.

All data is public aggregate statistics (county or state totals). No individual records.
Sources and dates are listed in each dataset's `covers` field in `data/manifest.json`
and on the map itself.
