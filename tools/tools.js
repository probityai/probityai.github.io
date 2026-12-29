// Every tool, package and result is present in the HTML. Only enhance working controls.
'use strict';

const find = selector => document.querySelector(selector);
const articles = [...document.querySelectorAll('#cards article')];
const query = find('#query');
const environment = find('#lang');
const packages = find('#ready');
const groups = [...document.querySelectorAll('#groups button')];

function matchesRoute(route) {
  const sameEnvironment = !environment.value || route.dataset.environment === environment.value;
  return sameEnvironment && (!packages.checked || route.dataset.kind === 'package');
}

function matchesTerms(article, visibleRoutes, terms) {
  const fields = [
    article.dataset.alias, article.dataset.task,
    ...[...article.children].filter(child => !child.matches('.routes')).map(child => child.textContent),
    ...visibleRoutes.flatMap(route => [
      route.textContent, route.dataset.environment,
      route.dataset.environment === 'Node.js' ? 'javascript' : ''
    ])
  ];
  const search = fields.join(' ').toLowerCase();
  return terms.every(term => search.includes(term));
}

function updateArticle(article, task, terms) {
  const entries = [...article.querySelectorAll('[data-environment]')];
  const visible = entries.filter(matchesRoute);
  const sameTask = task === 'All' || article.dataset.task === task;
  for (const entry of entries) entry.hidden = !visible.includes(entry);
  article.hidden = !sameTask || !visible.length || !matchesTerms(article, visible, terms);
  return !article.hidden;
}

function filter() {
  const terms = query.value.toLowerCase().trim().split(/\s+/);
  const task = find('#groups [aria-pressed="true"]').textContent;
  const results = articles.filter(article => updateArticle(article, task, terms));
  find('#count').textContent = results.length + ' of ' + articles.length + ' tools and examples';
  find('#empty').hidden = results.length > 0;
}

function selectTask(button) {
  for (const group of groups) group.setAttribute('aria-pressed', group === button);
  filter();
}

function initializeDirectory() {
  const routes = document.querySelectorAll('[data-environment]');
  const options = new Set([...routes].map(route => route.dataset.environment));
  for (const name of [...options].sort()) environment.add(new Option(name, name));
  for (const button of groups) button.addEventListener('click', () => selectTask(button));
  query.addEventListener('input', filter);
  environment.addEventListener('change', filter);
  packages.addEventListener('change', filter);
  find('#clear').addEventListener('click', () => {
    query.value = '';
    environment.value = '';
    packages.checked = false;
    selectTask(groups[0]);
  });
  filter();
  for (const panel of document.querySelectorAll('.find, .filters, .sub')) panel.hidden = false;
}

function initializeExample() {
  const buttons = [...document.querySelectorAll('.opts button')];
  const options = [
    ['Contradicted', 'The saved report ends in the middle of a required sentence.', 'cut'],
    ['Supported', 'The full sentence appears in the report and the capture date matches.', 'ok'],
    ['Not established', 'An April policy needs an April source. This capture is from June.', 'wait']
  ];
  const cut = find('#sample').textContent;
  const full = find('.paper p').textContent;

  function choose(index) {
    const [label, reason, tone] = options[index];
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', i === index));
    find('#sample').textContent = index === 1 ? full : cut;
    find('.record .end').hidden = index === 1;
    find('#bytes').textContent = index === 1 ? '120 bytes total' : '72 bytes total';
    find('#date').textContent = index === 2 ? 'Policy · 13 Apr' : 'Policy · 26 Jun';
    find('#verdict').textContent = label;
    find('#why').textContent = reason;
    find('.outcome').className = 'outcome ' + tone;
  }

  buttons.forEach((button, i) => button.addEventListener('click', () => choose(i)));
  find('.opts').hidden = false;
}

async function copyExample() {
  try {
    await navigator.clipboard.writeText(find('#command').textContent);
    find('#copy-status').textContent = 'Commands copied.';
  } catch {
    find('#copy-status').textContent = 'Select the commands above and copy them manually.';
  }
}

initializeDirectory();
initializeExample();
if (navigator.clipboard?.writeText) {
  find('#copy').addEventListener('click', copyExample);
  find('#copy').hidden = false;
}
