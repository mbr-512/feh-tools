// See https://observablehq.com/framework/config for documentation.
export default {
  title: "FEH Tools",
  root: "src",
  // Light/dark follows the visitor's system setting; "alt" + "wide" give the dashboard layout used by tool pages.
  theme: ["air", "near-midnight", "alt", "wide"],
  sidebar: false,
  pager: false,
  toc: false,
  search: false,
  head: '<link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>⚔️</text></svg>">',
  footer: `Data from the <a href="https://feheroes.fandom.com/wiki/List_of_Heroes">Fire Emblem Heroes Wiki</a>,
    licensed <a href="https://www.fandom.com/licensing">CC BY-SA</a>; derived data is shared under the same license.
    Unofficial fan project, not affiliated with Nintendo or Intelligent Systems.
    · <a href="https://github.com/mbr-512/feh-stats">Source on GitHub</a>`
};
