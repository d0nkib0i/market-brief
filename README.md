# Market Brief

A daily brief of the geopolitical and business news most likely to move stock markets. A Python script makes it, a
Next.js site shows it, and GitHub Actions runs both every morning.

It is private: each brief is encrypted with your password before it is saved, and opened on your own phone or computer.

It costs nothing to run. The AI is a small open model (Google's Gemma 4 E4B) that runs on GitHub's own free machine, so
there is no AI account, key or bill.

## Put it online

1. Make the repository **public**: Settings > General > Danger Zone > Change visibility. That is what makes both the daily
   run and the website free. The briefs stay locked.
2. In Settings > Pages, set Source to **GitHub Actions**.
3. In Settings > Secrets and variables > Actions, add a repository secret named `BRIEF_PASSWORD`. Use at least 16
   characters that you use nowhere else, such as four or more random words, and keep a copy somewhere safe.
4. In the Actions tab, open **Daily brief** and choose **Run workflow**. After that it runs by itself at 05:17 UTC. The
   AI works slowly on a free machine, so allow about half an hour.
5. Open the site on your phone, choose **Add to Home Screen**, open it from there and type the password. Each device
   asks once.

Three free keys add more. Add them as secrets in the same place.

| Key | Adds |
|---|---|
| `MARKETAUX_API_KEY` ([marketaux.com](https://www.marketaux.com/)) | More company news |
| `MASSIVE_API_KEY` ([massive.com](https://massive.com/), the free Stocks Basic plan) | Top movers, what shares did around similar past events, the steadier picks, and most track record results |
| `ALPHAVANTAGE_API_KEY` ([alphavantage.co](https://www.alphavantage.co/support/#api-key)) | Track record results for shares that aren't traded in the US |

## Run it on your computer

Needs Python 3.12 or later, Node 22, a C++ compiler, 8 GB of memory and 5 GB of disk. The first run downloads the model.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
python -m brief events      # print today's ranked events, save nothing
python -m brief --no-ai     # a quick brief with headlines only
python -m brief             # the full brief, in data/briefs/

cd web && npm install && npm run dev     # http://localhost:3000
```

Copy `.env.example` to `.env` first and fill in the password. `python -m brief run -v` also logs the headlines.

## What is private and what isn't

- **Private:** the briefs, the archive and the track record. Without the password they are scrambled data, in the
  repository as well as on the site. Run logs name no stories.
- **Public:** the code, this README, the dates that have a brief, and that your GitHub account owns it. The site asks search
  engines not to list it.
- **The password is the only lock.** Anyone can download the scrambled files and try to guess it, so length matters. A
  forgotten password can't be recovered. To change it, delete the `data` folder, update the secret and run the workflow
  again. That clears the old briefs and the track record. Copies of the old files stay in the repository's history and
  still open with the old password.

## How it works

| Step | File | What it does |
|---|---|---|
| Collect | `brief/collect.py` | Last 24 hours from GDELT (about 90,000 articles) and Marketaux |
| Filter | `brief/group.py` | Drops junk, counts reprints of one wire story once, groups articles by event |
| Rank | `brief/rank.py` | Scores coverage (40%), size of economy or company (25%), directness (35%) |
| Summarise | `brief/summarise.py`, `brief/model.py` | Writes each story from the text of up to four articles |
| Check | `brief/check.py` | Rejects figures, names and quotes not in the sources, copied text and anything like advice. A second AI pass then checks the claims |
| Compare | `brief/past.py`, `brief/prices.py` | Finds similar news from the last two years and what each company's shares did around it |
| Movers | `brief/movers.py` | The last trading day's biggest moves, without tiny companies or penny stocks |
| Picks | `brief/picks.py` | Up to two long shots, two medium shots and two steadier companies, grouped by size and price history |
| Publish | `brief/publish.py`, `brief/vault.py` | Locks the brief and saves it in `data/` for the site |
| Track | `brief/track.py` | Logs each predicted direction and later compares it with the share price |

A draft that fails gets one rewrite. If that fails too, the story runs with the outlets' headlines and no predictions.

## Things you'll want to edit

- `config/companies.json`: the only companies a story can link to.
- `config/topics.json`: what counts as market news, and how much each topic matters. After a big change, run
  `python -m brief history` to sort the past events again. It takes about half an hour.
- `config/movers.json`: the companies top movers can come from, worth at least $1 billion in December 2026.
- `config/filters.json`: blocked and trusted outlets, blocked headlines. A story needs at least one trusted outlet.
- `config/calendar.json`: the "What to watch next" dates. It needs topping up during 2027. The run log warns when it is
  about to run out.

## Costs and limits

- **AI:** free and without a usage limit, but a small model writes more plainly and makes more mistakes than a large paid
  one. That is why every draft has to pass the checks. It stops after `AI_MINUTES` (90 on GitHub, otherwise 45), and any
  stories left run with headlines.
- **GitHub:** runs and Pages are free for public repositories. In a private one, runs use up a monthly allowance and Pages
  needs a paid plan.
- **GDELT:** free, including commercial use, with a credit and link. The site footer has both.
- **Marketaux:** the free plan allows 100 requests a day with 3 articles each. The script uses 20 requests.
- **Massive:** the free plan allows 5 requests a minute, so prices add several minutes to a run. It is for personal use.
  Sharing the site more widely may need a paid licence.
- **Alpha Vantage:** the free key allows 25 requests a day. The script uses up to 20.
- **Article text:** read to write and check summaries, never saved. Sites that disallow it in `robots.txt` are skipped.
