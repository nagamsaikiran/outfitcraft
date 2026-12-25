<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="web/public/logo-dark.svg">
    <img src="web/public/logo.svg" alt="OutfitCraft" height="48">
  </picture>
</h1>

Photograph your clothes once, and get full outfits from them: for today, the
week or a trip, matched to the weather, the occasion and what is clean.

![An outfit for a cold office day, with how to wear it and why it was chosen](docs/demo.jpg)

- **Clean pictures.** Photos on hangers or beds become shop-style pictures.
- **Details from the photo.** AI fills in the type, color, pattern, warmth
  and occasions, and you correct what it got wrong.
- **Outfits head to toe.** Each one comes with how to wear it and why it was
  chosen, and any piece can be swapped.
- **A planned week.** No outfit repeats, and the plan says what to wash before
  which day.
- **Trips.** Describe a trip in a sentence and get outfits and a packing list.
- **Mornings.** The outfit of the day arrives as a notification or email.
- **Favorites and insights.** Keep the outfits you like, and see what you wear
  most, what you never wear and the cost per wear.

**[Try the demo](https://outfitcraft.saikirannagam.com/demo)** with sample
clothes, no account needed. Accounts are by invitation, and nobody can see
another person's clothes. You can also run the app on your own computer.

## How it works

| Folder   | Contents                                                  |
| -------- | --------------------------------------------------------- |
| `web/`   | Website: Next.js, TypeScript, Tailwind CSS                |
| `api/`   | API, photo processing and outfit rules: Python, FastAPI   |
| `timer/` | Wakes the app for the morning messages: Cloudflare Workers |

### Photos

![Photos of clothes beside the pictures made from them](docs/photos.jpg)

1. [IS-Net](https://github.com/xuebinqin/DIS) finds the clothing and removes the
   background. It runs on an ordinary processor. The app shrinks the model's
   input and reads its weights straight from disk, so a server with 512 MB of
   memory is enough.
2. [Clef](https://developers.cloudflare.com/workers-ai/models/clef-flash/) on
   Cloudflare Workers AI answers fixed questions about the photo, such as its
   type and color. It can only pick from the given options. An unsure type is
   left for you to choose, and an unsure color is measured from the pixels.
3. [FLUX.2 klein 4B](https://developers.cloudflare.com/workers-ai/models/flux-2-klein-4b/)
   redraws the photo as a product picture, also on Workers AI. Image models
   drift in color, so the result is matched back to the real photo.

The original photo is always kept, and you can switch back to it.

### Outfits

`api/app/outfits.py` scores every dress, and every top and bottom together, then
adds shoes and layers. It weighs the occasion, the felt temperature between 8 AM and 8 PM, rain
and snow, matching colors, and how recently each piece was worn. The week is
planned in order, so a shirt worn on Monday counts as dirty on Tuesday.

These are plain rules rather than a language model. They only suggest clothes
you own, give the same answer every time, and can say why.

### Trips

A language model turns your sentence into a form that you check. It sees only
that sentence. The outfits and packing list then come from the rules above. Days
beyond the 16-day forecast use the weather of the same week last year.

### Accounts

The owner invites people by email, and each person gets a separate wardrobe.

- Passwords are kept as [Argon2id](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
  hashes, which cannot be turned back into the password.
- Sessions are random keys in a cookie that scripts cannot read. The database
  holds only their hashes.
- Links to join or reset a password work once and expire.
- Ten wrong passwords in 15 minutes block an address until the time is over or
  the password is reset.
- `api/tests/test_accounts.py` checks that every private address asks to sign in
  and that one person cannot open another's clothes.

### Storage

On your own computer, clothes are in a SQLite file and photos in a folder.
Online, clothes are in PostgreSQL on [Neon](https://neon.com), and photos in a
private [Cloudflare R2](https://developers.cloudflare.com/r2/) bucket. Setting
`DATABASE_URL` switches between the two.

The bucket has no public address. A browser asks the API for a photo, the API
checks that the item belongs to that person, and only then fetches it.

## Run it yourself

You need [Node.js](https://nodejs.org) 24.15 or later and
[uv](https://docs.astral.sh/uv/), which installs the right Python version.

```
git clone https://github.com/nagamsaikiran/outfitcraft.git
cd outfitcraft/api
uv sync
uv run uvicorn app.local:app --reload
```

In a second terminal:

```
cd outfitcraft/web
npm install
npm run dev
```

Open http://localhost:3000/outfits. `app.local` signs you in automatically, so
use it only on your own computer.

The first photo takes longer, because the background removal model (about
180 MB) is downloaded. Your photos and database stay in `api/data/`, which Git
ignores.

### Optional services

The wardrobe, outfits, laundry and trips work without any account. For the rest, copy
`api/.env.example` to `api/.env`, fill in what you want, and start the API with
`uv run --env-file .env uvicorn app.local:app --reload`.

| Feature                              | Needs                                          |
| ------------------------------------ | ---------------------------------------------- |
| Shop-style pictures, details from photos, trip sentences | A Cloudflare account with a Workers AI token   |
| Morning email, invitations           | A [Brevo](https://www.brevo.com) account and a verified sender |
| Accounts                             | Brevo                                          |
| Morning notification                 | A key made with `uv run python -m app.push`    |

To try accounts, run `app.main:app` instead of `app.local:app`. Set
`OWNER_EMAIL` to your own address, open `/forgot-password` and enter it. The
email you get creates the owner's account, and Settings then lets you invite
others.

Their free plans are enough for personal use. On an iPhone, notifications only
work after adding the website to the Home Screen.

## Deploy

The `Dockerfile` builds the website into plain files, which the API serves, so
the whole app is one small service. It fits the free plans of everything below.

1. Create a [Neon](https://neon.com) project, and copy its connection string.
2. In [Cloudflare](https://dash.cloudflare.com), create a private R2 bucket
   called `outfitcraft-photos`, an R2 token that can read and write only that
   bucket, and a Workers AI token.
3. In [Render](https://render.com), choose New > Blueprint and pick your copy of
   this repository. `render.yaml` describes the service, and Render asks for the
   values that `api/.env.example` explains.
4. Open `/forgot-password` and enter the address you set as `OWNER_EMAIL`.

`WEB_ADDRESS` is the public address of the app, such as
`https://outfitcraft.onrender.com`. Every push to `main` is deployed.

Render's free service has a tenth of a processor, so a new photo takes about
half a minute. It also sleeps after 15 minutes without visits, and then needs up
to a minute to wake up. To keep it awake, let an uptime monitor open
`/api/health` every 10 minutes. That address does not touch the database, so
Neon can still sleep.

Analytics are optional: set `NEXT_PUBLIC_GOOGLE_ANALYTICS_ID` and
`NEXT_PUBLIC_CLARITY_ID` in Render. They load only on the public pages, and only
after a visitor agrees.

### Morning messages

A small Cloudflare Worker knows when the next message is due, and wakes the app
for it. It also keeps the pictures in the messages, so they open while the app
sleeps. Set `API_ADDRESS` in `timer/wrangler.toml`, then:

```
cd timer
npx wrangler deploy
npx wrangler secret put TIMER_SECRET
```

Enter the `TIMER_SECRET` that Render made. Then add the address that the deploy
printed to Render as `TIMER_ADDRESS`.

To use your own name and links, change `web/src/lib/site.ts` and
`api/app/__init__.py`, and replace the logo and icons in `web/public` and
`web/src/app`.

## Checks

GitHub Actions runs these on every push to `main` and every pull request:

```
cd api
uv run ruff check .
uv run ruff format --check .
uv run pytest

cd web
npm run lint
npm run typecheck
npm test
npm run build
```

The API tests use SQLite. To run them on PostgreSQL too, set
`TEST_DATABASE_URL` to an empty test database.

After changing the outfit rules, update the demo with
`uv run python -m app.demo`.

## License and credits

The code is available under the [MIT License](LICENSE).

- Sample photos: [Clothing dataset](https://github.com/alexeygrigorev/clothing-dataset-small),
  CC0. The clean pictures were made from them with FLUX.2 klein 4B.
- Weather: [Open-Meteo](https://open-meteo.com), free for non-commercial use.
- Logo lettering: based on [Kaushan Script](https://fonts.google.com/specimen/Kaushan+Script),
  SIL Open Font License.
- IS-Net, Clef and FLUX.2 klein 4B: Apache 2.0.
