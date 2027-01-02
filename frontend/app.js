// Script of fr.html and en.html: random generated words with their definitions, by letter
const API = "/api";
const COUNT = 20;

// The texts written by the script: the rest of each page is written in its language
const TEXTS = {
  fr: {
    loading: "Chargement…",
    empty: "Aucune définition pour le moment.",
    error: "Impossible de charger les définitions. Réessayez dans un instant.",
    tooFast: "Vous tournez les pages trop vite. Patientez un instant.",
  },
  en: {
    loading: "Loading…",
    empty: "No definitions yet.",
    error: "Could not load the definitions. Try again in a moment.",
    tooFast: "You are turning the pages too fast. Wait a moment.",
  },
};

// Dictionary abbreviations of the word types
function typeLabel(item) {
  if (lang === "fr") {
    if (item.type === "noun") {
      return { m: "n. m.", f: "n. f." }[item.gender] || "n.";
    }
    return { verb: "v.", adjective: "adj.", adverb: "adv." }[item.type] || "";
  }
  return { noun: "n.", verb: "v.", adjective: "adj.", adverb: "adv." }[item.type] || "";
}

function letterOf(word) {
  // "écran" goes under E
  return word.normalize("NFD").charAt(0).toUpperCase();
}

// fr.html (/fr) or en.html (/en): the language of the page
const lang = document.documentElement.lang === "en" ? "en" : "fr";
let page = 1;
const list = document.getElementById("list");
const letters = document.getElementById("letters");
const status = document.getElementById("status");
const more = document.getElementById("more");

function showStatus(message) {
  status.textContent = message;
  status.hidden = !message;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  // textContent only: the words and definitions are never read as HTML
  if (text) node.textContent = text;
  return node;
}

function render(items) {
  const sorted = [...items].sort((a, b) => a.string.localeCompare(b.string, lang));
  const groups = new Map();
  for (const item of sorted) {
    const letter = letterOf(item.string);
    if (!groups.has(letter)) groups.set(letter, []);
    groups.get(letter).push(item);
  }

  const sections = [];
  const links = [];
  for (const [letter, groupItems] of groups) {
    const id = `lettre-${letter}`;
    const section = element("section");
    section.id = id;
    section.append(element("h2", "", letter));
    for (const item of groupItems) {
      const entry = element("p", "entry");
      entry.append(element("span", "word", item.string));
      const label = typeLabel(item);
      if (label) entry.append(" ", element("span", "type", label));
      const definitions = item.definitions;
      if (definitions.length === 1) {
        entry.append(" ", definitions[0]);
      } else {
        // Several senses, numbered as in a dictionary
        definitions.forEach((definition, i) => {
          entry.append(" ", element("span", "sense", `${i + 1}.`), " ", definition);
        });
      }
      section.append(entry);
    }
    sections.push(section);

    const link = element("a", "", letter);
    link.href = `#${id}`;
    links.push(link);
  }

  list.replaceChildren(...sections);
  letters.replaceChildren(...links);
  letters.hidden = links.length === 0;
  document.getElementById("first-word").textContent = sorted[0]?.string || "";
  document.getElementById("last-word").textContent = sorted.at(-1)?.string || "";
  document.getElementById("page-number").textContent = `— ${page} —`;
}

async function load(newPage = page) {
  const texts = TEXTS[lang];
  more.disabled = true;
  showStatus(texts.loading);
  try {
    const response = await fetch(`${API}/${lang}/word/list?count=${COUNT}&defined=true`);
    if (response.status === 429) return showStatus(texts.tooFast);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const items = await response.json();
    page = newPage;
    render(items);
    showStatus(items.length ? "" : texts.empty);
  } catch (error) {
    console.error(error);
    list.replaceChildren();
    letters.hidden = true;
    showStatus(texts.error);
  } finally {
    more.disabled = false;
  }
}

function setup() {
  // The language chosen here wins over the browser's on the next visit of / (see index.html)
  for (const link of document.querySelectorAll(".languages a")) {
    link.addEventListener("click", () => {
      try {
        localStorage.setItem("lang", link.hreflang);
      } catch {
        // Storage blocked: / will follow the browser's language
      }
    });
  }
  load();
  // The version of the deployed API, left out if it can't be fetched
  fetch(`${API}/health`).then((response) => response.json())
    .then(({ version }) => document.getElementById("source").append(` · ${version}`))
    .catch(() => {});
}

more.addEventListener("click", () => {
  load(page + 1).then(() => window.scrollTo({ top: 0 }));
});

setup();
