# ktl-website, the bundle's website

This page is for anyone who wants a bundle that people can browse.

`ktl-website` builds a website for the bundle, and it is optional. The site has a page for each concept with its trust label, a health page, a knowledge graph, and search by trust and type.

| | |
| --- | --- |
| **Played by** | the [`ktl-website`](../../skills/ktl-website/SKILL.md) skill, an agent |
| **Runs** | once, after the [sidecar](sidecar.md), and again to repair or update the site |
| **Writes** | `website/`, a Hugo site, or `ktl-website/` where `website/` is another site's, and a workflow that publishes it to GitHub Pages |
| **Never** | writes into the bundle, the README or the docs |

## Ask it

- "Publish the knowledge bundle as a website."
- "Update the website this skill installed."

## Lead with an exhibit

To lead the site with a tool of your own, such as an upgrade planner, a timetable or a calculator, commit an `exhibit.json` beside it:

```json
{
  "kind": "Upgrade planner",
  "title": "Plan an upgrade",
  "lead": "Say which version you run, and see the steps to the newest one.",
  "pages": "dist",
  "build": "npm ci && npm run build"
}
```

`pages` is the folder of the finished pages, and `build` is the command that writes them. The workflow runs it in a fresh checkout, so the command installs what it needs first. Leave both out when the card lies among the pages. The [inputs page](../../skills/ktl-website/references/inputs.md#the-home-page) lists the card's other fields.

The site shows the pages at `/exhibit/`, beside its navigation. They have a line of their own there, below the guide, and a button in the header, each named by `kind`, else by `title`. On their page the parts of the navigation are closed. The home page opens with the card.

The pages run their own scripts at the site's address, so review them as you review any code.

## Where the rest is written

- **What it needs installed**: [install.md](../install.md#what-each-skill-needs).
- **What the site finds by itself**: the skill's [inputs page](../../skills/ktl-website/references/inputs.md).
- **The few values the site takes**: the skill's [customising page](../../skills/ktl-website/references/customising.md).
- **Another forge than GitHub**: the skill's [deploy page](../../skills/ktl-website/references/deploy.md#another-forge).
- **Sites built this way**: [this repository's own](https://w3id.org/ktl/).
