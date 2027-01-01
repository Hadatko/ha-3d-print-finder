// Sidebar panel of 3D Print Finder. Plain JavaScript on purpose: no build step,
// so the file in the repository is exactly the file Home Assistant serves.
//
// Everything that comes from the model sites is written with textContent or
// set as a property, never as HTML.

const SITES = [
  { id: "printables", name: "Printables" },
  { id: "makerworld", name: "MakerWorld" },
  { id: "crealitycloud", name: "Creality Cloud" },
  { id: "thingiverse", name: "Thingiverse" },
  { id: "sketchfab", name: "Sketchfab" },
  { id: "cults3d", name: "Cults3D" },
  { id: "myminifactory", name: "MyMiniFactory" },
];

// Thingiverse, Cults3D and MyMiniFactory answer only after a key is added, so a
// fresh install starts without them instead of starting with an error. Sketchfab
// is off because it is a general 3D site and many of its models do not print.
const DEFAULT_SITES = ["printables", "makerworld", "crealitycloud"];
// Sites that hand their files over. The same list is in const.py.
const FILE_SITES = ["makerworld", "thingiverse"];
const SORTS = ["relevance", "popular", "newest"];
// Their search has no sort option the service knows of, and ignores the choice.
const UNSORTED_SITES = ["makerworld", "crealitycloud"];
// Time to tick several boxes before the sites are asked again.
const REFRESH_DELAY_MS = 700;
const STORAGE_KEY = "ha-3d-print-finder";
// Home Assistant's page of this integration, where "Configure" takes the keys.
const SETTINGS_PATH = "/config/integrations/integration/ha_3d_print_finder";

const TEXT = {
  en: {
    title: "3D Print Finder",
    placeholder: "What do you want to print?",
    search: "Search",
    sites: "Search on",
    free: "Free only",
    sort: "Sort",
    sort_relevance: "Best match",
    sort_popular: "Popular",
    sort_newest: "Newest",
    no_sort: "Not sorted: {sites}. These sites keep their own order.",
    start: "Type what you are looking for and choose the sites to search.",
    pick: "Choose at least one site.",
    empty: "Nothing found. Try fewer or different words.",
    searching: "Searching…",
    more: "More results",
    retry: "Try again",
    by: "by {name}",
    likes: "Likes",
    downloads: "Downloads",
    paid: "Paid",
    nsfw: "18+",
    settings: "Open settings",
    open: "Opens {site} in a new tab",
    site_needs_sign_in: "{site} needs a key. An administrator adds it in the settings of this integration.",
    site_blocked: "{site} did not let the request through (bot check).",
    site_rate_limited: "{site} is limiting requests. Try again in a while.",
    site_error: "{site} did not answer.",
    not_loaded: "The search service is not connected. Check the integration in Settings.",
    invalid_auth: "The search service refused the access token. An administrator has to enter a new one.",
    cannot_connect: "The search service is not reachable. Check that it is running.",
    error: "The search failed. Try again.",
    orca: "Open in OrcaSlicer",
    loading: "Loading the files…",
    choose: "Which file do you want to open?",
    thanks: "Do you like a model? Open it on its website and thank the author with a like, a boost or a photo of your print.",
    no_files: "This model has no file OrcaSlicer can open.",
    preparing: "Preparing the file…",
    opened: "OrcaSlicer should open now. It has to be installed on this computer.",
    again: "Open OrcaSlicer",
    thank: "Thank the author on {site}",
    close: "Close",
    file_needs_sign_in: "{site} gives files only after signing in. An administrator signs in on the search service's own page, or adds a key in the settings of this integration.",
    file_error: "{site} did not give the file. Open the model on its website.",
  },
  cs: {
    title: "3D Print Finder",
    placeholder: "Co chcete vytisknout?",
    search: "Hledat",
    sites: "Hledat na",
    free: "Jen zdarma",
    sort: "Řadit",
    sort_relevance: "Nejlepší shoda",
    sort_popular: "Oblíbené",
    sort_newest: "Nejnovější",
    no_sort: "Bez řazení: {sites}. Tyto stránky mají vlastní pořadí.",
    start: "Napište, co hledáte, a vyberte stránky k prohledání.",
    pick: "Vyberte alespoň jednu stránku.",
    empty: "Nic nenalezeno. Zkuste méně slov nebo jiná slova.",
    searching: "Hledám…",
    more: "Další výsledky",
    retry: "Zkusit znovu",
    by: "autor {name}",
    likes: "Oblíbení",
    downloads: "Stažení",
    paid: "Placené",
    nsfw: "18+",
    settings: "Otevřít nastavení",
    open: "Otevře {site} na nové kartě",
    site_needs_sign_in: "{site} vyžaduje klíč. Přidá ho správce v nastavení této integrace.",
    site_blocked: "{site} dotaz nepustil (ochrana proti robotům).",
    site_rate_limited: "{site} omezuje počet dotazů. Zkuste to za chvíli.",
    site_error: "{site} neodpověděl.",
    not_loaded: "Vyhledávací služba není připojena. Zkontrolujte integraci v Nastavení.",
    invalid_auth: "Vyhledávací služba odmítla token. Správce musí zadat nový.",
    cannot_connect: "Vyhledávací služba není dostupná. Zkontrolujte, zda běží.",
    error: "Hledání selhalo. Zkuste to znovu.",
    orca: "Otevřít v OrcaSliceru",
    loading: "Načítám soubory…",
    choose: "Který soubor chcete otevřít?",
    thanks: "Líbí se vám model? Otevřete ho na původní stránce a oceňte autora: dejte mu like, boost nebo přidejte fotku výtisku.",
    no_files: "Tento model nemá soubor, který by OrcaSlicer otevřel.",
    preparing: "Připravuji soubor…",
    opened: "OrcaSlicer by se měl otevřít. Musí být nainstalovaný v tomto počítači.",
    again: "Otevřít OrcaSlicer",
    thank: "Ocenit autora na {site}",
    close: "Zavřít",
    file_needs_sign_in: "{site} dává soubory jen po přihlášení. Správce se přihlásí na vlastní stránce vyhledávací služby, nebo přidá klíč v nastavení této integrace.",
    file_error: "{site} soubor nevydal. Otevřete model na jeho webu.",
  },
  sk: {
    title: "3D Print Finder",
    placeholder: "Čo chcete vytlačiť?",
    search: "Hľadať",
    sites: "Hľadať na",
    free: "Len zadarmo",
    sort: "Zoradiť",
    sort_relevance: "Najlepšia zhoda",
    sort_popular: "Obľúbené",
    sort_newest: "Najnovšie",
    no_sort: "Bez zoradenia: {sites}. Tieto stránky majú vlastné poradie.",
    start: "Napíšte, čo hľadáte, a vyberte stránky na prehľadanie.",
    pick: "Vyberte aspoň jednu stránku.",
    empty: "Nič sa nenašlo. Skúste menej slov alebo iné slová.",
    searching: "Hľadám…",
    more: "Ďalšie výsledky",
    retry: "Skúsiť znova",
    by: "autor {name}",
    likes: "Obľúbenia",
    downloads: "Stiahnutia",
    paid: "Platené",
    nsfw: "18+",
    settings: "Otvoriť nastavenia",
    open: "Otvorí {site} na novej karte",
    site_needs_sign_in: "{site} vyžaduje kľúč. Pridá ho správca v nastavení tejto integrácie.",
    site_blocked: "{site} dotaz nepustil (ochrana proti robotom).",
    site_rate_limited: "{site} obmedzuje počet dotazov. Skúste to o chvíľu.",
    site_error: "{site} neodpovedal.",
    not_loaded: "Vyhľadávacia služba nie je pripojená. Skontrolujte integráciu v Nastaveniach.",
    invalid_auth: "Vyhľadávacia služba odmietla token. Správca musí zadať nový.",
    cannot_connect: "Vyhľadávacia služba nie je dostupná. Skontrolujte, či beží.",
    error: "Hľadanie zlyhalo. Skúste to znova.",
    orca: "Otvoriť v OrcaSliceri",
    loading: "Načítavam súbory…",
    choose: "Ktorý súbor chcete otvoriť?",
    thanks: "Páči sa vám model? Otvorte ho na pôvodnej stránke a oceňte autora: dajte mu like, boost alebo pridajte fotku výtlačku.",
    no_files: "Tento model nemá súbor, ktorý by OrcaSlicer otvoril.",
    preparing: "Pripravujem súbor…",
    opened: "OrcaSlicer by sa mal otvoriť. Musí byť nainštalovaný v tomto počítači.",
    again: "Otvoriť OrcaSlicer",
    thank: "Oceniť autora na {site}",
    close: "Zavrieť",
    file_needs_sign_in: "{site} dáva súbory len po prihlásení. Správca sa prihlási na vlastnej stránke vyhľadávacej služby, alebo pridá kľúč v nastavení tejto integrácie.",
    file_error: "{site} súbor nevydal. Otvorte model na jeho webe.",
  },
};

const STYLE = `
:host { display: block; min-height: 100%; background: var(--primary-background-color); color: var(--primary-text-color); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
header { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; height: var(--header-height, 56px); padding: 0 12px; background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff); border-bottom: var(--app-header-border-bottom, none); }
header h1 { margin: 0 0 0 12px; font-size: 20px; font-weight: 400; }
main { max-width: 1400px; margin: 0 auto; padding: 16px; }
form { padding: 16px; background: var(--ha-card-background, var(--card-background-color, #fff)); border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color)); border-radius: var(--ha-card-border-radius, 12px); }
.row { display: flex; gap: 12px; }
input[type=search] { flex: 1; min-width: 0; height: 48px; padding: 0 16px; font: inherit; font-size: 16px; color: inherit; background: var(--secondary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; }
button { height: 48px; padding: 0 24px; font: inherit; font-weight: 500; cursor: pointer; color: var(--text-primary-color, #fff); background: var(--primary-color); border: 0; border-radius: 8px; }
button:disabled { opacity: .5; cursor: default; }
:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
fieldset { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 20px; margin: 12px 0 0; padding: 0; border: 0; }
legend { float: left; margin-right: 20px; padding: 0; color: var(--secondary-text-color); }
label { display: inline-flex; align-items: center; gap: 8px; min-height: 40px; cursor: pointer; }
input[type=checkbox] { width: 18px; height: 18px; margin: 0; accent-color: var(--primary-color); }
.filters { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 24px; }
select { height: 40px; padding: 0 8px; font: inherit; color: inherit; background: var(--secondary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; }
.hint { font-size: 13px; color: var(--secondary-text-color); }
.notes { margin: 16px 0 0; padding: 12px 16px; border-radius: 8px; background: var(--secondary-background-color); border-left: 4px solid var(--warning-color, #ffa600); }
.notes p { margin: 0; } .notes a, .thanks a { color: var(--primary-color); } .notes p + p { margin-top: 4px; }
.message { padding: 48px 16px; text-align: center; color: var(--secondary-text-color); }
.message.error { color: var(--error-color); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; margin-top: 16px; }
.card { display: flex; flex-direction: column; overflow: hidden; background: var(--ha-card-background, var(--card-background-color, #fff)); border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color)); border-radius: var(--ha-card-border-radius, 12px); }
.card:hover { border-color: var(--primary-color); }
.link { display: flex; flex: 1; flex-direction: column; color: inherit; text-decoration: none; }
.orca { display: flex; align-items: center; justify-content: center; gap: 8px; height: 44px; padding: 0 8px; font-size: 14px; color: var(--primary-color); background: none; border-top: 1px solid var(--divider-color); border-radius: 0; }
.orca:focus-visible, .link:focus-visible { outline-offset: -2px; } .orca ha-icon { --mdc-icon-size: 18px; }
/* OrcaSlicer is a desktop program; a phone has nothing to open the link with. */
@media (hover: none) and (pointer: coarse) { .orca { display: none; } }
dialog { width: min(480px, calc(100vw - 24px)); max-height: calc(100dvh - 48px); padding: 20px; overflow: hidden; color: var(--primary-text-color); background: var(--ha-card-background, var(--card-background-color, #fff)); border: 0; border-radius: var(--ha-card-border-radius, 12px); box-shadow: 0 8px 32px rgba(0, 0, 0, .4); }
/* Only the list scrolls, so the message and the buttons stay in view. */
dialog[open] { display: flex; flex-direction: column; }
dialog::backdrop { background: rgba(0, 0, 0, .5); }
dialog h2 { margin: 0 0 12px; font-size: 18px; font-weight: 500; overflow-wrap: anywhere; } dialog p { margin: 0 0 12px; color: var(--secondary-text-color); } dialog p.error { color: var(--error-color); }
.files { display: grid; gap: 8px; min-height: 0; overflow: auto; }
.thanks { margin: 16px 0 0; text-align: center; color: var(--secondary-text-color); }
.files button { display: flex; align-items: center; justify-content: space-between; gap: 12px; height: auto; min-height: 48px; padding: 8px 16px; font-weight: 400; text-align: left; color: inherit; background: var(--secondary-background-color); }
.files span { overflow-wrap: anywhere; } .files small { flex: none; color: var(--secondary-text-color); }
.actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }
.actions button { color: var(--primary-color); background: none; }
.actions a { display: inline-flex; align-items: center; height: 48px; padding: 0 24px; font-weight: 500; color: var(--text-primary-color, #fff); text-decoration: none; background: var(--primary-color); border-radius: 8px; }
.pic { position: relative; aspect-ratio: 4 / 3; background: var(--secondary-background-color); }
.pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.badges { position: absolute; top: 8px; left: 8px; display: flex; gap: 4px; }
.badge { padding: 2px 8px; font-size: 12px; font-weight: 500; color: #fff; background: rgba(0, 0, 0, .7); border-radius: 12px; }
.body { display: flex; flex: 1; flex-direction: column; gap: 4px; padding: 12px; }
.name { display: -webkit-box; overflow: hidden; font-weight: 500; line-height: 1.35; overflow-wrap: anywhere; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
.meta { overflow: hidden; font-size: 13px; color: var(--secondary-text-color); text-overflow: ellipsis; white-space: nowrap; }
.stats { display: flex; gap: 16px; margin-top: auto; padding-top: 4px; font-size: 13px; color: var(--secondary-text-color); }
.stats span { display: inline-flex; align-items: center; gap: 4px; }
.stats ha-icon { --mdc-icon-size: 16px; }
.skeleton { height: 260px; animation: pulse 1.4s ease-in-out infinite; }
@keyframes pulse { 50% { opacity: .45; } }
@media (prefers-reduced-motion: reduce) { .skeleton { animation: none; } }
.more { display: flex; justify-content: center; margin: 24px 0; }
@media (max-width: 600px) {
  main { padding: 8px; } form { padding: 12px; } button.go { padding: 0 16px; }
  .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-top: 8px; }
  legend { float: none; width: 100%; }
}
`;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}

function loadChoice() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    const known = SITES.map((site) => site.id).filter((id) => saved.sites.includes(id));
    return { sites: known, free: saved.free === true, sort: SORTS.includes(saved.sort) ? saved.sort : SORTS[0] };
  } catch {
    // Nothing saved yet, storage is blocked, or an older shape: use defaults.
    return { sites: [...DEFAULT_SITES], free: false, sort: SORTS[0] };
  }
}

class PrintFinderPanel extends HTMLElement {
  #hass;
  #narrow = false;
  #language;
  #menu;
  #ui;
  #choice = loadChoice();
  #query = "";
  // Goes up with every new search. An answer that carries an older number
  // belongs to a search the person has already replaced, and is dropped.
  #run = 0;
  // Whether the page shows a search that a changed filter should repeat.
  #searched = false;
  #refresh;

  // Home Assistant sets this on every state change in the house, many times a
  // second. Only the menu button needs each one; the page is drawn again only
  // when the language changes.
  set hass(hass) {
    this.#hass = hass;
    if (this.#menu) this.#menu.hass = hass;
    if (this.isConnected && this.#language !== hass.language) this.#render();
  }

  set narrow(narrow) {
    this.#narrow = narrow;
    if (this.#menu) this.#menu.narrow = narrow;
  }

  connectedCallback() {
    if (this.#hass && !this.#ui) this.#render();
  }

  disconnectedCallback() {
    clearTimeout(this.#refresh);
  }

  #t(key, values = {}) {
    const table = TEXT[(this.#hass.language || "en").split("-")[0]] || TEXT.en;
    return (table[key] ?? TEXT.en[key]).replace(/\{(\w+)\}/g, (_, name) => values[name]);
  }

  #render() {
    this.#run++;
    this.#searched = false;
    clearTimeout(this.#refresh);
    this.#language = this.#hass.language;
    const root = this.shadowRoot || this.attachShadow({ mode: "open" });

    this.#menu = document.createElement("ha-menu-button");
    this.#menu.hass = this.#hass;
    this.#menu.narrow = this.#narrow;

    const input = el("input", { type: "search", maxLength: 200, value: this.#query, placeholder: this.#t("placeholder"), autocomplete: "off", enterKeyHint: "search" });
    input.setAttribute("aria-label", this.#t("placeholder"));
    const go = el("button", { type: "submit", className: "go", textContent: this.#t("search") });

    const boxes = SITES.map((site) => {
      const box = el("input", { type: "checkbox", value: site.id, checked: this.#choice.sites.includes(site.id) });
      box.addEventListener("change", () => this.#filterChanged());
      return box;
    });
    const free = el("input", { type: "checkbox", checked: this.#choice.free });
    free.addEventListener("change", () => this.#filterChanged());
    const sort = el("select", {}, ...SORTS.map((id) => el("option", { value: id, textContent: this.#t(`sort_${id}`) })));
    sort.value = this.#choice.sort;
    sort.addEventListener("change", () => this.#filterChanged());
    const hint = el("span", { className: "hint" });

    const form = el(
      "form",
      {},
      el("div", { className: "row" }, input, go),
      el(
        "fieldset",
        {},
        el("legend", { textContent: this.#t("sites") }),
        ...boxes.map((box, i) => el("label", {}, box, SITES[i].name)),
      ),
      // On its own line, so it does not read as one more site.
      el("div", { className: "filters" }, el("label", {}, free, this.#t("free")), el("label", {}, this.#t("sort"), sort), hint),
    );
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      this.#search();
    });

    const notes = el("div", { className: "notes", hidden: true });
    const message = el("div", { className: "message", textContent: this.#t("start") });
    // Screen readers announce the state changes written here.
    message.setAttribute("role", "status");
    const grid = el("div", { className: "grid", hidden: true });
    const more = el("div", { className: "more", hidden: true });
    const thanks = el("p", { className: "thanks", hidden: true, textContent: this.#t("thanks") });

    this.#ui = { input, boxes, free, sort, hint, notes, message, grid, more, thanks };
    root.replaceChildren(
      el("style", { textContent: STYLE }),
      el("header", {}, this.#menu, el("h1", { textContent: this.#t("title") })),
      el("main", {}, form, notes, message, grid, thanks, more),
    );
    this.#showHint();
  }

  #showHint() {
    const names = this.#choice.sort === SORTS[0] ? [] : UNSORTED_SITES.filter((id) => this.#choice.sites.includes(id)).map((id) => this.#siteName(id));
    this.#ui.hint.textContent = names.length ? this.#t("no_sort", { sites: names.join(", ") }) : "";
  }

  #filterChanged() {
    this.#saveChoice();
    this.#showHint();
    clearTimeout(this.#refresh);
    // Repeats the last search, not a text that is still being typed.
    if (this.#searched) this.#refresh = setTimeout(() => this.#start(), REFRESH_DELAY_MS);
  }

  #saveChoice() {
    this.#choice = {
      sites: this.#ui.boxes.filter((box) => box.checked).map((box) => box.value),
      free: this.#ui.free.checked,
      sort: this.#ui.sort.value,
    };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.#choice));
    } catch {
      // Private browsing can refuse storage. The choice then lasts until reload.
    }
  }

  #showMessage(key, error = false) {
    const { message } = this.#ui;
    message.textContent = key ? this.#t(key) : "";
    message.classList.toggle("error", error);
    message.hidden = !key;
  }

  #search() {
    this.#query = this.#ui.input.value.trim();
    if (!this.#query) return this.#ui.input.focus();
    return this.#start();
  }

  #start() {
    clearTimeout(this.#refresh);
    this.#searched = true;
    if (!this.#choice.sites.length) {
      this.#run++;
      this.#ui.grid.hidden = this.#ui.thanks.hidden = this.#ui.more.hidden = this.#ui.notes.hidden = true;
      return this.#showMessage("pick", true);
    }
    // The choice is copied, so "more results" continues the search that was
    // made even if the boxes have been changed since.
    return this.#load({ query: this.#query, sites: [...this.#choice.sites], free_only: this.#choice.free, sort: this.#choice.sort });
  }

  async #load(request, cursor) {
    const run = ++this.#run;
    const { grid, more, notes, thanks } = this.#ui;
    if (!cursor) thanks.hidden = true;
    more.hidden = true;
    if (!cursor) {
      notes.hidden = true;
      this.#showMessage("searching");
      grid.replaceChildren(...Array.from({ length: 8 }, () => el("div", { className: "card skeleton" })));
      grid.hidden = false;
      grid.setAttribute("aria-busy", "true");
    } else {
      more.replaceChildren(el("button", { type: "button", disabled: true, textContent: this.#t("searching") }));
      more.hidden = false;
    }

    let result;
    try {
      result = await this.#hass.callWS({ type: "ha_3d_print_finder/search", ...request, ...(cursor ? { cursor } : {}) });
    } catch (error) {
      if (run !== this.#run) return;
      const key = ["not_loaded", "invalid_auth", "cannot_connect"].includes(error?.code) ? error.code : "error";
      grid.removeAttribute("aria-busy");
      // A failed "more" keeps the results that are already on the page.
      if (!cursor) grid.hidden = true;
      this.#showMessage(key, true);
      this.#showMore("retry", () => this.#load(request, cursor));
      return;
    }
    if (run !== this.#run) return;

    grid.removeAttribute("aria-busy");
    const cards = result.results.map((model) => this.#card(model));
    if (cursor) grid.append(...cards);
    else grid.replaceChildren(...cards);

    const failed = result.sites.filter((site) => !site.ok);
    notes.replaceChildren(...failed.map((site) => el("p", {}, this.#siteError(site))));
    // Only administrators can open that page.
    if (this.#hass.user?.is_admin && failed.some((site) => site.error === "needs_sign_in")) {
      notes.append(el("p", {}, el("a", { href: SETTINGS_PATH, textContent: this.#t("settings") })));
    }
    notes.hidden = !failed.length;

    grid.hidden = thanks.hidden = !grid.childElementCount;
    // "Nothing found" would be untrue when no site answered at all; the notes
    // above already say why there are no results.
    const answered = result.sites.some((site) => site.ok);
    this.#showMessage(grid.hidden && answered && !result.next ? "empty" : null);
    if (result.next) this.#showMore("more", () => this.#load(request, result.next));
  }

  #showMore(key, action) {
    const button = el("button", { type: "button", textContent: this.#t(key) });
    button.addEventListener("click", action);
    this.#ui.more.replaceChildren(button);
    this.#ui.more.hidden = false;
  }

  #size(bytes) {
    const [unit, value, maximumFractionDigits] = bytes < 1e6 ? ["kilobyte", Math.max(1, bytes / 1e3), 0] : ["megabyte", bytes / 1e6, 1];
    return new Intl.NumberFormat(this.#hass.language, { style: "unit", unit, maximumFractionDigits }).format(value);
  }

  #siteName(id) {
    return SITES.find((site) => site.id === id)?.name ?? id;
  }

  #siteError(site) {
    const key = `site_${site.error}`;
    return this.#t(key in TEXT.en ? key : "site_error", { site: this.#siteName(site.site) });
  }

  #stat(icon, key, value) {
    if (value === null) return null;
    const node = document.createElement("ha-icon");
    node.icon = icon;
    const text = new Intl.NumberFormat(this.#hass.language, { notation: "compact", maximumFractionDigits: 1 }).format(value);
    const stat = el("span", { title: this.#t(key) }, node, text);
    stat.setAttribute("aria-label", `${this.#t(key)}: ${text}`);
    return stat;
  }

  #card(model) {
    const site = this.#siteName(model.site);
    const picture = el("div", { className: "pic" });
    // Adult pictures are not loaded; the badge says why the place is empty.
    if (model.thumbnail && !model.nsfw) {
      // no-referrer: the site's picture server does not need to know the
      // address of this Home Assistant.
      const image = el("img", { alt: "", loading: "lazy", referrerPolicy: "no-referrer" });
      image.addEventListener("error", () => image.remove());
      image.src = model.thumbnail;
      picture.append(image);
    }
    const badges = el("div", { className: "badges" }, el("span", { className: "badge", textContent: site }));
    if (model.paid) badges.append(el("span", { className: "badge", textContent: this.#t("paid") }));
    if (model.nsfw) badges.append(el("span", { className: "badge", textContent: this.#t("nsfw") }));
    picture.append(badges);

    const link = el(
      "a",
      { className: "link", href: model.url, target: "_blank", rel: "noopener noreferrer", title: this.#t("open", { site }) },
      picture,
      el(
        "div",
        { className: "body" },
        el("div", { className: "name", textContent: model.title }),
        model.author ? el("div", { className: "meta", textContent: this.#t("by", { name: model.author }) }) : null,
        model.license ? el("div", { className: "meta", textContent: model.license, title: model.license }) : null,
        el(
          "div",
          { className: "stats" },
          this.#stat("mdi:heart-outline", "likes", model.likes),
          this.#stat("mdi:download", "downloads", model.downloads),
        ),
      ),
    );
    const card = el("div", { className: "card" }, link);
    if (FILE_SITES.includes(model.site)) {
      const icon = document.createElement("ha-icon");
      icon.icon = "mdi:open-in-app";
      const orca = el("button", { type: "button", className: "orca" }, icon, this.#t("orca"));
      orca.addEventListener("click", () => this.#openInOrca(model));
      card.append(orca);
    }
    return card;
  }

  /** Likes and boosts belong to the person's own account on the site, so the panel only leads there. */
  #thanks(model) {
    return el("p", { className: "thanks" }, el("a", { href: model.url, target: "_blank", rel: "noopener noreferrer", textContent: this.#t("thank", { site: this.#siteName(model.site) }) }));
  }

  #fileError(error, model) {
    if (["not_loaded", "invalid_auth", "cannot_connect"].includes(error?.code)) return this.#t(error.code);
    return this.#t(error?.code === "needs_sign_in" ? "file_needs_sign_in" : "file_error", { site: this.#siteName(model.site) });
  }

  async #openInOrca(model) {
    const text = el("p", { textContent: this.#t("loading") });
    text.setAttribute("role", "status");
    const files = el("div", { className: "files" });
    const close = el("button", { type: "button", textContent: this.#t("close") });
    const actions = el("div", { className: "actions" }, close);
    const dialog = el("dialog", {}, el("h2", { textContent: model.title }), text, files, this.#thanks(model), actions);
    close.addEventListener("click", () => dialog.close());
    dialog.addEventListener("close", () => dialog.remove());
    this.shadowRoot.append(dialog);
    dialog.showModal();

    const say = (words, error = false) => {
      text.textContent = words;
      text.classList.toggle("error", error);
    };
    const open = async (file) => {
      for (const button of files.children) button.disabled = true;
      actions.querySelector("a")?.remove();
      say(this.#t("preparing"));
      try {
        const { path } = await this.#hass.callWS({ type: "ha_3d_print_finder/open", site: model.site, model: model.id, file: file.id });
        // Closed while the file was being prepared: the person changed their mind.
        if (!dialog.isConnected) return;
        // The address this browser reaches Home Assistant on, because the
        // slicer runs on the same computer.
        const link = `orcaslicer://open?file=${encodeURIComponent(new URL(path, location.origin).href)}`;
        // Browsers can drop a program link that comes long after the click,
        // so the same link stays here to press.
        actions.append(el("a", { href: link, textContent: this.#t("again") }));
        say(this.#t("opened"));
        location.href = link;
      } catch (error) {
        say(this.#fileError(error, model), true);
      }
      for (const button of files.children) button.disabled = false;
    };

    try {
      const list = (await this.#hass.callWS({ type: "ha_3d_print_finder/files", site: model.site, model: model.id })).files;
      files.append(
        ...list.map((file) => {
          const size = file.size ? this.#size(file.size) : null;
          const button = el("button", { type: "button" }, el("span", { textContent: file.name }), size && el("small", { textContent: size }));
          button.addEventListener("click", () => open(file));
          return button;
        }),
      );
      say(this.#t(list.length ? "choose" : "no_files"));
    } catch (error) {
      say(this.#fileError(error, model), true);
    }
  }
}

customElements.define("ha-3d-print-finder-panel", PrintFinderPanel);
