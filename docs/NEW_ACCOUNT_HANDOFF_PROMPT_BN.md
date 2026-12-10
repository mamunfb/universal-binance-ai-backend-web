# অন্য Manus অ্যাকাউন্টে কাজ চালু করার handoff prompt

এই repository-তেই আগের কাজের ধারাবাহিকতা বজায় রেখে কাজ শুরু করো:

`mamunfb/universal-binance-ai-backend-web`

প্রথমে GitHub connect করে repository-এর `main` branch clone/open করো। তারপর কোনো code change করার আগে অবশ্যই এই ফাইলগুলো পড়ো:

- `docs/MANUS_CONTINUITY.md`
- `README.md`
- `docs/MASTER_PROMPT_IMPLEMENTATION_PLAN.md`
- প্রয়োজন অনুযায়ী `master-prompts/MASTER_PROMPT_01_SPOT.md`

## আগের কাজের বর্তমান অবস্থান

সর্বশেষ implementation commit হলো `eff1dd9`। এতে market-confluence price-path response-এ `outcome_data_freshness` যোগ হয়েছে। এই freshness persisted Binance historical candle-এর `close_time_ms` থেকে হিসাব হয়। এটি confluence signal-source freshness থেকে আলাদা।

সর্বশেষ continuity checkpoint commit হলো `def4bbd`। `docs/MANUS_CONTINUITY.md`-এর শেষ checkpoint-এ Render deployment, test result, limitations এবং পরবর্তী কাজ লেখা আছে। GitHub `main` branch-এর বর্তমান অবস্থাই source of truth।

Render service:

- Service: `universal-binance-ai-backend-web-1`
- URL: `https://universal-binance-ai-backend-web-1.onrender.com`
- Service ID: `srv-dccus88n74is73b7re40`
- Repository: `mamunfb/universal-binance-ai-backend-web`
- Branch: `main`

## ইতিমধ্যে যাচাই করা ফলাফল

- Full test suite: `625 passed`
- Python compilation: successful
- `git diff --check`: successful
- Render latest implementation commit `eff1dd9`: `Live`
- `/health`: `200`
- `/login`: `200`
- unauthenticated `/dashboard`: `303` redirect to `/login?next=/dashboard`
- protected `/api/v1/research/run-all`: `401`
- protected market-confluence price-path route: `401`

## কাজের বাধ্যতামূলক নিয়ম

1. শুধু `mamunfb/universal-binance-ai-backend-web` repository-তে কাজ করবে। পুরোনো repository-তে কাজ করবে না।
2. Spot mode Binance Spot only এবং long-only থাকবে। Leverage, margin, borrowing, shorting বা order execution থাকবে না।
3. Futures mode-এ USDⓈ-M primary এবং COIN-M আলাদা থাকবে। Long/short, contract, margin, funding এবং liquidation evidence আলাদা দেখাবে।
4. সম্পূর্ণ eligible Binance market dynamic ভাবে scan করতে হবে। Fixed sample silently ব্যবহার করা যাবে না।
5. কোনো price, timestamp, indicator, probability, news, backtest result বা trade level invent করা যাবে না। Evidence না থাকলে `UNKNOWN`, `INCOMPLETE`, `BLOCKED`, `WAIT` বা `NO TRADE` ব্যবহার করবে।
6. Retrieval time বা local generated time-কে provider freshness হিসেবে ব্যবহার করবে না। Binance/provider timestamp যেমন event time, trade time, funding time, open-interest timestamp, kline close time বা liquidation event time ব্যবহার করবে।
7. `analyzed_at_ms`, `generated_at`, `collected_at` এবং local analysis time-কে provider freshness হিসেবে ব্যবহার করবে না।
8. Research-only boundary বজায় থাকবে। কোনো order place, modify, cancel, simulate বা trading credential request করা যাবে না।
9. Existing owner-login configuration ব্যবহার করবে। Password চাইবে না, password পরিবর্তন করবে না এবং কোনো secret GitHub-এ commit করবে না।
10. Authenticated smoke test শুধু existing owner browser session সত্যিই available হলে করবে। Session না থাকলে protected route-এ `401` গ্রহণযোগ্য boundary হিসেবে নথিভুক্ত করবে।
11. প্রতিটি meaningful milestone-এর পরে `docs/MANUS_CONTINUITY.md`-তে নতুন dated checkpoint append করবে। পুরোনো checkpoint overwrite করবে না।
12. প্রতিটি coding commit-এ এই trailer থাকবে:

`Co-authored-by: Manus <dev-agent@manus.ai>`

## পরবর্তী কাজের পদ্ধতি

প্রথমে `git status`, branch এবং latest commit যাচাই করো। তারপর `docs/MANUS_CONTINUITY.md`-এর শেষ checkpoint পড়ে pending কাজ নির্ধারণ করো। নতুন gap কেবল তখনই implement করো যখন explicit provider timestamp এবং পরিষ্কার semantics পাওয়া যায়। সংশ্লিষ্ট targeted tests, Python compilation, `git diff --check` এবং full `pytest -q` চালাও। তারপর ছোট commit করে GitHub `main`-এ push করো, Render `Live` হওয়া যাচাই করো এবং public `/health`, `/login`, unauthenticated `/dashboard` ও protected route smoke test চালাও।

Authenticated owner browser session না থাকলে login password বা নতুন credential চাইবে না। Data unavailable বা Binance connectivity blocked হলে system-এর honest `BLOCKED`/`INCOMPLETE`/`UNKNOWN` response বজায় রাখবে।

কাজের শুরুতে আমাকে শুধু সংক্ষেপে জানাবে যে GitHub connect হয়েছে, `docs/MANUS_CONTINUITY.md` পড়া হয়েছে, বর্তমান commit যাচাই করা হয়েছে এবং কোন ধাপ থেকে কাজ শুরু করছো।
