# Generated imagery

The skill can generate three kinds of image for the book. In every one of them the logo is placed from the source files and never generated, and every generated image is labeled as generated.

| Use | What it is for | Where it goes |
|---|---|---|
| `image-world` | Examples of the brand's image rules when the brand has no photo of that type yet | Chapter 10, labeled `GENERATED · EXAMPLE` |
| `wrong-use` | Real examples of the imagery the brand never uses (the banned list) | The Image world wrong-use page |
| `mockup-scene` | An empty surface (poster, screen, card, sign) for the logo and layouts to be placed on | Chapter 12 In use, labeled `MOCKUP` |

## Before generating

1. **Check the service.** `python scripts/image_gen.py plan jobs.json` tells you how many images the jobs make and which service will run them (OpenAI or Gemini, picked from `OPENAI_API_KEY` or `GEMINI_API_KEY`). With no key, use `prompts` mode and give the person the prompts.
2. **Ask before spending.** Generation spends the person's API credits. Tell them the number of images, the service, and what each set is for; run with `--yes` only after they agree. Generate a small first batch (one image per job), show it, then generate the rest.
3. **Write the jobs from the book's rules, not from taste.** Each prompt is built from `brand.json`: the image type, light, angle, crop and color treatment the Image world chapter sets. A prompt that cannot cite a rule is decoration.

## Writing prompts

### image-world
Describe the subject, the light, the angle, the crop and the color treatment exactly as the chapter states them. Then add the constraints that keep it honest:

- no logos, no text, no lettering, no signage;
- no people presented as the organization's staff or customers (if a portrait standard needs an example, show the framing with an anonymous subject and label it);
- never the organization's own product, building or site: a generated image must not stand in for something real that the reader could believe is the real thing. Use the brand's own renders and photos for those.

Example:
> Close detail of brushed aluminium and a matte black polymer edge, soft overcast north light from the left, camera at 30 degrees, shallow depth of field, cropped from the top-left corner so two edges leave the frame, desaturated with a slight cool cast. No text, no logos, no people.

### wrong-use
Ask for the banned subject plainly and generically, so the page shows what to avoid: "glowing blue circuit board with light streaks", "blue hologram of a human brain over a network", "handshake over a glowing globe". Never ask for a competitor's or any real organization's imagery. Each result becomes a tile with the usual two-line caption (`× what is wrong` / `Instead: …`).

### mockup-scene
Ask for the scene with the surface empty, flat and well lit, seen from the front or at a modest angle: "a blank matte white poster on a concrete wall, straight-on view, soft daylight, nothing printed on it". Then place the real logo or layout with:

```bash
python scripts/place_logo.py scene.png logo/source/lockup.svg \
  --corners "x1,y1 x2,y2 x3,y3 x4,y4" --out in-use/poster.png
```

Read the four corners of the surface from the scene (top-left, top-right, bottom-right, bottom-left). The script applies only a perspective transform: the logo's drawing, colors and proportions are unchanged, and the sidecar records the logo file's SHA-256. For a full layout (a slide, a page), render the layout to PNG first and place that instead of the logo.

Never ask the model to draw the logo, the wordmark or the brand's lettering into the scene, and never send the logo to an edit endpoint: any model redraws what it is given.

## After generating

- Look at every image before it goes into the book. Reject it if it contains text or letter-like marks, a logo, an identifiable person, a recognizable real product or place, or anything that contradicts the brand's own facts.
- Keep each image's sidecar `.json` (service, model, prompt, date). Add the image to `imagery.generated` in `brand.json`.
- Label it on the page: `GENERATED · EXAMPLE` for image-world, `GENERATED · WRONG USE` for wrong-use tiles, `MOCKUP · GENERATED SCENE` for mockups. The label is part of the figure, in the label face.
- Generated image-world examples are placeholders for real photography: list each one in chapter 13 under **Still needed**, with the shot that replaces it.
