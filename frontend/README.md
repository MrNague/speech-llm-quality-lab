# Interface

React and Vite. It follows `docs/design`: five pages, light and dark, desktop first.

```powershell
npm ci
npm run dev      # http://localhost:5173
npm run lint
npm run build
```

Real data and recordings come from the API: `python -m backend` in the root folder (see `backend/README.md`).

## Build a page with the shared parts

Open <http://localhost:5173/components> while `npm run dev` runs: it shows every part. The page is not in the build.

| Part | Use |
|---|---|
| `Card`, `CardHeader` | Every block. `tone="written"` or `tone="spoken"` adds the colored side |
| `Button`, `IconButton` | `variant="secondary"`, or `as={Link}` for a link. An icon needs a `label` |
| `Segmented` | One choice among a few: method, severity, score |
| `Tabs` | Tabs with their panel |
| `Mark`, `DiffText` | A highlighted word, or the whole difference between two texts |
| `AudioPlayer` | Play button, waveform of the real file and time |
| `PassageRow` | A retrieved passage with rank, source and score |
| `Badge`, `Checkbox`, `SampleLabel` | Status, checkbox, and the "Sample data" label |

Layout and text classes are in `src/index.css`: `page-head`, `stack`, `split`, `pair`, `between`, `filters`,
`facts`, `numbers`, `alignment`, `kinds`, `criterion`, `note`, `label`, `mono`, `quote`.

## Rules

- **Colors only from the variables** at the top of `src/index.css`, also in Tailwind: `text-mute`, `bg-card`. Otherwise dark mode breaks.
- **Blue is the written question, orange the spoken one.** Never use color alone: say which text it is in a title or a label, as `DiffText` does.
- A missing value is "Not available", never 0. Invented values keep the "Sample data" label.
- Everything must work with the keyboard: use real buttons and links. In the player and the tabs, use the left and right arrows.

The Space Grotesk font is in `src/assets/fonts` with its license (SIL Open Font License 1.1).
Regression, Reports and Configuration are paused and have no address. `pages/Report.jsx` is kept for later.
