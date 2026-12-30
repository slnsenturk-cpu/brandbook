# Film: how the brand appears when it moves on a screen

A brand book usually ends where the first film begins. Then every studio picks its own title card, its own captions and its own last picture, and the only thing the films share is the logo at the end. This part gives a film maker what the rest of the book gives a designer: a few parts, their values, and what each one is for.

Write it when the brand makes films, or is about to. Ask in the intake. When it does not, say so on the Contents page in one line and leave the part out.

It belongs in chapter 13, after the templates. How things move comes from chapter 08 (`motion.md`), how pictures look from chapter 11, how people talk from chapter 12. Nothing here decides those again.

## 1. Ask where the films run

One round, with the person:

- Which films does the brand make in a normal year, and for what: a customer story, a product shown at work, an announcement, a talk, a job ad?
- Where does each one run: the site, a phone feed, a stage, a television?
- Who makes them, and with what? A rule only a studio can follow is no use to a team with a phone.
- Is there one film they admire, and what about it?

Every place becomes a **format**: name, size, longest length, and the safe area.

| Where | Size | Keep free of text and logo | Who says so |
|---|---|---|---|
| Television, a screen on a stage | 1920 x 1080 | 5% on every side for text; 3.5% for what happens | EBU R 95 |
| Instagram Reels, as an ad | 1080 x 1920 | 14% at the top, 35% at the bottom, 6% on each side | Meta Ads Guide, read 30 December 2026. For posts that are not ads Meta gives no numbers; the same area is a careful choice |
| Anywhere else | as the platform states today | as the platform states today | read its page on the day you write the rule, and record address and date in `source` |

Platforms move their buttons. A safe area without a date is a guess.

## 2. The four cards

Start from `assets/template/film/`: four pages that read the brand's `tokens.css`. They are templates like any other, so `template_check.py` checks them with their longest real text, at the size a phone shows them, inside the safe area.

| Card | What it is for | Not for | Instead |
|---|---|---|---|
| Title | What the film is about, in words the brand would say | The company's name and logo before anything has happened | The first strong picture; the title comes over it or after it |
| Name | Who is speaking and what they do, with their first sentence | Somebody who says one word, or a title nobody understands outside | Nothing, or the title in plain words |
| Captions | Every word that is spoken | A slogan, a second message beside the voice | The title card |
| End | Who says this, and one thing to do next | Three addresses, a list of partners, an award | The page the address leads to |

Rules worth stating, each a proposal until the person agrees unless a source is named:

- **The film opens on something that happens.** In a feed the first half second is the picture people decide by. A logo or a black frame tells them nothing.
- **Captions are always there** when somebody speaks. A standard: WCAG 2.2, 1.2.2 for recorded films. They stand on a solid ground in the brand's colors, so they can be read on any picture, and they are delivered as a file (`.srt` or `.vtt`) as well, for search, translation and people who set their own size.
- **Two lines at most, 42 characters in a line, 17 characters a second, on screen between 5/6 of a second and 7 seconds.** That is Netflix's Timed Text Style Guide (its general page for lines and time; the reading speed for adult programs in Turkish and many other languages). Other languages have other numbers; look yours up there and record it. A brand may choose shorter.
- **A card stands still long enough to be read twice.** As a start: its characters divided by 17, plus one second, and never under two seconds.
- **The logo is on the end card, once, from its source file.** Not in a corner for the whole film, unless the place it runs asks for it. It does not spin, draw itself or shine, unless chapter 08 says so.
- **Text is set, never generated.** An image or video model draws letters that look right and are not. Titles, names and captions come from the cards.
- **One kind of cut.** A hard cut, or one named transition from the motion tokens. A film with five transitions has none.
- **No more than three flashes in a second.** A standard: WCAG 2.2, 2.3.1. It can set off a seizure.
- **Nothing starts to sound by itself** for longer than three seconds without a way to stop it. A standard: WCAG 2.2, 1.4.2.
- **What only the picture shows is also said,** or described: WCAG 2.2, 1.2.5.

## 3. People, places, music

- A person in a film agrees in writing to this film and to where it runs (`../standards.md`, section 18). A voice is as personal as a face: a cloned voice or a made-up presenter needs the consent of the person it comes from and is named as artificial on the screen. The law on this differs by country and changes; leave the question to the organization's lawyers and list it in chapter 14.
- A generated picture never shows the brand's product, building, staff or customers as if they had been filmed. It is allowed where the book allows generated images (section 10 of the standards), with its label.
- Music has a license that covers the place and the time it runs. Record title, license and end date in `film.music`. A track from a platform's own library is often licensed for that platform only.
- Loudness is asked for by whoever shows the film, and they differ: European television asks for -23 LUFS (EBU R 128), audio services recommend their own. Ask, record the target and its source, and measure the finished film.

## 4. A film somebody admires

```bash
python scripts/film_check.py beats reference.mp4 --out film/reference
```

It cuts the film into its shots and writes a table with the start and length of each, how many fall into each third, how soon the first cut comes, and one picture of every shot. Watch it with the table open and fill in what happens, which words are on screen and what is heard. Then name the three to five moves that make this edit what it is.

Take the moves that fit the brand's character and say them as values. Never take the pictures, the words, the music or the joke. For a single movement inside the film, use `motion_read.py video`.

## 5. Record it

```json
"film": {
  "use": "Short stories from the workshop, and one film a year for the fair",
  "formats": [
    {"name": "Fair", "size": "1920x1080", "maxSeconds": 90, "safe": {"top": 5, "right": 5, "bottom": 5, "left": 5}, "source": "EBU R 95"},
    {"name": "Reels", "size": "1080x1920", "maxSeconds": 30, "safe": {"top": 14, "right": 6, "bottom": 35, "left": 6},
     "source": "Meta Ads Guide, Instagram Reels, read 2026-12-30"}],
  "captions": {"maxLines": 2, "maxChars": 42, "maxPerSecond": 17, "source": "Netflix Timed Text Style Guide"},
  "loudness": {"target": -23, "tolerance": 0.5, "truePeak": -1, "source": "EBU R 128, asked for by the broadcaster"},
  "cards": [{"name": "Name", "file": "film/name.html", "seconds": 4}],
  "project": "film/projects/"
}
```

The rules themselves go into `rules` like every other, with a source and a reason.

## 6. On the pages

- One page with the film in time: a strip from the first picture to the end card, with where each card comes and how long it stands.
- One page for each card, on a real picture, at the shape it runs in, with the safe area drawn once and named.
- One page with the captions on a light, a dark and a busy picture.
- Wrong use, shown: a caption under the platform's buttons, a name on a face, a logo as the first picture, a generated word.
- In the HTML book a short film may play, with a control to stop it. In the PDF show its frames and say where the film is kept.

## 7. Before a film goes out

```bash
python scripts/template_check.py film/ --brand brand.json --sheet check/film-cards.png
python scripts/film_check.py check film.mp4 --brand brand.json --format Reels --captions film.vtt --out check/film
```

The second one checks size and length, the captions (lines, speed, time, gaps), loudness, flashes and the first half second, and draws a sheet of frames with the safe area on it. Look at that sheet: nothing cut, nothing under the line, nothing on a face, the end card long enough. What no script hears: whether the captions say what is said. Somebody watches it once with the sound on, and once with it off.

**Keep the project, not only the film.** Beside every finished film stands a folder with the takes, the script, the cards, the caption file, the licenses and one line on how it is put together again. The next change is a name or a date, and without the folder it is a new film.
