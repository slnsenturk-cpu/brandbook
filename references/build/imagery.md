# Imagery: direction options and generated images

Two parts: the direction options the person picks from before any chapter is written, and the images the skill can generate for the book.

## Direction options

After the logo is measured (intake) and before any chapter is written, the person picks a direction from an options board, in two sittings: **visual language and typography first**, because everything else has to fit them, then iconography, illustration and photography. Each direction becomes the rules of its chapter (05, 04, 07, 10, 11); the ones not picked are kept on that chapter's Considered directions page. Leave out what the brand has already decided: a brand with a typeface gets no typography row.

### What every option carries

- Two or three options per area, never one: a single option is a decision made for the person.
- A short reason, one or two sentences, tied to something measured or stated: the logo's stroke weight, corner radius, width or palette as `scripts/logo_inspect.py --measure` reports them (`mark_stroke_over_mark`, `letter_stroke_over_letters`, `w_h`, colors), corners read from the SVG (the radius at bar ends and joins), or the audience the strategy names. "Feels modern" is not a reason.
- What it gives up, in the same reason when it matters. The person picks better when the cost is on the card.
- The best fit marked `"recommended": true`, so an unattended run has a pick and an attended one has a recommendation.

### Would another company get the same answer?

A direction that would suit any company in the field is not a direction yet. It is what comes first to everybody, and to a tool before anybody else. Three steps, in this order, for visual language and typography, and wherever else it helps:

1. **Write down what anybody would propose** for this brief before drawing anything: the motif, the color, the kind of picture, the face. One or two sentences under `expected` in the area. The scan of the field (`intake.md`, section 4) has most of it already.
2. **Draw, then put another name on it.** Take the logo off and imagine a competitor's in its place. When nothing would be wrong, start again. When something would be wrong, that is the reason the option exists: write it under `own`, as a fact about the brand and not as a wish ("The shelf numbers are the shop's own; no other shop has them").
3. **Ask for the same thing without the brand's name.** Write the brief again with the name and the logo left out and see what comes. An option that comes out of both briefs belongs to neither.

An expected answer can be right. A bank may be blue because its owner wants to be read as a bank. Then its reason says so, and the difference has to come from somewhere else on the card.

The board prints `expected` beside the row and `own` on the card, and the script names an option without one. Then run `python scripts/look_check.py options/board.html`: it lists the devices that turn up on every generated page (labels in spaced capitals, a monospace face for captions, the same soft card everywhere). Take out what nobody chose.

**One bold thing.** Of the parts of a direction, one is the thing people remember; the others are quiet. Before the board goes out, take one device away from every option. If it is not missed, leave it out.

### Visual language

The one idea that makes a piece recognizable with the logo covered. It is the most argued decision in a book, and the one most often made by looking at a single beautiful picture.

- **Start from what the organization does or knows,** not from a mood: its own data, its material, its process, a detail of the logo. Write what each option stands for in one sentence. An idea that needs a paragraph will not be understood on a poster.
- **Show every option at work on the same two to four surfaces** (for example a post, a poster, a card), with the same words. A single hero picture shows what the idea looks like once; the same surfaces show whether it lasts. The script warns when the surfaces differ.
- **The options are different ideas,** not one idea in three colors.
- Say what each costs: who can draw it, what it needs each time (a figure, a photo), where it fails (very small, one color, print), and who else uses it. Search before you call something distinctive, and say where you looked.
- When the person brings references, name what they share before drawing, and draw the idea one step further. Never rebuild a reference. Write down for each what is taken as an idea and what is left, before the first line is drawn (`references` in `brand.json`; `../standards.md`, section 25). Before delivery the finished pages are laid beside it.
- Record what is turned down with the reason in the person's words. The next round is drawn against that list.

### Typography

- The same headline, paragraph and figures in every option, in the brand's own words and at the same sizes, so the person compares faces and not sentences.
- `letters` holds the characters of every language the brand writes in. With `--png` the script names a font that did not load and the letters a face lacks, on the board as well.
- The license of each family is on the card. A face that may not be used on a website or passed to an agency is no option, however good it looks.
- State what each choice costs: one family or two, weights available, how it behaves in long text, at 12 px and on a poster.

### Iconography

Render the same ten icons from three real, openly licensed sets in the brand colors:

```bash
python scripts/direction_board.py icons --out options/icons --sets lucide phosphor:bold tabler:1.5
```

- The default ten (home, search, user, settings, mail, calendar, download, chart, lock, arrow right) cover navigation, actions and data. Swap in icons the brand needs (`--icons`, and `--map names.json` where a set names one differently); keep the same ten across all three sets.
- Choose sets and variants that differ in a way the logo makes relevant: stroke weight against the mark's stroke, rounded against square terminals against the logo's corners, outline against fill. Phosphor takes a weight (`phosphor:bold`); stroke sets take a stroke width (`tabler:1.5`).
- The script pins each set to the version it downloads and records the license from the set's own `package.json` in `sets.json`. That record goes into the chapter. Files stay as published; color and stroke width are applied on the board.
- The board measures each set's stroke on the rendered icons as a share of the icon box. Quote it in the reason next to the logo's stroke.

### Illustration

- "None" is always one option: no illustration, with what carries the pages instead (photography, the mark, the brand world).
- Every other option is a small SVG sample (about 428 x 240) drawn from the logo's geometry and palette: the mark's angles, its stroke as a share of the shape's height, its corner radius, its colors and at most one tint. Draw it yourself in SVG; never ask an image model for it, and never trace or reuse the logo itself as the illustration.
- Each sample shows one scene the brand will actually need (a product, a route, a step), so the style is judged at work.
- **After the pick, draw two more in the same style, then measure the three:** `python scripts/illustration_check.py options/illustration-*.svg --measure` prints the record for `illustration` in `brand.json`. The person decides which of the numbers are meant (`../standards.md`, section 24). From then on every drawing is compared with them.

### Photography

- Each direction is a card: light, framing, subject, color grade, and a strip of grade swatches.
- **After the pick, separate what stays from what changes** (`../standards.md`, section 10): four to six constants into `imagery.constants`, and what is different in every picture into `imagery.varies`, each with two or three examples from the brand's own work. These two lists become a page of chapter 11, the shot list, and the prompts.
- Generated examples are added only when an image API key is set and the person says yes to the credits (principle 9): tell them the count and the service first. They are labeled "Generated example" on the board and follow every rule under "Writing prompts" below. With no key, or no yes, the cards stand alone.

### The board and the pick

Write `options/directions.json` (brand colors, the measured traits, the palette and the areas of this sitting with their options; `"category"` with the path of `category.json` puts the field above them), then:

```bash
python scripts/direction_board.py render options/directions.json --out options/board.html --png options/board.png
```

- Write the board in the person's language: `"lang"` and `"labels"` in `directions.json` translate its own words.
- Send the board image and ask for the picks in one message, in the same one-round style as the intake: one question per area, the options by letter, the recommended one first. The person can also combine or reject; record what they say.
- When no one answers, set `"unattended": true`, which lists each recommended pick and its reason at the top of the board, and go on with those picks. Put them in the Assumptions list as well.
- Record each area in `brand.json` under `directions`: the options with their reasons, the pick, who picked it (`person` or `assumed`) and the date.

## Generated images

The skill can generate three kinds of image for the book. In every one of them the logo is placed from the source files and never generated, and every generated image is labeled as generated.

| Use | What it is for | Where it goes |
|---|---|---|
| `image-world` | Examples of the brand's image rules when the brand has no photo of that type yet | Chapter 10, labeled "Generated example" |
| `wrong-use` | Real examples of the imagery the brand never uses (the banned list) | The Image world wrong-use page |
| `mockup-scene` | An empty surface (poster, screen, card, sign) for the logo and layouts to be placed on | Chapter 13 In use, labeled "Mockup" |

### Before generating

1. **Check the service.** `python scripts/image_gen.py plan jobs.json` tells you how many images the jobs make and which service will run them (OpenAI or Gemini, picked from `OPENAI_API_KEY` or `GEMINI_API_KEY`). With no key, use `prompts` mode and give the person the prompts.
2. **Ask before spending.** Generation spends the person's API credits. Tell them the number of images, the service, and what each set is for; run with `--yes` only after they agree. Generate a small first batch (one image per job), show it, then generate the rest.
3. **Write the jobs from the book's rules, not from taste.** With `imagery.constants` and `imagery.varies` on record a job names only its scene, and `--brand brand.json` writes the prompt, so every picture gets the same words for what they have in common:

   ```json
   {"id": "world-hands-01", "use": "image-world", "scene": {"task": "tying a parcel", "product": "a notebook", "place": "a back room in winter"}}
   ```

   It stops at a scene with a gap and at two jobs that show the same one. Otherwise each prompt is built from `brand.json`: the image type, light, angle, crop and color treatment the Image world chapter sets. A prompt that cannot cite a rule is decoration.

### Writing prompts

#### image-world
Describe the subject, the light, the angle, the crop and the color treatment exactly as the chapter states them. Then add the constraints that keep it honest:

- no logos, no text, no lettering, no signage;
- no people presented as the organization's staff or customers (if a portrait standard needs an example, show the framing with an anonymous subject and label it);
- never the organization's own product, building or site: a generated image must not stand in for something real that the reader could believe is the real thing. Use the brand's own renders and photos for those.

Example:
> Close detail of brushed aluminium and a matte black polymer edge, soft overcast north light from the left, camera at 30 degrees, shallow depth of field, cropped from the top-left corner so two edges leave the frame, desaturated with a slight cool cast. No text, no logos, no people.

#### wrong-use
Ask for the banned subject plainly and generically, so the page shows what to avoid: "glowing blue circuit board with light streaks", "blue hologram of a human brain over a network", "handshake over a glowing globe". Never ask for a competitor's or any real organization's imagery. Each result becomes a tile with the usual two-line caption (`× what is wrong` / `Instead: …`).

#### mockup-scene
Ask for the scene with the surface empty, flat and well lit, seen from the front or at a modest angle: "a blank matte white poster on a concrete wall, straight-on view, soft daylight, nothing printed on it". Then place the real logo or layout with:

```bash
python scripts/place_logo.py scene.png logo/source/lockup.svg \
  --corners "x1,y1 x2,y2 x3,y3 x4,y4" --out in-use/poster.png
```

Read the four corners of the surface from the scene (top-left, top-right, bottom-right, bottom-left). The script applies only a perspective transform: the logo's drawing, colors and proportions are unchanged, and the sidecar records the logo file's SHA-256. For a full layout (a slide, a page), render the layout to PNG first and place that instead of the logo.

Never ask the model to draw the logo, the wordmark or the brand's lettering into the scene, and never send the logo to an edit endpoint: any model redraws what it is given.

#### A box, a mug, a card: model it instead

A flat transform cannot follow the curve of a mug, and nobody knows where the light of a generated picture comes from. For objects like these, use real 3D:

```bash
python scripts/mockup_3d.py --box logo/source/mark-white.svg@#14532D --mug logo/source/mark.svg@#FFFFFF \
  --cards logo/source/lockup.svg@#FFFFFF --quick --out in-use/things.png
```

Each object takes a logo file and its own color. The logo is laid on the object as it is, and perspective, curve, light and shadow are computed. No image model, no credits, nothing leaves the computer. It measures how large each logo came out and fails when one is covered or cut. Run it with `--quick` first, look at the arrangement, then without.

It needs Blender, which is free and takes several hundred megabytes. **Ask before installing it,** and only when the brand uses one of these things (the list of places, `intake.md`). With no yes, show the object as a flat drawing with its measures. Label on the page: "Mockup, 3D scene". The color of a lit object is never the color value: the page prints the value beside it.

### After generating

- Look at every image before it goes into the book. Reject it if it contains text or letter-like marks, a logo, an identifiable person, a recognizable real product or place, or anything that contradicts the brand's own facts.
- Keep each image's sidecar `.json` (service, model, prompt, date). Add the image to `imagery.generated` in `brand.json`.
- Label it on the page: "Generated example" for image-world, "Generated, wrong use" for wrong-use tiles, "Mockup, generated scene" for mockups. The label is part of the figure, in the brand's label style and the book's language.
- Generated image-world examples are placeholders for real photography: list each one in chapter 14 under **Still needed**, with the shot that replaces it.
