# Production data fallback research

- CoinGecko keyless API documentation: https://docs.coingecko.com/docs/keyless-public-api
  - Keyless requests need no account or API key.
  - Base URL: https://api.coingecko.com/api/v3
  - Useful endpoints include `/coins/markets`, `/simple/price`, and `/coins/{id}/market_chart`.
  - Keyless traffic shares an IP-based pool and is approximately 5 calls/minute; docs warn it is not suitable for production workloads or scheduled polling.
  - Attribution is required when displaying CoinGecko data.
- CoinGecko public API rate-limit support page: https://support.coingecko.com/articles/5125303456-what-is-the-rate-limit-for-coingecko-api-public-plan
  - Public API limit is 5–15 calls/minute depending on global usage conditions.
  - A free Demo account provides a stable 30 calls/minute, but would require a user account/key.
- CoinGecko market endpoint reference: https://docs.coingecko.com/reference/coins-markets
  - `/coins/markets?vs_currency=usd` returns ranked coins with price, market cap, volume and market fields.
  - `per_page` supports 1–250 and `page` supports pagination.
  - Symbol lookup is supported, but CoinGecko IDs are the stable identifier.

Decision implication: CoinGecko keyless is acceptable only as an explicit low-frequency emergency/demo fallback, not as a production polling replacement. The application must label its source, timestamp, coverage and limitations, and must never silently present CoinGecko data as Binance Spot/Futures data. A free Demo API key would require the user to connect/create an account first.
